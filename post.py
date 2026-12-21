"""Turns digest.json into post.md (the Square text). Fails if market data is stale."""
import json, os, sqlite3, time, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
db = sqlite3.connect(os.path.join(HERE, "net.db"))
for s in ("BTCUSDT", "ETHUSDT", "BNBUSDT"):
    ts = db.execute("select max(ts) from ticks where sym=?", (s,)).fetchone()[0]
    if not ts or time.time() - ts > 1800:
        raise SystemExit(f"Stale data for {s}, not posting")
d = json.load(open(os.path.join(HERE, "digest.json")))
last, lv, e = d["last"], d["levels"]["BTC"], d["experiment"]
evening = os.environ.get("POST_SLOT") == "evening"
out = [f"{'Evening check-in' if evening else 'Morning market snapshot'} | {dt.datetime.now():%b %d}", ""]
out += [f"${k} {last[k]:,.2f} | 24h {d['ch24'][k]:+.2f}% | 7d {d['perf'][k]['d7']:+.1f}%" for k in ("BTC", "ETH", "BNB")]
out += ["", f"$BTC levels: resistance {lv['res']:,.0f}, support {lv['sup2']:,.0f}", "",
        f"Quick experiment (${e['sym']}): {e['name']}. {e['rule']}."]
if e["kind"] == "pattern":
    out.append(f"Backtest: {e['n']} samples, avg {e['avg']:+.2f}%, hit rate {e['hit']}%. Fees and slippage not included; past results can fail.")
out += ["", f"Which comes first: a break above {lv['res']:,.0f} or a retest of {lv['sup2']:,.0f}? Tell me below.",
        "", "Not financial advice.", "#BTC #ETH #BNB #Crypto"]
open(os.path.join(HERE, "post.md"), "w").write("\n".join(out))
print("\n".join(out))
