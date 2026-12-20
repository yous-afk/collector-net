"""THE FISHER: run once per day before posting. Reads net.db, writes digest.json + digest.md (small, cheap to paste/upload)."""
import sqlite3, json, os, math, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
db = sqlite3.connect(os.path.join(HERE, "net.db"))
SYMS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "BNB": "BNBUSDT"}
def rows(sym, iv):
    return db.execute("select t,o,h,l,c from klines where sym=? and iv=? order by t", (sym, iv)).fetchall()
def tick(sym):
    return db.execute("select ts,price,chg24,high24,low24 from ticks where sym=? order by ts desc limit 1", (sym,)).fetchone()
closes, days, ch24, levels, last, perf = {}, None, {}, {}, {}, {}
for k, s in SYMS.items():
    d = rows(s, "1d")[-14:]
    tk = tick(s)
    price = tk[1] if tk else d[-1][4]
    closes[k] = [r[4] for r in d[:-1]] + [price]
    days = [dt.datetime.fromtimestamp(r[0] / 1000, dt.timezone.utc).strftime('%b %d') for r in d]
    ch24[k] = round(tk[2], 2) if tk else 0.0
    last[k] = price
    perf[k] = {"d7": round((price / closes[k][-8] - 1) * 100, 2), "d14": round((price / closes[k][0] - 1) * 100, 2)}
    res = max(r[2] for r in d[-7:]); sup1 = tk[4] if tk else d[-1][3]
    step = 5 * 10 ** (math.floor(math.log10(price)) - 1)
    levels[k] = {"res": res, "sup1": sup1, "sup2": math.floor(sup1 / step) * step}
# ---- experiments (tiny, honest backtests on collected history; fees/slippage NOT included) ----
cands = []
for k, s in SYMS.items():
    if k == "BNB": continue
    d = rows(s, "1d")[:-1]; h = rows(s, "1h")[:-1]
    def stat(name, rule, rets):
        if len(rets) >= 30:
            cands.append(dict(sym=k, name=name, rule=rule, n=len(rets), avg=round(sum(rets) / len(rets) * 100, 2), hit=round(sum(r > 0 for r in rets) / len(rets) * 100, 1)))
    stat("Dip bounce (daily)", "After a daily drop of 2%+, buy the close, sell next daily close",
         [d[i + 1][4] / d[i][4] - 1 for i in range(1, len(d) - 1) if d[i][4] / d[i - 1][4] - 1 <= -0.02])
    stat("Breakout follow-through (daily)", "After a close above the prior day's high, hold one day",
         [d[i + 1][4] / d[i][4] - 1 for i in range(1, len(d) - 1) if d[i][4] > d[i - 1][2]])
    r, i = [], 4
    while i < len(h) - 4:
        if h[i][4] / h[i - 4][4] - 1 <= -0.02: r.append(h[i + 4][4] / h[i][4] - 1); i += 4
        else: i += 1
    stat("4h flush bounce (hourly)", "After a 2%+ drop over 4 hours, buy, sell 4 hours later", r)
good = [c for c in cands if c["hit"] >= 55 and c["avg"] > 0]
if good:
    best = dict(max(good, key=lambda c: c["hit"] * c["avg"])); best["kind"] = "pattern"
else:
    d = rows("BTCUSDT", "1d")[-15:-1]; atr = sum((r[2] - r[3]) / r[4] for r in d) / len(d) * 100
    best = dict(kind="risk", sym="BTC", name="Risk-sizing trick", n=len(d), atr=round(atr, 2),
                rule=f"No pattern beat a coin flip with 30+ samples. Instead: stop = 1x daily range (~{atr:.1f}%), risk 1% of account, size = risk / stop")
best["others"] = cands
digest = dict(stamp=dt.datetime.now().strftime("%b %d, %H:%M"), days=days, closes=closes, last=last, ch24=ch24, perf=perf, levels=levels, experiment=best)
json.dump(digest, open(os.path.join(HERE, "digest.json"), "w"), indent=1)
md = [f"# Digest {digest['stamp']}"] + [f"- {k}: ${last[k]:,.2f} | 24h {ch24[k]:+.2f}% | 7d {perf[k]['d7']:+.1f}% | 14d {perf[k]['d14']:+.1f}% | res {levels[k]['res']:,.0f} sup {levels[k]['sup1']:,.0f}/{levels[k]['sup2']:,.0f}" for k in SYMS]
md.append(f"- Experiment: {best['name']} ({best['sym']}): {best['rule']}" + (f" | n={best['n']} avg {best['avg']:+.2f}% hit {best['hit']}%" if best['kind'] == 'pattern' else ""))
open(os.path.join(HERE, "digest.md"), "w").write("\n".join(md))
print("\n".join(md))
