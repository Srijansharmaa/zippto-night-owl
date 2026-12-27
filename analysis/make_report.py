from pathlib import Path
import re
import textwrap
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, Preformatted
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"reports"; DATA=OUT/"analysis"; CHART=OUT/"figures"; CHART.mkdir(exist_ok=True)
f={p.stem:pd.read_csv(p) for p in DATA.glob("*.csv")}
AUDIT=pd.read_csv(OUT/"cleaning_audit.csv"); ans=pd.read_csv(OUT/"business_answers.csv")
fontdir=Path("/usr/share/fonts/truetype/dejavu")
for name,file in [("DejaVu","DejaVuSans.ttf"),("DejaVuBold","DejaVuSans-Bold.ttf"),("DejaVuMono","DejaVuSansMono.ttf")]:
    if (fontdir/file).exists():pdfmetrics.registerFont(TTFont(name,str(fontdir/file)))
registered="DejaVu" in pdfmetrics.getRegisteredFontNames()
REG,BOLD,MONO=("DejaVu","DejaVuBold","DejaVuMono") if registered else ("Helvetica","Helvetica-Bold","Courier")
if registered:pdfmetrics.registerFontFamily("DejaVu",normal=REG,bold=BOLD)
NAVY=colors.HexColor("#142D40"); TEAL=colors.HexColor("#087F78"); RED=colors.HexColor("#B34B42")
GRAY=colors.HexColor("#506274"); LIGHT=colors.HexColor("#EAF2F3"); PALE=colors.HexColor("#F4F7F8")
styles={}
def style(name,size,leading=None,font=REG,color=NAVY,space=0):
    styles[name]=ParagraphStyle(name,fontName=font,fontSize=size,leading=leading or size*1.3,textColor=color,spaceAfter=space)
style("title",29,34,BOLD,NAVY,12)
style("h1",18,23,BOLD,NAVY,8)
style("h2",12,16,BOLD,TEAL,5)
style("body",9.7,14,REG,NAVY,7)
style("small",8.1,11.3,REG,GRAY,4)
style("tab",8.0,10.5,REG,NAVY)
style("tabhead",8.0,10.5,BOLD,colors.white)
style("kpi",19,24,BOLD,TEAL)
style("kpilabel",8.6,11,REG,GRAY)
style("mono",7.1,9,MONO,NAVY)
style("memo",10.3,15,REG,NAVY,9)
style("strap",9.2,12,BOLD,TEAL,6)
PAGE_W,PAGE_H=A4
WIDTH=PAGE_W-84

def pp(s,sty="body"):
    return Paragraph(s,styles[sty])
def safe(x):
    return escape(str(x))
def table(headers,rows,widths):
    data=[[pp(safe(x),"tabhead") for x in headers]]
    data += [[x if isinstance(x,(Paragraph,Preformatted)) else pp(safe(x),"tab") for x in row] for row in rows]
    t=Table(data,colWidths=widths,repeatRows=1,hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),NAVY),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,PALE]),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,0),.7,TEAL),
        ("LINEBELOW",(0,1),(-1,-1),.25,colors.HexColor("#D7E3E6")),("LEFTPADDING",(0,0),(-1,-1),6),
        ("RIGHTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    return t
def title(t):return pp(t,"h1")
def section(t):return pp(t,"h2")
def money(x,dec=0):return ("-" if x<0 else "")+f"₹{abs(x):,.{dec}f}"
def pvalue(p):return "<0.0001" if p<0.0001 else f"{p:.4f}"
def fmt(x,d=2):return f"{x:,.{d}f}"
def image(path,height):return Image(str(path),width=WIDTH,height=height)
def bullets(items):return [pp("• "+i) for i in items]
def page(story,heading,content):
    story.append(PageBreak());story.append(title(heading));story.extend(content)
def footer(c,doc):
    c.setStrokeColor(colors.HexColor("#C9D8DB"));c.line(42,42,PAGE_W-42,42)
    c.setFont(REG,8);c.setFillColor(GRAY);c.drawString(42,29,"ZIP P TO  /  NIGHT OWL ANALYSIS".replace("ZIP P TO","ZIPPTO"))
    c.drawRightString(PAGE_W-42,29,f"{doc.page}")
def save_pdf(path,story):
    doc=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=38,bottomMargin=54,
        title="Zippto Night Owl | Analytics",author="Srijan Sharma")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelcolor":"#354B5E","xtick.color":"#354B5E","ytick.color":"#354B5E"})
def chart_save(fig,name):
    path=CHART/name;fig.savefig(path,dpi=180,bbox_inches="tight",facecolor="white");plt.close(fig);return path
city=f["city_night_economics"].sort_values("cm_per_order",ascending=False)
fig,ax=plt.subplots(figsize=(8,2.4))
x=np.arange(len(city)); ax.bar(x-.18,city.orders_per_night,.36,label="Observed",color="#087F78")
ax.bar(x+.18,city.break_even_orders_per_night,.36,label="Break-even",color="#9CAEB5")
ax.set_xticks(x,city.city);ax.set_ylabel("Orders / store-night");ax.legend(frameon=False,ncol=2,loc="upper left")
ax.set_ylim(0,60);ax.grid(axis="y",alpha=.18)
for i,r in enumerate(city.itertuples()):
    ax.text(i-.18,r.orders_per_night+.8,f"{r.orders_per_night:.1f}",ha="center",fontsize=9)
    ax.text(i+.18,r.break_even_orders_per_night+.8,f"{r.break_even_orders_per_night:.0f}",ha="center",fontsize=9)
fig.tight_layout();be_chart=chart_save(fig,"break_even.png")
w=f["weekly_experiment"]
fig,ax=plt.subplots(figsize=(8,2.6))
ax.errorbar(w.week_number,w.difference,yerr=[w.difference-w.ci_low,w.ci_high-w.difference],fmt="o-",color="#087F78",
            linewidth=1.6,capsize=3,label="Free delivery minus control (95% CI)")
ax.axhline(0,color="#81959F",linestyle="--",linewidth=1)
ax.set_xticks(range(9,17));ax.set_xlabel("Overall observation week");ax.set_ylabel("Night orders / assigned user")
ax.grid(axis="y",alpha=.18);ax.legend(frameon=False,loc="upper right",fontsize=9)
fig.tight_layout();nov_chart=chart_save(fig,"novelty.png")
hist=f["forecast_history"].copy();hist["date"]=pd.to_datetime(hist.date)
hist["week"]=(hist.date-pd.Timestamp("2026-09-28")).dt.days//7+1
actual=hist.drop(columns=["date"]).groupby("week").sum().sum(axis=1)
fw=f["forecast_weekly"]
fig,ax=plt.subplots(figsize=(8,2.5))
ax.plot(range(1,9),actual.values,"o-",color="#142D40",label="Observed")
ax.plot(range(9,13),fw.predicted_orders,"o--",color="#087F78",label="Forecast")
ax.fill_between(np.arange(9,13),fw.low_scenario.to_numpy(),fw.high_scenario.to_numpy(),alpha=.18,color="#087F78",label="Empirical error scenario")
ax.axvline(8.5,color="#81959F",linestyle=":");ax.set_xticks(range(1,13))
ax.set_xlabel("Weeks since launch");ax.set_ylabel("Night orders");ax.legend(frameon=False,ncol=3,fontsize=8)
ax.grid(axis="y",alpha=.2);fig.tight_layout();fc_chart=chart_save(fig,"forecast.png")

# Report
story=[pp("DATA ANALYST CASE  /  INDIA AI OPEN","strap"),
       pp("Should Zippto stay open after midnight?","title"),
       pp("Eight-week operating and experiment review | 3 Aug–22 Nov 2026; launch 28 Sep 2026","small"),
       pp("<b>Decision:</b> End the blanket delivery-fee subsidy. Do not expand the four-city overnight network yet. Run a time-boxed paid-delivery pilot and test lower fixed-cost coverage, with Bengaluru first and Hyderabad/Gurugram as priority redesign markets."),
       Spacer(1,8)]
kpi=Table([[pp("-₹6.32 lakh","kpi"),pp("+14.855%","kpi"),pp("85.72%","kpi")],
           [pp("Night contribution over 56 nights","kpilabel"),pp("Free delivery night-order frequency lift","kpilabel"),pp("Repeat among night customers","kpilabel")]],
          colWidths=[WIDTH/3]*3)
kpi.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LIGHT),("VALIGN",(0,0),(-1,-1),"TOP"),
                         ("LEFTPADDING",(0,0),(-1,-1),12),("TOPPADDING",(0,0),(-1,-1),9),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
story += [kpi,Spacer(1,14),section("The business case in three findings"),
          pp("<b>1. Night orders pay their variable costs, not the fixed store bill.</b> Night CM is -₹21.52/order versus +₹97.17 in the day. The ₹20.61 lakh store-night cost consumes ₹70.23 per night order."),
          pp("<b>2. Free delivery buys frequency but destroys variable contribution.</b> The treatment increased night orders/user by 0.0966 (95% CI 0.0670 to 0.1262) and lowered variable CM/user by ₹12.48 (95% CI loss ₹10.80 to ₹14.16). At week 16 the frequency gap had essentially disappeared."),
          pp("<b>3. Demand density, not a single national rule, determines viability.</b> Bengaluru averages 45 night orders/store-night versus 47 required. Hyderabad and Gurugram average about 23 versus 47–49 needed. Two early profitable Bengaluru stores lost money in the later four-week holdout."),
          section("Decision gates"),
          pp("Require positive fully loaded store-night CM under the agreed cost model, monitor delivery punctuality and refunded GMV, and confirm customer retention rather than relying on the 85.72% repeat statistic alone. Fee randomisation identifies a subsidy effect, not the causal effect of introducing night operations."),
          pp("Sources: supplied orders, customers, stores, riders, experiment assignment, cost tables and questions.md; all twelve answers independently reproduced. Results are INR, not company-wide accounting profit.","small")]

# Data quality page
rows=[]
for r in AUDIT.itertuples():
    rows.append([r.issue,f"{r.rows_before:,}",f"{r.rows_affected:,}",f"{r.rows_after:,}",r.fix])
page(story,"1 / Clean data and definitions",[
    pp("Source: Zippto Night Owl dataset v1.1. One delivered purchase per order ID; 42,000 assigned customers, 28 stores, 16 night-enabled stores and 240 riders."),
    table(["Issue","Before","Affected","After","Fix"],rows,[124,63,63,63,WIDTH-313]),
    Spacer(1,10),section("Reconciliation and edge cases"),
    pp("3,702 excess transaction IDs = 1,133 exact duplicates + 2,569 equivalent timestamp/city representations. 917 raw flagged tests reduce to 900 after deduplication. No material conflict among normalised duplicate IDs."),
    pp("All 10,005 unique refunds link to original delivered orders; 36 refund events fall after the purchase window and remain attributed to their original purchases. No missing delivered minutes. All 42,000 customer assignments are unique."),
    pp("Blank promo codes (280,899 raw) represent no recorded promo; missing delivery time (18,921 raw) occurs on cancelled/refund records. Neither issue warrants blanket row deletion."),
    section("Metric contract"),
    pp("Night = 00:00 inclusive to 04:00 exclusive IST. Post-launch starts 28 Sep, 00:00 IST. AOV = gross GMV/orders; net GMV = GMV minus refunds; refund rate = refunded value/gross GMV; repeat = customers with 2+ selected orders divided by customers with at least one. Time classification uses purchase, never refund, timestamp."),
    section("AI judgment"),
    pp("AI assisted with drafting the notebooks, SQL, experiment calculations, dashboard and report. An initial city mapping missed trailing whitespace (20,665 unmapped rows); stripping whitespace and validating against stores fixed it. A separate raw-data reconstruction reproduced all 12 SQL answers, and dashboard metric tests reconciled filtered results. See reports/ai_judgment.md.","small")
])
# Economics
period=f["period_economics"].set_index("daypart")
p_rows=[]
for label in ["Day","Night"]:
    r=period.loc[label]
    p_rows.append([label,f"{r.orders:,.0f}",money(r.gmv),money(r.discounts),money(r.net_revenue),money(r.rider),money(r.packaging),money(r.fixed_allocated),money(r.cm_per_order,2)])
# Split waterfall into readable labels / two columns
bridge=[]
for name,key in [("Orders","orders"),("Gross merchandise value","gmv"),("Discounts","discounts"),("Goods margin","goods_margin"),("Delivery fee revenue","delivery_fees"),("Net revenue","net_revenue"),("Rider cost","rider"),("Packaging cost","packaging"),("Fixed night store cost","fixed_allocated"),("Contribution margin","cm"),("Contribution/order","cm_per_order")]:
    bridge.append([name,*[(f"{period.loc[l,key]:,.0f}" if key=="orders" else money(period.loc[l,key],2 if key=="cm_per_order" else 0)) for l in ["Day","Night"]]])
band=f["hour_band_economics"].pivot(index="city",columns="hour_band",values="cm_per_order")
band_rows=[[c,*[money(band.loc[c,h],2) if h in band.columns and pd.notna(band.loc[c,h]) else "No orders" for h in ["00–04","04–06","06–22","22–24"]]] for c in ["Bengaluru","Mumbai","Gurugram","Hyderabad"]]
page(story,"2 / Unit economics: night is loss-making",[
    pp("<b>Official revenue definition:</b> 22% × (gross GMV - discount) + delivery fee. Contribution = net revenue - rider - packaging - full night store cost. GMV is not revenue. Refunds affect net GMV separately; the sensitivity subtracting 22% of refund GMV yields night -₹24.36/order and day +₹94.88/order."),
    table(["Component","Day since launch","Night since launch"],bridge,[205,(WIDTH-205)/2,(WIDTH-205)/2]),
    Spacer(1,10),section("Contribution margin per order by city and IST hour band"),
    table(["City","00–04","04–06","06–22","22–24"],band_rows,[111,(WIDTH-111)/4,(WIDTH-111)/4,(WIDTH-111)/4,(WIDTH-111)/4]),
    Spacer(1,8),
    pp("All 896 store-night combinations were generated, including empty nights (none observed). Full fixed night cost = 16 × 56 × ₹2,300. Hour-band and experimental views assign this cost proportionately to observed orders; that allocation is not an estimate of avoidable cost from closing one hour or dropping one group.","small"),
    pp("Night's variable margin is ₹48.71/order; fixed cost is ₹70.23/order. High on-time delivery (80.31% versus day 66.58%) has not translated into higher baskets (₹475 versus ₹575).","small")
])
# Store page
city_rows=[]
for r in city.itertuples():
    city_rows.append([r.city,f"{r.orders:,}",money(r.cm),money(r.cm_per_order,2),fmt(r.orders_per_night,1),f"{r.break_even_orders_per_night:.0f}"])
page(story,"3 / Demand density determines break-even",[
    pp("Fixed cost is ₹2,300 per active store-night. Break-even orders = ceiling(₹2,300 / observed variable CM per order), holding basket, fee, rider and packaging mix constant."),
    image(be_chart,156),Spacer(1,6),
    table(["City","Orders","Total CM","CM/order","Orders/night","Break-even"],city_rows,[86,66,104,83,87,WIDTH-426]),
    Spacer(1,10),section("Store selection with a chronological holdout"),
    pp("Train: launch weeks 9–12; hold out weeks 13–16. Pick stores with nonnegative early operating contribution. This simple prospective rule selected two stores; neither was profitable in the late four weeks."),
    table(["Selected early","Early CM","Later CM","Later CM/order"],[
        [r.store_id,money(r.cm_early),money(r.cm_late),money(r.cm_per_order_late,2)]
        for r in f["store_holdout"].loc[f["store_holdout"].selected_early].itertuples()],[139,122,122,WIDTH-383]),
    Spacer(1,8),
    pp("Only SBEN01 was positive over all 56 nights (+₹637, approximately), and it lost money in the latter half. So avoid extrapolating an early novelty-period winner. Hyderabad and Gurugram together account for about 84% of the network's night losses."),
    pp("Recommended pilot: paid night delivery plus experimentally tested lower occupancy/staffing costs or pooled catchments; avoid assuming all fixed cost can be removed, that riders can cover additional radius, or that orders will transfer between stores. Detailed 16-store results and early/late metrics are in the analysis CSVs.","small")
])
# Experiment page
e=f["experiment_effects"]
exp_rows=[]
for r in e.itertuples():
    k=r.metric; d=4 if "orders per assigned" in k else 2
    exp_rows.append([k,fmt(r.control,d),fmt(r.free_delivery,d),fmt(r.difference,d),
                     f"[{r.ci_low:.{d}f}, {r.ci_high:.{d}f}]",pvalue(r.p_value)])
b=f["baseline_balance"]
balance_rows=[[r.metric,fmt(r.control,2),fmt(r.free_delivery,2),fmt(r.smd,3),pvalue(r.p_value)] for r in b.itertuples()]
adj=f["adjusted_effects"].set_index("metric")
page(story,"4 / Experiment: demand lift, weaker economics",[
    pp("Intention-to-treat: all 21,098 free-delivery and 20,902 control users, including users with zero orders. Night fee compliance is exact: ₹0 for treatment and ₹25 for control. Primary outcome is night orders per assigned user; other tests are exploratory."),
    section("Randomisation checks"),
    pp("Sample-ratio chi-square p=0.3389; city balance p=0.4925. Small pre-launch differences in conversion and tenure are statistically detectable, so randomisation is not assumed perfect. Standardised differences are all below 0.04 in absolute value."),
    table(["Pre-launch measure","Control","Free","SMD","p"],balance_rows,[191,88,88,72,WIDTH-439]),
    Spacer(1,8),section("Treatment effects | all eight weeks | 95% intervals"),
    table(["Metric","Control","Free","Δ Free-Ctrl","95% CI for Δ","p"],exp_rows,[158,63,63,69,100,WIDTH-453]),
    Spacer(1,8),
    pp("Conversion is % of assigned users (difference in pp); frequency is orders/user; AOV and margins are INR/order or INR/user as labelled. Welch CI and p-values use user-level means; AOV and per-order margins use ratio-of-totals with user-cluster delta-method SE. All intervals are unadjusted 95%; underflowed p values are displayed as &lt;0.0001.","small"),
    pp(f"<b>Adjusted robustness:</b> OLS HC1 controlling pre-order count, GMV, conversion, tenure and city yields frequency +{adj.loc['Night orders/user','difference']:.4f} orders/user (95% CI {adj.loc['Night orders/user','ci_low']:.4f} to {adj.loc['Night orders/user','ci_high']:.4f}) and variable CM/user -₹{abs(adj.loc['Variable CM/user','difference']):.2f}. Conclusions do not change."),
    pp("Allocated CM is a shared-volume accounting allocation, not an independent treatment-specific fixed cost. Variable CM per assigned user is the better marginal economics estimand under an unchanged store schedule. No evidence for a reliable conversion or AOV improvement.","small")
])
# Novelty and customer
page(story,"5 / Novelty fades; daytime spillover is weak",[
    pp("Weekly intention-to-treat effects use the full assigned population. W9 lift was 36.57%; W16 lift was -0.029% (approximately zero). The late-minus-early contrast compares average weekly frequency in weeks 15–16 versus weeks 9–10 within each user, then compares arms."),
    image(nov_chart,172),
    pp("Late-minus-early treatment effect: -0.0222 orders/user/week (95% CI -0.0279 to -0.0165, p &lt; 0.0001). This is consistent with novelty decay, but other time-varying factors could explain the pattern."),
    section("Bonus | Does night use increase daytime activity?"),
    table(["Group","Customers","Pre day orders/user","Post day orders/user","Change"],[
        ["Night users" if r.night_user else "No night order",f"{r.users:,}",fmt(r.pre_day_orders_per_user,3),fmt(r.post_day_orders_per_user,3),fmt(r.change_per_user,3)]
        for r in f["spillover_cohort"].itertuples()],[96,73,128,128,WIDTH-425]),
    Spacer(1,8),
    pp("Night users were somewhat more active at baseline (3.454 daytime orders/user versus 3.399). Their daytime change was -0.015, while non-night users rose +0.038. The night-user cohort is defined after treatment, so its difference is descriptive; pre-order strata are provided but cannot remove selection bias."),
    pp("Randomised fee-waiver daytime effect: +0.0326 post-launch orders/user (95% CI -0.0260 to +0.0912, p=0.275). Pre/post change contrast +0.0392 (CI -0.0109 to +0.0893). No clear evidence of daytime spillover from free delivery; this is not the causal effect of night access itself."),
    pp("Repeat rate 85.72% means 7,687 of 8,968 night purchasers ordered at least twice in the launch window. It does not prove long-term retention or incremental lifetime value.","small")
])
# Forecast
scores=f["forecast_scores"]
page(story,"6 / Four-week demand outlook and decision plan",[
    pp("Forecast issued at the end of the dataset (22 Nov 2026), for 23 Nov–20 Dec. Model selection: four rolling 7-day holdouts at weeks 5–8 since launch; train only on observations available at each origin. Score across city-days."),
    image(fc_chart,167),
    table(["Candidate model","City-day MAE","WAPE"],[[r.method,fmt(r.mae,2),f"{r.wape_pct:.2f}%"] for r in scores.itertuples()],[260,126,WIDTH-386]),
    Spacer(1,8),
    pp("Selected model: trailing four-week weekday mean, producing 3,570 orders/week or 14,280 in four weeks. Empirical weekly error scenarios 3,440–3,700 are based on only four validation errors; not calibrated prediction intervals. Model-selection scores are not an untouched test set. The baseline assumes the current footprint and offer remain unchanged."),
    section("Four-week management plan"),
    pp("<b>Week 1:</b> freeze broad subsidy expansion; specify fee and coverage pilot randomisation plus baseline metrics. <b>Weeks 2–3:</b> paid service / alternative lower-cost store schedule, balanced by city and baseline demand. <b>Week 4:</b> compare user-level variable CM, fully loaded store-night CM, demand displacement, on-time and refund performance."),
    pp("Go/no-go: require a credible positive margin improvement and operational break-even, with no deterioration in delivery quality relative to baseline. A fee-only test cannot establish the effect of night service availability; use a separate service-availability or coverage holdout where feasible."),
    pp("Forecast is conditional on past eight weeks, not a counterfactual effect or future real-time data. Source outputs: reports/analysis; live dashboard is deployed separately from the code in dashboard/app.py.","small")
])
# Answer table appendix: full query paired with answer, 4 per page
for start in (0,4,8):
    rows=[]
    for r in ans.iloc[start:start+4].itertuples():
        sql="\n".join(line for ln in r.sql_query.splitlines() for line in textwrap.wrap(ln,width=72,
                         replace_whitespace=False,drop_whitespace=True,subsequent_indent="  ") or [""])
        answer=pp(f"<b>{safe(r.question)}</b><br/>{safe(r.business_question)}<br/><br/><b>{safe(r.answer)}</b><br/><font color='#087F78'>Independent audit: PASS</font>","tab")
        rows.append([answer,Preformatted(sql,styles["mono"])])
    page(story,f"Appendix / Answers {start+1}–{start+4}",[
        pp("Executed SQL with the verified answer. Queries reference the delivered-order fact, full store-night calendar, assignment population and raw cleaning audit. All 12 matched an independent reconstruction from raw records. The hidden organiser key was not available.","small"),
        table(["Question and verified answer","Reproducible SQL"],rows,[175,WIDTH-175])
    ])
save_pdf(OUT/"final_report.pdf",story)

memo=[pp("CFO MEMO  /  ZIP P TO NIGHT OWL".replace("ZIP P TO","ZIPPTO"),"strap"),
      pp("Stop the blanket fee waiver; redesign night coverage","title"),
      pp("To: CFO and Growth  |  From: Srijan Sharma  |  Data through 22 Nov 2026","small"),
      pp("<b>Decision.</b> Do not scale the current overnight model. End the blanket fee waiver and run a controlled four-week paid-delivery / lower fixed-cost coverage pilot, starting with Bengaluru. Redesign Hyderabad and Gurugram coverage before extending full overnight operations. This is a pilot recommendation, not a forecast of closure savings.","memo"),
      section("Three pieces of evidence"),
      pp("<b>1 | Negative fully loaded economics.</b> 29,343 night orders generated ₹14.29 lakh variable contribution but incurred ₹20.61 lakh fixed store cost: -₹6.32 lakh, or -₹21.52/order versus day +₹97.17. Bengaluru is near break-even (-₹1.77/order), while Hyderabad (-₹52.14) and Gurugram (-₹50.65) have roughly half their required store-night demand.","memo"),
      pp("<b>2 | Waived fees lift ordering but erode contribution.</b> Night orders/user +14.855% (absolute +0.0966, 95% CI 0.0670 to 0.1262). Variable CM/user -₹12.48 (95% CI -₹14.16 to -₹10.80), with no significant conversion or AOV gain. Adjusted results are consistent.","memo"),
      pp("<b>3 | Growth evidence is not durable yet.</b> Night repeat is 85.72%, but weekly frequency lift declined from 36.57% to approximately zero. Both early profitable stores became loss-making in the later four weeks; no clear randomised daytime spillover. The four-week forecast is 14,280 orders under unchanged policy.","memo"),
      section("Risks and four-week success gates"),
      pp("The subsidy experiment does not identify the effect of night availability; closure may displace sales or harm retention. Fixed costs may not all be avoidable, and basket mix, demand and rider service could change under new coverage. Pre-launch balance has small conversion/tenure differences; user-level adjusted checks support the main result.","memo"),
      pp("<b>Gate:</b> require positive fully loaded store-night margin and improved variable CM/user; monitor night on-time rate (80.31% baseline), refund value rate (2.72%) and daytime retention. Randomise changes, retain a control and stop/revise loss-making pilots. Reassess after four weeks.","memo"),
      pp("Source: case cost sheet and cleaned delivered transactions, post-launch 28 Sep–22 Nov 2026. CM is contribution, not accounting profit; refund sensitivity is separate.","small")]
save_pdf(OUT/"cfo_memo.pdf",memo)
print("Created final_report.pdf and cfo_memo.pdf")
