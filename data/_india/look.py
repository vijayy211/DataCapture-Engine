import sys; sys.path[:0]=["data/_india","src"]
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, pathlib, time, collections, concurrent.futures as cf
from sites import S
from urllib.parse import urlsplit
from datacapture.config.loader import parse_source
from datacapture.parsers import sentence_parser as sp
R=pathlib.Path("data/_india")
def src(s,extra="",conf=80):
    return parse_source(f'''key: {s[0]}
name: "x"
kind: text
fetch: {{ url: "https://a.test/" }}
parse: {{ shape: single, sentences: {{ type: {s[3]}{extra} }} }}
match: {{ name: label, value: value, only: ["{s[2]}"], order: false, confidence: {conf} }}
fields:
  - {{ target: "Name", source: "label", required: true }}
  - {{ target: "Value", source: "value", required: true }}
''',pathlib.Path(s[0]+".yaml"))
def site(group):
    out=[]
    for i,s in enumerate(group):
        p=R/f"{s[0]}_live.html"
        if not p.exists():
            if i: time.sleep(3)
            try:
                r=requests.get(s[1],headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},timeout=20)
                if r.status_code!=200: out.append((s,f"HTTP {r.status_code}",[])); continue
                p.write_bytes(r.content)
            except Exception as e: out.append((s,type(e).__name__,[])); continue
        try: q=src(s); out.append((s,"ok",sp.parse(p.read_bytes(),q.parse,"label","value")))
        except Exception as e: out.append((s,"parse "+type(e).__name__,[]))
    return out
if __name__=="__main__":
    g=collections.defaultdict(list)
    for s in S: g[urlsplit(s[1]).netloc].append(s)
    with cf.ThreadPoolExecutor(8) as x:
        for o in x.map(site,g.values()):
            for s,st,rows in o:
                print("##",s[0],st,len(rows))
                seen=set()
                for r in rows:
                    t=r.place.sentence
                    if not t or t in seen: continue
                    seen.add(t)
                    if len(seen)<=5: print("   ",r.get("value"),"|",r.place.heading[:30],"|",t[:150])
