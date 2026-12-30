import sys; sys.path.insert(0,"data/_real")
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, json, time, pathlib, concurrent.futures as cf
from datetime import datetime as D
from sites import S
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
R=pathlib.Path("data/_real/snap"); R.mkdir(exist_ok=True)
def get(u,**k):
    for w in (0,8,20,40):
        time.sleep(w)
        try:
            r=requests.get(u,headers=H,timeout=60,**k)
            if r.status_code not in(429,503,504): return r
        except requests.RequestException: pass
def day(t): return D.strptime(t[:8],"%Y%m%d")
def f(s):
    d=R/s[0]; d.mkdir(exist_ok=True)
    r=get("https://web.archive.org/cdx/search/cdx",params={"url":s[1],"output":"json","from":"20260101","filter":"statuscode:200","fl":"timestamp","collapse":"timestamp:8"})
    if r is None or r.status_code!=200: return s[0],"no list",0
    T=[x[0] for x in r.json()[1:]] if r.text.strip() else []
    daily=T[-6:]                                   # the last 6 days that were saved
    monthly=list({t[:6]:t for t in reversed(T)}.values())[::-1][-8:]      # first of each month
    json.dump({"daily":daily,"monthly":monthly},open(d/"index.json","w")); ok=0
    for t in sorted({*daily,*monthly}):
        p=d/(t+".html")
        if not p.exists():
            q=get(f"https://web.archive.org/web/{t}id_/{s[1]}"); time.sleep(.5)
            if q is not None and q.status_code==200: p.write_bytes(q.content)
        ok+=p.exists()
    return s[0],f"{len(T)} days saved, daily {daily[0][:8] if daily else '-'}..{daily[-1][:8] if daily else '-'}, months {len(monthly)}",ok
with cf.ThreadPoolExecutor(4) as x:
    for r in x.map(f,S): print(*r,flush=True)
