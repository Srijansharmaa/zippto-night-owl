"""Check dashboard aggregations and statistical/forecast exports against the canonical facts."""
import sys
from pathlib import Path
import pandas as pd
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dashboard"))
from metrics import metrics, select_data, breakdown, answer_question

fact=pd.read_parquet(ROOT/"data/processed/orders_clean.parquet")
d=pd.read_parquet(ROOT/"data/dashboard/segments.parquet")
analysis={p.stem:pd.read_csv(p) for p in (ROOT/"reports/analysis").glob("*.csv")}
assert d.orders.sum()==len(fact)==316981
def check(s,raw):
    m=metrics(s)
    assert m["orders"]==len(raw)
    assert np.isclose(m["gmv"],raw.gmv.sum())
    assert np.isclose(m["net_gmv"],raw.net_gmv.sum())
    assert np.isclose(m["cm"],raw.allocated_cm.sum())
    if len(raw):
        assert np.isclose(m["repeat_rate_pct"],100*raw.groupby("customer_id").size().ge(2).mean())
        assert np.isclose(m["on_time_pct"],100*raw.is_on_time.mean())
        assert np.isclose(m["aov"],raw.gmv.mean())
    return m
post=check(d[d.week_number>=9],fact[fact.is_post_launch])
night=check(d[(d.week_number>=9)&d.daypart.eq("Night")],fact[fact.is_post_launch&fact.is_night])
assert night["orders"]==29343 and round(night["repeat_rate_pct"],4)==85.7159
assert round(night["cm_per_order"],2)==-21.52
day=check(d[(d.week_number>=9)&d.daypart.eq("Day")],fact[fact.is_post_launch&~fact.is_night])
assert round(day["cm_per_order"],2)==97.17
for city in sorted(d.city.unique()):
    for group in sorted(d.experiment_group.unique()):
        s=select_data(d,[city],["00–04"],[9,10,15,16],[group])
        r=fact[fact.city.eq(city)&fact.is_night&fact.week_number.isin([9,10,15,16])&fact.experiment_group.eq(group)]
        check(s,r)
assert metrics(d.iloc[:0])["orders"]==0
assert np.isclose(breakdown(d,"daypart").cm.sum(),fact.allocated_cm.sum())
assert "supported" in answer_question("banana",d,analysis).lower()
assert "14.855%" in answer_question("what was free delivery lift",d,analysis)
assert "14,280" in answer_question("forecast next 4 weeks",d,analysis)
effects=analysis["experiment_effects"].set_index("metric")
assert round(effects.loc["Night orders per assigned user","relative_lift_pct"],3)==14.855
assert effects.loc["Night orders per assigned user","ci_low"]>0
assert effects.loc["Variable CM per assigned user","ci_high"]<0
assert round(analysis["forecast_weekly"].predicted_orders.sum())==14280
assert len(analysis["forecast_daily"])==4*28
print("PASS: all-order, day/night, 8 city/group filtered slices, empty slice, repeat, margin, chat and forecast checks.")
