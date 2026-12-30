import sys; sys.path.insert(0,"data/_real")
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, time, re, pathlib, json, concurrent.futures as cf
from sites import S
R=pathlib.Path("data/_real/arch"); R.mkdir(exist_ok=True)
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
dead={}
def f(j):
    s,d=j
    if dead.get(s[0],0)>=3: return
    out=R/f"{s[0]}_{d}.html"
    if out.exists(): return
    for n in range(2):
        try:
            r=requests.get(f"https://web.archive.org/web/{d}id_/{s[1]}",headers=H,timeout=20)
            m=re.search(r"/web/(\d{8})\d*id_",r.url)
            if r.status_code==200 and m:
                out.write_bytes(r.content); (R/f"{s[0]}_{d}.date").write_text(m[1]); print("ok",s[0],d,m[1],len(r.content),flush=True); time.sleep(1); return
            print("no",s[0],d,r.status_code,flush=True)
            if r.status_code==429: time.sleep(30)
            else: break
        except requests.RequestException as e: print("err",s[0],d,type(e).__name__,flush=True); time.sleep(3)
    dead[s[0]]=dead.get(s[0],0)+1
J=[(s,d) for d in("20261201","20261001","20261222","20261101","20261215","20260901","20261225") for s in S]
with cf.ThreadPoolExecutor(2) as x: list(x.map(f,J))
print("DONE",flush=True)
