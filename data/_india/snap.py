import sys; sys.path[:0]=["data/_india","src"]
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, time, re, pathlib
from sites import S
from truth import T
R=pathlib.Path("data/_india/arch"); H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
for d in("20261201","20261015","20260901","20261101","20261215"):
    for s in S:
        out=R/f"{s[0]}_{d}.html"
        if s[0] not in T or out.exists(): continue
        time.sleep(5)
        try: r=requests.get(f"https://web.archive.org/web/{d}id_/{s[1]}",headers=H,timeout=30)
        except requests.RequestException as e: print("err",s[0],d,type(e).__name__,flush=True); continue
        m=re.search(r"/web/(\d{8})\d*id_",r.url)
        if r.status_code==200 and m: out.write_bytes(r.content); (R/f"{s[0]}_{d}.date").write_text(m[1]); print("ok",s[0],d,m[1],flush=True)
        else:
            print("no",s[0],d,r.status_code,flush=True)
            if r.status_code==429: time.sleep(max(60,int(r.headers.get("retry-after") or 0)))
print("DONE",flush=True)
