import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, textwrap
from matplotlib.ticker import FuncFormatter
from matplotlib.patches import FancyBboxPatch
from data import *
plt.rcParams["font.family"]="DejaVu Sans"; plt.rcParams["text.parse_math"]=False
x=np.arange(len(btc)); rb=lambda s:[v/s[0]*100 for v in s]
# ===== IMAGE 1: chart + poll in one (1080x1350) =====
fig=plt.figure(figsize=(10.8,13.5),dpi=100); fig.patch.set_facecolor(BG)
a=fig.add_axes([.09,.50,.86,.33]); b=fig.add_axes([.09,.27,.86,.14]); p=fig.add_axes([0,0,1,.24]); p.axis("off"); p.set_xlim(0,1080); p.set_ylim(0,324)
for ax in (a,b):
    ax.set_facecolor(BG); [s.set_visible(False) for s in ax.spines.values()]; ax.tick_params(colors=MUT,labelsize=11); ax.grid(axis="y",color="#2B3139",lw=1)
lo,hi=min(btc)*.965,max(btc)*1.05
a.plot(x,btc,color=GOLD,lw=4,marker="o",ms=6); a.fill_between(x,btc,lo,color=GOLD,alpha=.10)
for lvl,lab,c,dy in [(LV["BTC"]["res"],"Resistance",RED,.020),(LV["BTC"]["sup2"],"Support",MUT,-.035)]:
    a.axhline(lvl,color=c,ls="--",lw=1.5,alpha=.8)
    a.text(len(x)-1,lvl+(hi-lo)*dy,f"{lab} {fmt(lvl)}",color=c,fontsize=12,ha="right",zorder=5,
           bbox=dict(facecolor=BG,edgecolor="none",pad=1.5,alpha=.88))
a.text(len(x)-1,hi-(hi-lo)*.09,fmt(btc[-1]),color=GOLD,fontsize=22,fontweight="bold",ha="right")
a.set_ylim(lo,hi); a.set_xlim(-.3,len(x)-.6); a.set_xticks(x[::2]); a.set_xticklabels(days[::2])
a.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"${v/1000:.0f}K")); a.set_title("BTC/USDT daily closes",color=TXT,fontsize=14,loc="left")
for s,c,l in [(rb(btc),GOLD,"BTC"),(rb(eth),BLUE,"ETH"),(rb(bnb),GRN,"BNB")]:
    b.plot(x,s,color=c,lw=3,label=l); b.text(len(x)-.4,s[-1],f"{l} {s[-1]-100:+.1f}%",color=c,fontsize=12,va="center",fontweight="bold")
b.axhline(100,color=MUT,ls=":",lw=1); b.set_xlim(-.3,len(x)+2.2); b.set_xticks(x[::3]); b.set_xticklabels(days[::3])
b.set_title("14-day performance, rebased to 100",color=TXT,fontsize=13,loc="left")
fig.text(.09,.935,"Daily Market Pulse",color=TXT,fontsize=34,fontweight="bold"); fig.text(.09,.905,f"{STAMP} | data: Binance",color=MUT,fontsize=15)
p.add_patch(FancyBboxPatch((40,20),1000,270,boxstyle="round,pad=0,rounding_size=24",fc="#181A20",ec=GOLD,lw=2.5))
p.text(70,240,f"POLL: break {fmt(LV['BTC']['res'])} or retest {fmt(LV['BTC']['sup2'])}?",color=GOLD,fontsize=25,fontweight="bold")
p.text(70,175,f"BTC {fmt(btc[-1])}  ({ch24['BTC']:+.2f}% 24h)",color=TXT,fontsize=21,fontweight="bold")
p.text(70,125,f"ETH {fmt(eth[-1])}  ({ch24['ETH']:+.2f}% 24h)",color=TXT,fontsize=21,fontweight="bold")
p.text(70,65,"Vote in the comments  |  Not financial advice",color=MUT,fontsize=16)
fig.savefig(f"{OUT}/image1_chart_poll.png",facecolor=BG); plt.close(fig)
# ===== IMAGE 2: quick experiment (1080x1080) =====
fig=plt.figure(figsize=(10.8,10.8),dpi=100); fig.patch.set_facecolor(BG)
ax=fig.add_axes([0,0,1,1]); ax.set_xlim(0,1080); ax.set_ylim(0,1080); ax.axis("off")
ax.add_patch(FancyBboxPatch((0,1040),1080,40,boxstyle="square,pad=0",fc=GOLD,ec="none"))
ax.text(60,950,"QUICK EXPERIMENT",color=GOLD,fontsize=24,fontweight="bold"); ax.text(60,870,EXP["name"],color=TXT,fontsize=44,fontweight="bold")
y=780
for line in textwrap.wrap(EXP["rule"],42): ax.text(60,y,line,color=TXT,fontsize=24); y-=46
if EXP["kind"]=="pattern":
    for i,(lab,val,c) in enumerate([("Samples",f"{EXP['n']}",TXT),("Avg result",f"{EXP['avg']:+.2f}%",GRN if EXP['avg']>0 else RED),("Hit rate",f"{EXP['hit']:.0f}%",TXT)]):
        x0=60+i*330; ax.add_patch(FancyBboxPatch((x0,360),300,180,boxstyle="round,pad=0,rounding_size=24",fc="#181A20",ec=GOLD,lw=2))
        ax.text(x0+150,470,val,color=c,fontsize=40,fontweight="bold",ha="center"); ax.text(x0+150,400,lab,color=MUT,fontsize=18,ha="center")
ax.text(60,290,"Backtest on collected Binance history. Fees, slippage and",color=MUT,fontsize=16); ax.text(60,260,"changing markets are NOT included. Past results can fail.",color=MUT,fontsize=16)
ax.text(60,180,"Test it on paper first. Never risk money you can't lose.",color=TXT,fontsize=22,fontweight="bold"); ax.text(60,90,f"{STAMP}  |  Experimental idea, not financial advice",color=MUT,fontsize=15)
fig.savefig(f"{OUT}/image2_experiment.png",facecolor=BG); plt.close(fig); print("images ok")
