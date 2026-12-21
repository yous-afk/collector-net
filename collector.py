"""THE NET: run every 15 min (cron). Stdlib only, public Binance endpoints, no API key, near-zero cost.
First run backfills ~41 days of hourly + 500 days of daily candles, later runs top up."""
import sqlite3, json, time, urllib.request, os, sys
API = os.environ.get("BINANCE_API", "https://api.binance.com").rstrip("/")
SYMS = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "net.db")
def get(path):
    with urllib.request.urlopen(API + path, timeout=20) as r:
        return json.load(r)
db = sqlite3.connect(DB)
db.executescript("""create table if not exists ticks(ts integer,sym text,price real,chg24 real,high24 real,low24 real,qvol real);
create table if not exists klines(sym text,iv text,t integer,o real,h real,l real,c real,v real,primary key(sym,iv,t));""")
first = db.execute("select count(*) from klines").fetchone()[0] == 0
failures = []
for s in SYMS:
    try:
        t = get(f"/api/v3/ticker/24hr?symbol={s}&type=MINI")
        o, p = float(t["openPrice"]), float(t["lastPrice"])
        db.execute("insert into ticks values(?,?,?,?,?,?,?)",
                   (int(time.time()), s, p, (p / o - 1) * 100, float(t["highPrice"]), float(t["lowPrice"]), float(t["quoteVolume"])))
        for iv, lim in (("1h", 1000 if first else 48), ("1d", 500 if first else 30)):
            for k in get(f"/api/v3/klines?symbol={s}&interval={iv}&limit={lim}"):
                db.execute("insert or replace into klines values(?,?,?,?,?,?,?,?)", (s, iv, k[0], *map(float, k[1:6])))
        db.commit()
    except Exception as e:
        failures.append(f"{s}: {e}")
        print(s, "error:", e, file=sys.stderr)

if failures:
    raise SystemExit("Collection failed; no post pack will be built:\n" + "\n".join(failures))
