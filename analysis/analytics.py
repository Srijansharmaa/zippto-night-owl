from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed"
RESULTS = ROOT / "reports/analysis"

def load_data():
    orders = pd.read_parquet(PROCESSED / "orders_clean.parquet")
    assigned = pd.read_parquet(PROCESSED / "assigned_customers.parquet")
    calendar = pd.read_parquet(PROCESSED / "night_store_calendar.parquet")
    orders["hour_band"] = pd.cut(orders.order_hour, [-1,3,5,21,23],
                                labels=["00–04","04–06","06–22","22–24"]).astype(str)
    calendar["week_number"] = ((calendar.order_date-pd.Timestamp("2026-08-03")).dt.days//7+1).astype(int)
    return orders, assigned, calendar

def economics(df, keys):
    out = df.groupby(keys, observed=True).agg(
        orders=("order_id","size"), gmv=("gmv","sum"), refunds=("refund_gmv","sum"),
        discounts=("discount","sum"), goods_margin=("goods_margin","sum"),
        delivery_fees=("delivery_fee","sum"), net_revenue=("net_revenue","sum"),
        rider=("rider_cost_per_order","sum"), packaging=("packaging_cost","sum"),
        variable_cm=("variable_cm","sum"), fixed_allocated=("allocated_night_store_cost","sum"),
        on_time=("is_on_time","mean")).reset_index()
    out["cm"] = out.variable_cm - out.fixed_allocated
    out["cm_per_order"] = out.cm/out.orders
    out["aov"] = out.gmv/out.orders
    return out

def night_economics(orders, calendar, keys):
    # Calendar contributes the full fixed cost, even where no order exists.
    n = orders.loc[orders.is_post_launch & orders.is_night]
    var = economics(n,keys).drop(columns=["fixed_allocated","cm","cm_per_order"])
    fixed = calendar.groupby(keys, observed=True).agg(fixed_cost=("night_store_cost","sum"),
                                                       store_nights=("store_id","size")).reset_index()
    out = fixed.merge(var,on=keys,how="left",validate="one_to_one")
    for c in ["orders","gmv","refunds","discounts","goods_margin","delivery_fees","net_revenue","rider","packaging","variable_cm"]:
        out[c] = out[c].fillna(0)
    out["orders"] = out.orders.astype(int)
    out["cm"] = out.variable_cm-out.fixed_cost
    out["cm_per_order"] = out.cm/out.orders.replace(0,np.nan)
    out["variable_cm_per_order"] = out.variable_cm/out.orders.replace(0,np.nan)
    out["orders_per_night"] = out.orders/out.store_nights
    out["break_even_orders_per_night"] = np.where(out.variable_cm_per_order>0,
        np.ceil((out.fixed_cost/out.store_nights)/out.variable_cm_per_order),np.nan)
    return out

def unit_economics(orders, calendar):
    post = orders[orders.is_post_launch]
    by_band = economics(post,["city","hour_band"])
    city = night_economics(orders,calendar,["city"]).sort_values("cm_per_order")
    store = night_economics(orders,calendar,["city","store_id"]).sort_values("cm_per_order",ascending=False)
    # Holdout check: choose stores solely on first four launch weeks.
    train = night_economics(orders[orders.week_number<=12], calendar[calendar.week_number<=12],["city","store_id"])
    hold = night_economics(orders[orders.week_number>=13], calendar[calendar.week_number>=13],["city","store_id"])
    holdout = train[["city","store_id","cm","cm_per_order","orders_per_night"]].merge(
        hold[["store_id","cm","cm_per_order","orders_per_night"]],on="store_id",suffixes=("_early","_late"))
    holdout["selected_early"] = holdout.cm_early>=0
    holdout["profitable_late"] = holdout.cm_late>=0
    # Day vs night: use full ledger; hour-band views distribute fixed cost pro-rata on orders.
    period = economics(post,["daypart"])
    mask = period.daypart.eq("Night")
    period.loc[mask,"fixed_allocated"] = calendar.night_store_cost.sum()
    period["cm"] = period.variable_cm-period.fixed_allocated
    period["cm_per_order"] = period.cm/period.orders
    # Current data have no empty store-nights, so allocation and full fixed ledger reconcile.
    assert np.isclose(post.allocated_night_store_cost.sum()+calendar.unallocated_fixed_cost.sum(),
                      calendar.night_store_cost.sum())
    assert np.isclose(city.cm.sum(),period.loc[mask,"cm"].iat[0])
    return period,city,store,by_band,holdout

def user_table(orders, assigned, mask):
    base = assigned[["customer_id","experiment_group","city","signup_date"]].set_index("customer_id")
    agg = orders.loc[mask].groupby("customer_id").agg(
        orders=("order_id","size"), gmv=("gmv","sum"), variable_cm=("variable_cm","sum"),
        allocated_cm=("allocated_cm","sum"), fees=("delivery_fee","sum"))
    u = base.join(agg)
    cols = ["orders","gmv","variable_cm","allocated_cm","fees"]
    u[cols] = u[cols].fillna(0)
    u["converted"] = (u.orders>0).astype(float)
    return u

def welch(free, control):
    # Difference in means; randomisation/uncertainty is at assigned-customer level.
    x,y=np.asarray(free,float),np.asarray(control,float)
    a,b=x.var(ddof=1)/len(x),y.var(ddof=1)/len(y)
    diff=x.mean()-y.mean()
    se=np.sqrt(a+b)
    if se==0:
        return diff,diff,diff,1.0 if diff==0 else 0.0
    df=(a+b)**2/(a*a/(len(x)-1)+b*b/(len(y)-1))
    half=stats.t.ppf(.975,df)*se
    return diff,diff-half,diff+half,2*stats.t.sf(abs(diff/se),df)

def mean_effect(u, col, label, scale=1.0, unit=""):
    free=u.loc[u.experiment_group.eq("free_delivery"),col].to_numpy()*scale
    ctrl=u.loc[u.experiment_group.eq("control"),col].to_numpy()*scale
    diff,lo,hi,p=welch(free,ctrl)
    return dict(metric=label,unit=unit,control=ctrl.mean(),free_delivery=free.mean(),
                difference=diff,ci_low=lo,ci_high=hi,p_value=p,
                relative_lift_pct=100*diff/ctrl.mean() if ctrl.mean()>0 else np.nan,
                method="Welch, user-level")

def ratio_effect(u, numerator, label, unit="INR/order"):
    # Ratio of totals; delta-method cluster influence function at assigned-user level.
    vals={}
    for g, x in u.groupby("experiment_group"):
        y=x.orders.to_numpy(float); m=x[numerator].to_numpy(float)
        r=m.sum()/y.sum()
        influence=(m-r*y)/y.mean()
        vals[g]=(r,influence.var(ddof=1)/len(y))
    free,vf=vals["free_delivery"]; ctrl,vc=vals["control"]
    diff=free-ctrl; se=np.sqrt(vf+vc); h=stats.norm.ppf(.975)*se
    return dict(metric=label,unit=unit,control=ctrl,free_delivery=free,
                difference=diff,ci_low=diff-h,ci_high=diff+h,p_value=2*stats.norm.sf(abs(diff/se)),
                relative_lift_pct=100*diff/ctrl if ctrl>0 else np.nan,
                method="Ratio of totals, user-cluster delta method")

def experiment_analysis(orders,assigned):
    post_n = orders.is_post_launch & orders.is_night
    u = user_table(orders,assigned,post_n)
    effects = pd.DataFrame([
        mean_effect(u,"converted","Night conversion",100,"percentage points"),
        mean_effect(u,"orders","Night orders per assigned user",1,"orders/user"),
        ratio_effect(u,"gmv","Night AOV"),
        mean_effect(u,"variable_cm","Variable CM per assigned user",1,"INR/user"),
        ratio_effect(u,"variable_cm","Variable CM per night order"),
        mean_effect(u,"allocated_cm","Allocated CM per assigned user",1,"INR/user"),
        ratio_effect(u,"allocated_cm","Allocated CM per night order"),
    ])
    # Randomisation checks including all users and pre-launch behaviour.
    counts=assigned.experiment_group.value_counts().reindex(["control","free_delivery"])
    sr=stats.chisquare(counts)
    ct=pd.crosstab(assigned.city,assigned.experiment_group)
    chi=stats.chi2_contingency(ct)
    pre=user_table(orders,assigned,~orders.is_post_launch)
    pre["tenure_days"]=(pd.Timestamp("2026-09-28")-pd.to_datetime(pre.signup_date)).dt.days
    balance=pd.DataFrame([mean_effect(pre,"orders","Pre-launch orders/user",1,"orders/user"),
                          mean_effect(pre,"gmv","Pre-launch GMV/user",1,"INR/user"),
                          mean_effect(pre,"converted","Pre-launch conversion",100,"percentage points"),
                          mean_effect(pre,"tenure_days","Tenure at launch",1,"days")])
    for i,col in enumerate(["orders","gmv","converted","tenure_days"]):
        x=pre.loc[pre.experiment_group.eq("free_delivery"),col].astype(float)
        y=pre.loc[pre.experiment_group.eq("control"),col].astype(float)
        scale=np.sqrt((x.var()+y.var())/2)
        balance.loc[i,"smd"]=(x.mean()-y.mean())/scale if scale else 0
    random=pd.DataFrame([
        {"check":"50/50 sample-ratio chi-square","statistic":sr.statistic,"p_value":sr.pvalue},
        {"check":"City vs group chi-square","statistic":chi.statistic,"p_value":chi.pvalue},
    ])
    city_balance=(ct/ct.sum()).reset_index().rename_axis(None,axis=1)
    # Each weekly estimate denominates all assigned users, including zero orders.
    weekly=[]
    for week in range(9,17):
        wu=user_table(orders,assigned,post_n&orders.week_number.eq(week))
        r=mean_effect(wu,"orders","Night orders/user",1,"orders/user")
        r["week_number"]=week; weekly.append(r)
    weekly=pd.DataFrame(weekly)
    early=user_table(orders,assigned,post_n&orders.week_number.between(9,10))
    late=user_table(orders,assigned,post_n&orders.week_number.between(15,16))
    change=u[["experiment_group"]].copy()
    change["change"]=(late.orders-early.orders)/2
    novelty=pd.DataFrame([mean_effect(change,"change","Late minus early weekly treatment effect",1,"orders/user/week")])
    # Cost allocation depends on observed volumes, not an avoidable marginal treatment cost.
    compliance=orders.loc[post_n].groupby("experiment_group").agg(
        orders=("order_id","size"),fee_min=("delivery_fee","min"),fee_max=("delivery_fee","max")).reset_index()
    return effects,random,balance,city_balance,weekly,novelty,compliance,u

def adjusted_effects(orders, assigned, night_users):
    pre = user_table(orders, assigned, ~orders.is_post_launch)
    data = night_users[["experiment_group","city","orders","converted","variable_cm","allocated_cm"]].join(
        pre[["orders","gmv","converted","signup_date"]].rename(columns={
            "orders":"pre_orders","gmv":"pre_gmv","converted":"pre_converted"}))
    tenure=(pd.Timestamp("2026-09-28")-pd.to_datetime(data.signup_date)).dt.days.to_numpy(float)
    treatment=data.experiment_group.eq("free_delivery").to_numpy(float)
    covariates=np.column_stack([data.pre_orders,data.pre_gmv,data.pre_converted,tenure]).astype(float)
    covariates=(covariates-covariates.mean(axis=0))/covariates.std(axis=0)
    city=pd.get_dummies(data.city,drop_first=True,dtype=float).to_numpy()
    X=np.column_stack([np.ones(len(data)),treatment,covariates,city])
    inverse=np.linalg.pinv(X.T@X)
    rows=[]
    for column,metric,scale in [("orders","Night orders/user",1),
                                ("converted","Night conversion (pp)",100),
                                ("variable_cm","Variable CM/user",1),
                                ("allocated_cm","Allocated CM/user",1)]:
        y=data[column].to_numpy(float)*scale
        beta=np.linalg.lstsq(X,y,rcond=None)[0]
        residual=y-X@beta
        meat=X.T@((residual**2)[:,None]*X)
        covariance=(len(y)/(len(y)-X.shape[1]))*inverse@meat@inverse
        se=np.sqrt(covariance[1,1]); h=stats.norm.ppf(.975)*se
        rows.append(dict(metric=metric,difference=beta[1],ci_low=beta[1]-h,ci_high=beta[1]+h,
                         p_value=2*stats.norm.sf(abs(beta[1]/se)),method="OLS, HC1 robust SE; pre-order, GMV, conversion, tenure, city"))
    return pd.DataFrame(rows)

def spillover_analysis(orders,assigned,night_users):
    pre=user_table(orders,assigned,~orders.is_post_launch & ~orders.is_night)
    post=user_table(orders,assigned,orders.is_post_launch & ~orders.is_night)
    x=pre[["experiment_group","city","orders"]].rename(columns={"orders":"pre_day_orders"}).join(
        post[["orders"]].rename(columns={"orders":"post_day_orders"}))
    x["night_user"]=night_users.orders.gt(0)
    x["change"]=x.post_day_orders-x.pre_day_orders
    cohort=x.groupby("night_user").agg(users=("change","size"),pre_day_orders_per_user=("pre_day_orders","mean"),
        post_day_orders_per_user=("post_day_orders","mean"),change_per_user=("change","mean")).reset_index()
    # Pre-launch ordering strata (not a causal adjustment; post-defined cohorts still selected).
    x["pre_segment"]=pd.cut(x.pre_day_orders,[-1,0,2,5,10,np.inf],
                            labels=["0","1–2","3–5","6–10","11+"])
    strat=x.groupby(["pre_segment","night_user"],observed=True).agg(users=("change","size"),
        pre_day=("pre_day_orders","mean"),post_day=("post_day_orders","mean"),change=("change","mean")).reset_index()
    itt=pd.DataFrame([mean_effect(x,"post_day_orders","Day orders per assigned user post-launch",1,"orders/user"),
                      mean_effect(x,"change","Day order change vs pre-launch",1,"orders/user")])
    return cohort,strat,itt

def predict_series(train, dates, method):
    train=train.astype(float)
    if method=="seasonal_naive":
        template=train.iloc[-7:].to_numpy()
        return np.resize(template,len(dates))
    if method=="weekday_mean_4w":
        by_day=train.iloc[-28:].groupby(train.iloc[-28:].index.dayofweek).mean()
        return np.array([by_day.loc[d.dayofweek] for d in dates])
    if method=="trend_weekday":
        # Least squares with linear trend + weekday dummies, clipped nonnegative.
        def design(t, dow):
            return np.column_stack([np.ones(len(t)),t,*[(dow==k).astype(float) for k in range(1,7)]])
        b=np.linalg.lstsq(design(np.arange(len(train)),train.index.dayofweek.to_numpy()),train.to_numpy(),rcond=None)[0]
        return np.maximum(0,design(np.arange(len(train),len(train)+len(dates)),dates.dayofweek.to_numpy())@b)
    raise ValueError(method)

def forecast_analysis(orders):
    n=orders.loc[orders.is_night&orders.is_post_launch]
    days=pd.date_range("2026-09-28","2026-11-22")
    series=n.groupby(["order_date","city"]).size().unstack(fill_value=0).reindex(days,fill_value=0)
    methods=["seasonal_naive","weekday_mean_4w","trend_weekday"]
    pred_rows=[]
    for cut in range(28,56,7):
        dates=days[cut:cut+7]
        for method in methods:
            for city in series:
                pred=predict_series(series[city].iloc[:cut],dates,method)
                pred_rows.extend(dict(method=method,fold=cut//7,date=d,city=city,
                    actual=series.loc[d,city],prediction=y) for d,y in zip(dates,pred))
    bt=pd.DataFrame(pred_rows)
    bt["abs_error"]=(bt.actual-bt.prediction).abs()
    scores=bt.groupby("method").agg(mae=("abs_error","mean"),error=("abs_error","sum"),
                                   actual=("actual","sum")).reset_index()
    scores["wape_pct"]=100*scores.error/scores.actual
    scores=scores.sort_values("wape_pct")
    method=scores.method.iloc[0]
    dates=pd.date_range(days[-1]+pd.Timedelta(days=1),periods=28)
    rows=[]
    for city in series:
        vals=predict_series(series[city],dates,method)
        rows.extend(dict(date=d,city=city,predicted_orders=v,forecast_week=(d-dates[0]).days//7+1,
                         method=method) for d,v in zip(dates,vals))
    forecast=pd.DataFrame(rows)
    actual_week=bt.loc[bt.method.eq(method)].groupby("fold")[["actual","prediction"]].sum()
    # Only four holdout weeks: an empirical error scale, not a calibrated prediction interval.
    half=float((actual_week.actual-actual_week.prediction).abs().quantile(.8))
    weekly=forecast.groupby("forecast_week").predicted_orders.sum().reset_index()
    weekly["low_scenario"]=(weekly.predicted_orders-half).clip(lower=0)
    weekly["high_scenario"]=weekly.predicted_orders+half
    weekly["error_scale_80pct"]=half
    return scores,forecast,weekly,series.reset_index(names="date"),bt

def dashboard_data(orders,calendar):
    # Coarse customer-level segment aggregates retain repeat-rate denominators but omit order IDs and exact timestamps.
    d=orders.copy()
    d["customer_key"]=pd.factorize(d.customer_id,sort=True)[0]
    cols=["customer_key","city","store_id","week_number","hour_band","order_hour","daypart","experiment_group"]
    v=d.groupby(cols,observed=True).agg(orders=("order_id","size"),gmv=("gmv","sum"),
        net_gmv=("net_gmv","sum"),refund_gmv=("refund_gmv","sum"),net_revenue=("net_revenue","sum"),
        variable_cm=("variable_cm","sum"),allocated_fixed=("allocated_night_store_cost","sum"),
        on_time_orders=("is_on_time","sum")).reset_index()
    c=calendar.groupby(["city","store_id","week_number"]).agg(
        unallocated_fixed=("unallocated_fixed_cost","sum")).reset_index()
    assert v.orders.sum()==len(orders)
    assert np.isclose(v.allocated_fixed.sum()+c.unallocated_fixed.sum(),calendar.night_store_cost.sum())
    return v,c

def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    orders,assigned,calendar=load_data()
    period,city,store,band,hold=unit_economics(orders,calendar)
    effects,random,balance,citybal,weekly,novelty,compliance,u=experiment_analysis(orders,assigned)
    adjusted=adjusted_effects(orders,assigned,u)
    cohort,strat,day_itt=spillover_analysis(orders,assigned,u)
    scores,forecast,fweekly,history,bt=forecast_analysis(orders)
    exports={"period_economics":period,"city_night_economics":city,"store_economics":store,
             "hour_band_economics":band,"store_holdout":hold,"experiment_effects":effects,
             "randomisation_checks":random,"baseline_balance":balance,"city_balance":citybal,
             "weekly_experiment":weekly,"novelty_test":novelty,"compliance":compliance,"adjusted_effects":adjusted,
             "spillover_cohort":cohort,"spillover_strata":strat,"daytime_itt":day_itt,
             "forecast_scores":scores,"forecast_daily":forecast,"forecast_weekly":fweekly,
             "forecast_history":history,"forecast_backtest":bt}
    for name,frame in exports.items():frame.to_csv(RESULTS/f"{name}.csv",index=False)
    d,c=dashboard_data(orders,calendar)
    (ROOT/"data/dashboard").mkdir(parents=True,exist_ok=True)
    d.to_parquet(ROOT/"data/dashboard/segments.parquet",index=False)
    c.to_csv(ROOT/"data/dashboard/unallocated_store_cost.csv",index=False)
    # Reconcile with independently audited answers.
    n=period.set_index("daypart")
    assert round(n.loc["Night","cm_per_order"],2)==-21.52
    assert round(n.loc["Day","cm_per_order"],2)==97.17
    assert city.iloc[0].city=="Hyderabad"
    assert round(effects.loc[effects.metric.eq("Night orders per assigned user"),"relative_lift_pct"].iat[0],3)==14.855
    for name in ["period_economics","city_night_economics","experiment_effects","randomisation_checks","baseline_balance","weekly_experiment","novelty_test","spillover_cohort","daytime_itt","forecast_scores","forecast_weekly","store_holdout"]:
        print("\n",name,"\n",exports[name].round(5).to_string(index=False))
    print("\nDashboard segments:",len(d),"total orders:",d.orders.sum())

if __name__=="__main__":
    main()
