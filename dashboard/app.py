from pathlib import Path
import sys
import pandas as pd
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metrics import select_data, metrics, breakdown, answer_question

st.set_page_config(page_title="Zippto | Night Owl",page_icon="🌙",layout="wide")
st.title("Zippto | Night Owl")
st.caption("16-week delivery operations • launch 28 Sep 2026 • IST")

@st.cache_data
def load():
    data=pd.read_parquet(ROOT/"data/dashboard/segments.parquet")
    unused=pd.read_csv(ROOT/"data/dashboard/unallocated_store_cost.csv")
    analysis={p.stem:pd.read_csv(p) for p in (ROOT/"reports/analysis").glob("*.csv")}
    return data,unused,analysis

try:
    data,unused,analysis=load()
except (FileNotFoundError,ImportError) as e:
    st.error("Required dashboard data missing. From the project root run python analysis/analytics.py, or restore the included dashboard data.")
    st.stop()

st.sidebar.header("Filter orders")
cities=st.sidebar.multiselect("City",sorted(data.city.unique()),default=sorted(data.city.unique()))
band_options=["00–04","04–06","06–22","22–24"]
bands=st.sidebar.multiselect("Hour band (IST)",band_options,default=band_options)
weeks=st.sidebar.multiselect("Week",sorted(map(int,data.week_number.unique())),default=list(range(9,17)))
all_groups=sorted(data.experiment_group.unique())
groups=st.sidebar.multiselect("Experiment group",all_groups,default=all_groups)
store_options=sorted(data.loc[data.city.isin(cities),"store_id"].unique())
stores=st.sidebar.multiselect("Store (drill-down)",store_options,default=store_options)
selected=select_data(data,cities,bands,weeks,groups,stores)
include_empty=("00–04" in bands and set(groups)==set(all_groups))
unallocated=unused.loc[unused.city.isin(cities)&unused.store_id.isin(stores)&unused.week_number.isin(weeks),"unallocated_fixed"].sum() if include_empty else 0.0
m=metrics(selected,unallocated)
def cur(v):
    return "—" if pd.isna(v) else f"₹{v:,.2f}"
def pct(v):
    return "—" if pd.isna(v) else f"{v:.2f}%"

overview,econ,experiment,forecast,ask=st.tabs(["Overview","Economics","Experiment","Forecast","Ask the data"])
with overview:
    a,b,c=st.columns(3)
    a.metric("Delivered orders",f"{m['orders']:,}"); b.metric("Gross GMV",cur(m["gmv"])); c.metric("AOV",cur(m["aov"]))
    a,b,c=st.columns(3)
    a.metric("Contribution margin / order",cur(m["cm_per_order"]))
    b.metric("Repeat rate within selection",pct(m["repeat_rate_pct"]))
    c.metric("On-time delivery",pct(m["on_time_pct"]))
    st.caption(f"Net GMV {cur(m['net_gmv'])}  •  Refund value rate {pct(m['refund_rate_pct'])}  •  {m['customers']:,} active customers")
    st.caption("Repeat = customers with ≥2 selected orders divided by active customers in the same selection. Choose the 00–04 band and all 8 launch weeks for the case night repeat rate.")
    if selected.empty:
        st.info("No matching orders. Adjust filters.")
    else:
        w=breakdown(selected,"week_number").set_index("week_number")
        a,b=st.columns(2)
        with a:
            st.subheader("Weekly orders")
            st.line_chart(w["orders"])
        with b:
            st.subheader("Weekly contribution margin/order")
            st.line_chart(w["cm_per_order"])
        drill=st.selectbox("Break down by",["city","store_id","hour_band","order_hour","week_number","experiment_group","daypart"])
        b=breakdown(selected,drill)
        st.bar_chart(b.set_index(drill)["cm_per_order"])
        st.dataframe(b.round(2),use_container_width=True,hide_index=True)

with econ:
    st.subheader("Selected slice: contribution bridge")
    bridge=pd.DataFrame({"Amount":[selected.net_revenue.sum(),
                 -(selected.net_revenue-selected.variable_cm).sum(),
                 -selected.allocated_fixed.sum()-unallocated,m["cm"]]},
                 index=["Net revenue","Rider + packaging","Night store allocation","Contribution margin"])
    st.bar_chart(bridge)
    st.caption("Fixed costs are allocated across all orders in the original store-night; filtered group/hour results show their allocated share, not savings from closing a store. Zero-order night cost is included at eligible city/store/week level when all groups and the night band are selected.")
    st.subheader("Night break-even by store")
    e=analysis["store_economics"]
    e=e[e.city.isin(cities)&e.store_id.isin(stores)]
    st.caption("All eight launch weeks; full fixed cost from the store-night calendar. Group, week and hour filters do not change this full-period benchmark.")
    if not e.empty:
        st.bar_chart(e.set_index("store_id")[["orders_per_night","break_even_orders_per_night"]])
        st.dataframe(e[["city","store_id","orders","orders_per_night","break_even_orders_per_night","cm","cm_per_order"]].round(2),hide_index=True,use_container_width=True)
    st.subheader("City × hour-band contribution")
    st.dataframe(breakdown(selected, ["city","hour_band"]).round(2),hide_index=True,use_container_width=True)

with experiment:
    st.caption("All assigned users; eight weeks after launch. This experiment-wide comparison is independent of sidebar order filters.")
    e=analysis["experiment_effects"]
    frequency=e[e.metric.eq("Night orders per assigned user")].iloc[0]
    margin=e[e.metric.eq("Variable CM per assigned user")].iloc[0]
    a,b,c=st.columns(3)
    a.metric("Night order lift",f"{frequency.relative_lift_pct:.3f}%")
    b.metric("Absolute orders/user effect",f"{frequency.difference:.4f}")
    c.metric("Variable CM/user effect",cur(margin.difference))
    st.dataframe(e[["metric","unit","control","free_delivery","difference","ci_low","ci_high","p_value","method"]].round(5),hide_index=True,use_container_width=True)
    st.subheader("Weekly night frequency per assigned user")
    w=analysis["weekly_experiment"].set_index("week_number")
    st.line_chart(w[["control","free_delivery"]])
    st.dataframe(w[["difference","ci_low","ci_high","relative_lift_pct","p_value"]].round(5),use_container_width=True)
    st.subheader("Randomisation and adjusted sensitivity")
    st.dataframe(analysis["randomisation_checks"].round(5),hide_index=True,use_container_width=True)
    st.dataframe(analysis["baseline_balance"][["metric","control","free_delivery","smd","p_value"]].round(5),hide_index=True,use_container_width=True)
    st.dataframe(analysis["adjusted_effects"].round(5),hide_index=True,use_container_width=True)
    st.caption("Welch estimates at the assigned-user level; ratio metrics use a customer-cluster delta method. Allocation of fixed store cost is descriptive and sensitive to shared volumes.")

with forecast:
    st.caption("Full-policy forecast: 23 November–20 December 2026. City filter applies; other order filters do not.")
    f=analysis["forecast_daily"]
    f=f[f.city.isin(cities)].copy()
    if f.empty:st.info("Select at least one city.")
    else:
        w=f.groupby(["forecast_week","city"]).predicted_orders.sum().unstack(fill_value=0)
        st.metric("Forecasted night orders (4 weeks)",f"{f.predicted_orders.sum():,.0f}")
        st.bar_chart(w)
        st.dataframe(w.round(1),use_container_width=True)
    st.subheader("Rolling 7-day forecast validation")
    st.dataframe(analysis["forecast_scores"].round(3),hide_index=True,use_container_width=True)
    st.subheader("Full-network weekly error scenarios")
    st.dataframe(analysis["forecast_weekly"].round(1),hide_index=True,use_container_width=True)
    st.caption("Low/high scenarios use an empirical error scale from four holdout weeks, not a calibrated 95% prediction interval.")

with ask:
    st.caption("A bounded, deterministic natural-language assistant. No external model or arbitrary SQL. It uses selected data for order KPIs and full-network summaries for the experiment and forecast.")
    st.write("Try: Which city has worst night margin?  •  What is night repeat rate?  •  What was the free delivery lift?")
    q=st.chat_input("Ask a supported question")
    if q:
        with st.chat_message("user"):st.write(q)
        with st.chat_message("assistant"):st.write(answer_question(q,selected,analysis))
