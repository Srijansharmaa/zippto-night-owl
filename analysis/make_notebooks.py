import ast, contextlib, io, json, os, sys
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
base=[
"""import sys
from pathlib import Path
import pandas as pd
root = Path.cwd()
if root.name == "notebooks":
    root = root.parent
sys.path.insert(0, str(root))""",
"""from analysis.analytics import load_data
orders, assigned, calendar = load_data()"""
]
specs={
"04_unit_economics.ipynb":("Unit economics",[
"""from analysis.analytics import unit_economics
period, city, store, bands, holdout = unit_economics(orders, calendar)""",
"""period[["daypart", "orders", "gmv", "discounts", "net_revenue", "rider", "packaging",
        "fixed_allocated", "cm", "cm_per_order"]].round(2)""",
"""city[["city", "orders", "cm", "cm_per_order", "orders_per_night",
      "break_even_orders_per_night"]].round(2)""",
"""bands.pivot(index="city", columns="hour_band", values="cm_per_order").round(2)""",
"""store[["city", "store_id", "orders_per_night", "break_even_orders_per_night",
       "cm", "cm_per_order"]].round(2)""",
"""holdout[["city", "store_id", "cm_early", "cm_late", "selected_early",
         "profitable_late"]].round(2)"""
]),
"05_experiment.ipynb":("Experiment",[
"""from analysis.analytics import experiment_analysis, adjusted_effects
effects, random, balance, city_balance, weekly, novelty, compliance, users = experiment_analysis(orders, assigned)""",
"""assigned.experiment_group.value_counts()""",
"""random.round(5)""",
"""city_balance.round(4)""",
"""balance[["metric", "control", "free_delivery", "difference", "p_value", "smd"]].round(5)""",
"""compliance""",
"""effects[["metric", "control", "free_delivery", "difference", "ci_low",
         "ci_high", "p_value"]].round(5)""",
"""adjusted_effects(orders, assigned, users).round(5)""",
"""weekly[["week_number", "control", "free_delivery", "difference",
        "ci_low", "ci_high", "relative_lift_pct"]].round(5)""",
"""novelty[["metric", "difference", "ci_low", "ci_high", "p_value"]].round(6)"""
]),
"06_bonus.ipynb":("Spillover and forecast",[
"""from analysis.analytics import user_table, spillover_analysis, forecast_analysis
night_users = user_table(orders, assigned, orders.is_post_launch & orders.is_night)
cohort, strata, day_itt = spillover_analysis(orders, assigned, night_users)""",
"""cohort.round(4)""", """strata.round(4)""", """day_itt.round(5)""",
"""scores, forecast, weekly, history, backtest = forecast_analysis(orders)""",
"""scores.round(4)""",
"""forecast.groupby(["forecast_week", "city"]).predicted_orders.sum().unstack().round(1)""",
"""weekly.round(1)""",
"""forecast.groupby("city").predicted_orders.sum().round(1)"""
])
}

def run(title,srcs,name):
    cells=[{"cell_type":"markdown","metadata":{},"source":[f"# {title}"]}]
    env={}
    for i,source in enumerate(base+srcs,1):
        stream=io.StringIO(); tree=ast.parse(source);ret=None
        with contextlib.redirect_stdout(stream):
            if isinstance(tree.body[-1],ast.Expr):
                exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),f"{name}:{i}","exec"),env)
                ret=eval(compile(ast.Expression(tree.body[-1].value),f"{name}:{i}","eval"),env)
            else: exec(compile(tree,f"{name}:{i}","exec"),env)
        outputs=[]
        if stream.getvalue():outputs.append({"output_type":"stream","name":"stdout","text":stream.getvalue().splitlines(keepends=True)})
        if ret is not None:
            data={"text/plain":repr(ret).splitlines(keepends=True)}
            if isinstance(ret,pd.DataFrame):data["text/html"]=ret.to_html(index=False).splitlines(keepends=True)
            outputs.append({"output_type":"execute_result","data":data,"metadata":{},"execution_count":i})
        cells.append({"cell_type":"code","metadata":{},"source":source.splitlines(keepends=True),"execution_count":i,"outputs":outputs})
    obj={"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},
         "language_info":{"name":"python","version":sys.version.split()[0]}},"nbformat":4,"nbformat_minor":4}
    (ROOT/"notebooks"/name).write_text(json.dumps(obj,ensure_ascii=False,indent=1),encoding="utf-8")
    print("Executed",name,len(cells)-1,"cells")

for name,(title,srcs) in specs.items():run(title,srcs,name)
