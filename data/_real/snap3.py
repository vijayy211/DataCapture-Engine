import sys; sys.path.insert(0,"data/_real")
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, time, re, pathlib
from sites import S
R=pathlib.Path("data/_real/arch"); R.mkdir(exist_ok=True)
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
time.sleep(240)                                  # we were told to slow down
for d in("20261201","20261015","20261222","20261101","20260901","20261215"):
    for s in S:
        out=R/f"{s[0]}_{d}.html"
        if out.exists(): continue
        for n in range(3):
            time.sleep(8)
            try: r=requests.get(f"https://web.archive.org/web/{d}id_/{s[1]}",headers=H,timeout=30)
            except requests.RequestException as e: print("err",s[0],d,type(e).__name__,flush=True); break
            m=re.search(r"/web/(\d{8})\d*id_",r.url)
            if r.status_code==200 and m:
                out.write_bytes(r.content); (R/f"{s[0]}_{d}.date").write_text(m[1]); print("ok",s[0],d,m[1],len(r.content),flush=True); break
            print("no",s[0],d,r.status_code,r.headers.get("retry-after"),flush=True)
            if r.status_code!=429: break
            time.sleep(max(120,int(r.headers.get("retry-after") or 0)))
print("DONE",flush=True)
