import sys; sys.path.insert(0,"data/_real")
from datacapture import settings; settings.load_env(); settings.bootstrap_tls()
import requests, pathlib, concurrent.futures as cf
from cand import C
from datacapture.models import *
from datacapture.config.loader import parse_source
from datacapture.parsers import sentence_parser as sp
FIND={'goodreturns':('before',10),'census':('after',45)}
def src(key,url,kw,typ,conf=80):
    f=FIND.get(key); extra=f', find: {{ "{kw}": {{ occurrence: {f[0]}, len: {f[1]} }} }}' if f else ''
    return parse_source(f'''key: {key}
name: "{key}"
kind: text
fetch: {{ url: "https://a.test/" }}
parse:
  shape: single
  sentences: {{ type: {typ}{extra} }}
match:
  name: label
  value: value
  only: ["{kw}"]
  order: false
  count: false
  confidence: {conf}
fields:
  - {{ target: "Name", source: "label", required: true }}
  - {{ target: "Value", source: "value", type: decimal, required: true }}
validation: {{ min_rows: 1 }}
''',pathlib.Path(key+".yaml"))
H={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
def f(c):
    try:
        r=requests.get(c[1],headers=H,timeout=25)
        if r.status_code!=200: return f"HTTP {r.status_code}",[]
        pathlib.Path(f"data/_real/{c[0]}_live.html").write_bytes(r.content)
        s=src(*c); return "ok",sp.parse(r.content,s.parse,s.match.name,s.match.value)
    except Exception as e: return type(e).__name__+" "+str(e)[:80],[]
if __name__=="__main__":
    with cf.ThreadPoolExecutor(10) as x:
        for c,(st,rows) in zip(C,x.map(f,C)):
            print("##",c[0],"|",c[2],"|",st,len(rows))
            for r in rows[:4]: print("    ",r.get("value"),"|",r.place.heading[:40],"|",r.place.sentence[:170])
