"""Recompute the 12 business answers from the original files, independent of notebook transforms."""
import csv
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.getenv("ZIPPTO_RAW_DIR", ROOT / "data/raw"))
PROCESSED = ROOT / "data/processed"
START = datetime(2026, 8, 3)
LAUNCH = datetime(2026, 9, 28)
END = START + timedelta(weeks=16)
IST = timezone(timedelta(hours=5, minutes=30))

def read_raw(name):
    with (RAW / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def independent_answers():
    raw = read_raw("orders.csv")
    stores = {r["store_id"]: r for r in read_raw("stores.csv")}
    assignments = {r["customer_id"]: r["experiment_group"] for r in read_raw("experiment_assignment.csv")}
    rates = {int(r["hour"]): D(r["rider_cost_per_order"]) for r in read_raw("cost_rider_by_hour.csv")}
    cost = json.loads((RAW / "cost_sheet.json").read_text(), parse_float=D)
    goods_margin = cost["gross_margin_on_goods"]
    pack = cost["packaging_cost_per_order"]
    fixed = cost["night_store_cost_per_store_per_night_inr"]
    canon = {}
    utc_count = 0
    aliases = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru",
               "mumbai":"Mumbai","bombay":"Mumbai","gurugram":"Gurugram","gurgaon":"Gurugram",
               "hyderabad":"Hyderabad","hyd":"Hyderabad"}
    for r in raw:
        timestamp = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        actual_utc = timestamp.tzinfo is not None
        assert actual_utc == (r["source_system"] == "legacy_pos")
        if actual_utc:
            utc_count += 1
            timestamp = timestamp.astimezone(IST).replace(tzinfo=None)
        # Independent city assignment by authoritative store city, verified against raw label.
        city = stores[r["store_id"]]["city"]
        assert city == aliases[r["city"].strip().lower()]
        x = {k:v for k,v in r.items() if k not in ("city","created_at","source_system")}
        x.update(city=city, ts=timestamp)
        oid = r["order_id"]
        if oid in canon:
            assert x == canon[oid], f"Conflicting duplicate: {oid}"
        canon[oid] = x
    duplicates = len(raw) - len(canon)
    clean = [r for r in canon.values() if r["is_test"] == "False"]
    orders = {r["order_id"]:r for r in clean if r["status"]=="DELIVERED"}
    refunds = {r["order_id"][:-2]:-D(r["gmv"]) for r in clean if r["status"]=="REFUNDED"}
    assert set(refunds) <= set(orders)
    assert all(START <= r["ts"] < END for r in orders.values())
    post = {k:r for k,r in orders.items() if r["ts"] >= LAUNCH}
    night = {k:r for k,r in post.items() if r["ts"].hour < 4}
    day = {k:r for k,r in post.items() if r["ts"].hour >= 4}
    fixed_by_city = Counter()
    for s in stores.values():
        if s["night_enabled"] == "True":
            fixed_by_city[s["city"]] += fixed * (END - LAUNCH).days
    def val(r): return D(r["gmv"])
    def variable(r):
        return goods_margin * (val(r) - D(r["discount"])) + D(r["delivery_fee"]) - rates[r["ts"].hour] - pack
    def get_refund(k): return refunds.get(k,D(0))
    gmv_by_city = defaultdict(lambda: D(0))
    for k,r in post.items():
        gmv_by_city[r["city"]] += val(r) - get_refund(k)
    def rnd(x,n=2): return round(float(x),n)
    result = {
        1: [(len(orders),)],
        2: [(city,rnd(gmv)) for city,gmv in sorted(gmv_by_city.items(),key=lambda x:-x[1])],
        3: [(len(post),len(night),rnd(100*D(len(night))/len(post),4))]
    }
    result[4] = []; result[5] = []; result[6] = []; result[9] = []
    for label, subset in [("Night",night),("Day",day)]:
        gross = sum(val(r) for r in subset.values())
        refunded = sum(get_refund(k) for k in subset)
        timely = sum(D(r["delivered_minutes"]) <= D(r["promised_minutes"]) for r in subset.values())
        fixed_cost = sum(fixed_by_city.values()) if label=="Night" else D(0)
        cm = (sum(variable(r) for r in subset.values())-fixed_cost)/len(subset)
        result[4].append((label,rnd(gross/len(subset))))
        result[5].append((label,rnd(100*D(timely)/len(subset),4)))
        result[6].append((label,rnd(cm)))
        result[9].append((label,rnd(refunded),rnd(gross),rnd(100*refunded/gross,4)))
    city_n = Counter(r["city"] for r in night.values())
    city_cm = defaultdict(lambda:D(0))
    for r in night.values():
        city_cm[r["city"]] += variable(r)
    result[7] = sorted([(city,n,rnd((city_cm[city]-fixed_by_city[city])/n))
                        for city,n in city_n.items()],key=lambda x:x[2])
    repeat = Counter(r["customer_id"] for r in night.values())
    result[8] = [(len(repeat),sum(n>=2 for n in repeat.values()),
                  rnd(100*D(sum(n>=2 for n in repeat.values()))/len(repeat),4))]
    result[10] = [(duplicates,)]
    result[11] = [(utc_count,)]
    assigned_n = Counter(assignments.values())
    night_n = Counter(assignments[r["customer_id"]] for r in night.values())
    group_rate = {g:D(night_n[g])/n for g,n in assigned_n.items()}
    lift = 100*(group_rate["free_delivery"]/group_rate["control"]-1)
    result[12] = [(g,assigned_n[g],night_n[g],rnd(group_rate[g],6),
                   rnd(lift,4) if g=="free_delivery" else None) for g in sorted(assigned_n)]
    return result

def sql_queries():
    s = (ROOT / "sql/business_questions.sql").read_text()
    chunks = re.split(r"(?m)^-- Q(\d+)\s*$",s)
    return {int(chunks[i]):chunks[i+1].strip().rstrip(";") for i in range(1,len(chunks),2)}

def run_sql():
    con = sqlite3.connect(":memory:")
    for name,file in [("orders","orders_clean.parquet"),
                      ("store_nights","night_store_calendar.parquet"),
                      ("assignments","assigned_customers.parquet")]:
        pd.read_parquet(PROCESSED/file).to_sql(name,con,index=False)
    pd.read_csv(ROOT/"reports/cleaning_audit.csv").to_sql("audit",con,index=False)
    return {q:pd.read_sql_query(sql,con) for q,sql in sql_queries().items()}

def main():
    expected=independent_answers()
    observed=run_sql()
    for q,df in observed.items():
        actual=df.astype(object).where(df.notna(),None).to_records(index=False).tolist()
        assert len(actual)==len(expected[q]), f"Q{q} row count"
        for a,b in zip(actual,expected[q]):
            for x,y in zip(a,b):
                if isinstance(y,(float,int)):
                    assert np.isclose(x,y,rtol=0,atol=1e-8), (q,x,y)
                else:
                    assert x==y, (q,x,y)
        print(f"Q{q}: PASS")
        print(df.to_string(index=False))
    print("All 12 queries match independently computed raw-data answers.")

if __name__=="__main__":
    main()
