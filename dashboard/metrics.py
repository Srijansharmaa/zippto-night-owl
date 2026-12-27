"""Shared filtered dashboard metrics. No Streamlit dependency."""
import pandas as pd
import numpy as np

def select_data(frame, cities, bands, weeks, groups, stores=None):
    m=(frame.city.isin(cities)&frame.hour_band.isin(bands)&frame.week_number.isin(weeks)&
       frame.experiment_group.isin(groups))
    if stores is not None: m &= frame.store_id.isin(stores)
    return frame[m]

def metrics(frame, unallocated_fixed=0.0):
    n=int(frame.orders.sum())
    customers=frame.groupby("customer_key").orders.sum()
    gmv=float(frame.gmv.sum())
    cm=float(frame.variable_cm.sum()-frame.allocated_fixed.sum()-unallocated_fixed)
    return dict(orders=n,gmv=gmv,net_gmv=float(frame.net_gmv.sum()),
                aov=gmv/n if n else np.nan,cm=cm,cm_per_order=cm/n if n else np.nan,
                repeat_rate_pct=100*(customers>=2).mean() if len(customers) else np.nan,
                on_time_pct=100*frame.on_time_orders.sum()/n if n else np.nan,
                refund_rate_pct=100*frame.refund_gmv.sum()/gmv if gmv else np.nan,
                customers=len(customers))

def breakdown(frame, key):
    agg=frame.groupby(key,observed=True).agg(orders=("orders","sum"),gmv=("gmv","sum"),
        net_gmv=("net_gmv","sum"),net_revenue=("net_revenue","sum"),
        variable_cm=("variable_cm","sum"),fixed_allocated=("allocated_fixed","sum"),
        on_time_orders=("on_time_orders","sum")).reset_index()
    agg["cm"]=agg.variable_cm-agg.fixed_allocated
    agg["cm_per_order"]=agg.cm/agg.orders.replace(0,np.nan)
    agg["aov"]=agg.gmv/agg.orders.replace(0,np.nan)
    agg["on_time_pct"]=100*agg.on_time_orders/agg.orders.replace(0,np.nan)
    return agg

def answer_question(question, selected, analysis):
    q=question.lower().strip()
    if any(t in q for t in ["forecast","next month","next four","next 4"]):
        f=analysis["forecast_weekly"]
        return f"Full-network forecast: {f.predicted_orders.sum():,.0f} night orders over the next four weeks. Weekly point forecast: {f.predicted_orders.iloc[0]:,.0f}; empirical error scenario {f.low_scenario.iloc[0]:,.0f}–{f.high_scenario.iloc[0]:,.0f}. Same-policy assumption, not a calibrated confidence interval."
    if any(t in q for t in ["free delivery","experiment","treatment","lift"]):
        e=analysis["experiment_effects"].set_index("metric")
        r=e.loc["Night orders per assigned user"]; m=e.loc["Variable CM per assigned user"]
        return f"All assigned users: free delivery lifted night orders/user by {r.relative_lift_pct:.3f}%, absolute effect {r.difference:.4f} (95% CI {r.ci_low:.4f} to {r.ci_high:.4f}). Variable CM/user fell by INR {abs(m.difference):.2f}. Week 16 showed essentially no lift."
    if not len(selected):
        return "No orders match the current filters. Adjust the selection."
    if any(t in q for t in ["worst","best","city","cities"]) and any(t in q for t in ["margin","profit","loss"]):
        x=selected
        if "night" in q:x=x[x.daypart=="Night"]
        b=breakdown(x,"city").dropna(subset=["cm_per_order"]).sort_values("cm_per_order")
        if not len(b):return "No matching orders in the selected period."
        row=b.iloc[-1] if "best" in q else b.iloc[0]
        return f"{row.city}: INR {row.cm_per_order:,.2f} allocated margin per order, {int(row.orders):,} orders, in the selected slice."
    if "repeat" in q:
        x=selected[selected.daypart=="Night"] if "night" in q else selected
        r=metrics(x)
        return f"Repeat rate within the selection: {r['repeat_rate_pct']:.2f}% of {r['customers']:,} active customers placed at least two selected orders." if r["customers"] else "No matching customers."
    if any(t in q for t in ["night","day"]) and any(t in q for t in ["compare","margin","aov","on-time"]):
        b=breakdown(selected,"daypart")
        return "Selected dayparts: "+"; ".join(f"{r.daypart}: {r.orders:,} orders, INR {r.aov:.2f} AOV, INR {r.cm_per_order:.2f} CM/order, {r.on_time_pct:.2f}% on time" for r in b.itertuples())+"."
    if any(t in q for t in ["order","gmv","aov","margin","on time","on-time","refund"]):
        r=metrics(selected)
        return f"Selected slice: {r['orders']:,} orders; gross GMV INR {r['gmv']:,.0f}; AOV INR {r['aov']:.2f}; allocated CM/order INR {r['cm_per_order']:.2f}; on time {r['on_time_pct']:.2f}%; refund value rate {r['refund_rate_pct']:.2f}%."
    return "Supported questions: orders/GMV/AOV/margin, city profitability, repeat rate, night vs day, free-delivery experiment, and four-week forecast. I only answer from these predefined dataset metrics."
