import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, subprocess
plt.rcParams['text.parse_math']=False
from matplotlib.patches import FancyBboxPatch
from data import *
from scripts.ffmpeg_utils import check_returncode, ffmpeg_binary
from scripts.chart_utils import level_question, padded_price_range
W=1080
W,H,FPS,DUR=1080,1920,30,14
N=FPS*DUR
ease=lambda t:1-(1-min(max(t,0),1))**3
x=np.arange(14); xs=np.linspace(0,13,400)
bi=np.interp(xs,x,btc); ei=np.interp(xs,x,[v/eth[0]*btc[0] for v in eth])
fig=plt.figure(figsize=(W/100,H/100),dpi=100); fig.patch.set_facecolor(BG)
bgax=fig.add_axes([0,0,1,1]); bgax.set_xlim(0,W); bgax.set_ylim(0,H); bgax.axis("off")
ax=fig.add_axes([.09,.22,.84,.40]); ax.set_facecolor(BG)
for s in ax.spines.values(): s.set_visible(False)
ax.tick_params(colors=MUT,labelsize=15); ax.grid(axis="y",color="#2B3139",lw=1)
y_lo,y_hi=padded_price_range([*btc,*ei],(LV['BTC']['res'],LV['BTC']['sup2']),padding=.08)
ax.set_xlim(0,13.6); ax.set_ylim(y_lo,y_hi); ax.set_xticks(x[::3]); ax.set_xticklabels(days[::3])
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,_:f"${v/1000:.0f}K"))
ax.axhline(LV['BTC']['sup2'],color=MUT,ls="--",lw=1.5); ax.text(.02,LV['BTC']['sup2'],f"{fmt(LV['BTC']['sup2'])} support",transform=ax.get_yaxis_transform(),color=MUT,fontsize=15,va="bottom",bbox=dict(facecolor=BG,edgecolor="none",pad=1.5,alpha=.88))
l1,=ax.plot([],[],color=GOLD,lw=6,solid_capstyle="round"); dot,=ax.plot([],[],"o",color=GOLD,ms=16)
l2,=ax.plot([],[],color=BLUE,lw=5,solid_capstyle="round"); dot2,=ax.plot([],[],"o",color=BLUE,ms=14)
bgax.add_patch(FancyBboxPatch((0,H-30),W,30,boxstyle="square,pad=0",fc=GOLD,ec="none"))
t_title=bgax.text(70,1760,"",color=TXT,fontsize=52,fontweight="bold")
t_sub=bgax.text(70,1700,"",color=MUT,fontsize=24)
t_price=bgax.text(70,1500,"",color=GOLD,fontsize=70,fontweight="bold")
t_eth=bgax.text(70,1410,"",color=BLUE,fontsize=40,fontweight="bold")
t_q1=bgax.text(540,290,"",color=TXT,fontsize=46,fontweight="bold",ha="center",va="center")
t_q2=bgax.text(540,145,"",color=GOLD,fontsize=34,fontweight="bold",ha="center")
t_ft=bgax.text(540,70,f"Binance spot | {STAMP} | Not financial advice",color=MUT,fontsize=16,ha="center")
p=subprocess.Popen([ffmpeg_binary(),"-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgba","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
 "-c:v","libx264","-pix_fmt","yuv420p","-crf","18","-movflags","+faststart",OUT+"/video.mp4"],stdin=subprocess.PIPE)
for f in range(N):
    t=f/FPS
    # intro 0-1.2s fade in title
    a=ease(t/.8)
    t_title.set_text("BTC vs ETH"); t_title.set_alpha(a); t_sub.set_text("Daily market pulse"); t_sub.set_alpha(a)
    # BTC draw 0.8-6.0s
    k=int(ease((t-.8)/5.2)*(len(xs)-1)) if t>.8 else 0
    l1.set_data(xs[:k+1],bi[:k+1]); dot.set_data([xs[k]],[bi[k]]) if t>.8 else dot.set_data([],[])
    if t>.8:
        v=np.interp(xs[k],x,btc); t_price.set_text(f"BTC ${v:,.0f}")
    # ETH overlay 6.2-11s (rebased to BTC start so lines compare)
    if t>6.2:
        k2=int(ease((t-6.2)/4.5)*(len(xs)-1))
        l2.set_data(xs[:k2+1],ei[:k2+1]); dot2.set_data([xs[k2]],[ei[k2]])
        ev=np.interp(xs[k2],x,eth); pe=(ev/eth[0]-1)*100
        t_eth.set_text(f"ETH ${ev:,.0f}   {pe:+.1f}% (14d)")
    # outro question 11.2-14
    qa=ease((t-11.2)/.8)
    t_q1.set_text(level_question(LV['BTC']['res'],LV['BTC']['sup2'],fmt) if t>11.2 else ""); t_q1.set_alpha(qa)
    t_q2.set_text("Vote in the comments" if t>11.5 else ""); t_q2.set_alpha(ease((t-11.5)/.8))
    fig.canvas.draw(); p.stdin.write(np.asarray(fig.canvas.buffer_rgba()).tobytes())
p.stdin.close(); check_returncode(p.wait()); print("video ok")
