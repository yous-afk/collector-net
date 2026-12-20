import json, os
BG="#0B0E11"; GOLD="#F0B90B"; TXT="#EAECEF"; MUT="#848E9C"; GRN="#0ECB81"; RED="#F6465D"; BLUE="#4C8DF6"
_p=os.path.join(os.path.dirname(os.path.abspath(__file__)),"digest.json")
D=json.load(open(_p))  # run digest.py first
btc,eth,bnb=D["closes"]["BTC"],D["closes"]["ETH"],D["closes"]["BNB"]
days,ch24,LV,EXP,STAMP=D["days"],D["ch24"],D["levels"],D["experiment"],D["stamp"]
OUT=os.environ.get("OUT",os.path.join(os.path.dirname(os.path.abspath(__file__)),"out")); os.makedirs(OUT,exist_ok=True)
def fmt(v): return f"${v/1000:.1f}K" if v>=10000 else f"${v:,.0f}"
