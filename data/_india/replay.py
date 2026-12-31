"""The real versions of each page, oldest first. `python replay.py`: without and with the rule."""
import sys; sys.path[:0]=["data/_india","src"]
import re, dataclasses, pathlib, shutil
from datacapture import settings; settings.load_env()
from datacapture.mapping import alike, places, semantic
from datacapture.models import FindSpec
from datacapture.parsers import sentence_parser as sp
from sites import S; from truth import T; from look import src
assert semantic.available(); CALM=alike.HARMLESS
OTHER={"te_repo":"tradingeconomics","bb_repo":"bankbazaar","bf_repo":"bajajfinserv","gr_gold":"goodreturns"}
for mode,calm in (("old",tuple(alike.TURN_GROUPS)),("new",CALM)):
    alike.HARMLESS=calm; settings.MEMORY_DIR=pathlib.Path("data/_india/mem_r_"+mode); shutil.rmtree(settings.MEMORY_DIR,ignore_errors=True)
    c=dict(right=0,claude=0,held=0,wrong=0)
    for s in S:
        k=s[0]
        if k not in T: continue
        v={}
        for folder,name in (("data/_india/arch",k),*((("data/_real/arch",OTHER[k]),) if k in OTHER else ())):
            for h in pathlib.Path(folder).glob(name+"_*.html"): v[h.with_suffix(".date").read_text()]=h
        v["20261231"]=pathlib.Path(f"data/_india/{k}_live.html"); q=src(s); base=False
        for d,h in sorted(v.items()):
            try: rows=sp.parse(h.read_bytes(),q.parse,"label","value")
            except Exception as e: print(mode,k,d,"UNREADABLE",type(e).__name__); continue
            g=next((r for r in rows if r.place.sentence and re.search(T[k],r.place.sentence,re.I)),None); val=g.get("value") if g else None
            def ask(_,D):
                asked.extend(D); return [places.Answer(next((i for i,o in enumerate(x.options) if g and o.sentence==g.place.sentence and o.value==val),None)) for x in D]
            asked=[]
            if not base:
                if not g: continue
                q=dataclasses.replace(q,parse=dataclasses.replace(q.parse,sentences=dataclasses.replace(q.parse.sentences,find={s[2]:FindSpec(g.place.side,sp.distance(g.place.words))})))
                rows=sp.parse(h.read_bytes(),q.parse,"label","value"); p=places.resolve(q,rows,ask); places.save(k,p.memory); base=True; continue
            p=places.resolve(q,rows,ask); got=p.rows[0].get("value") if p.rows else None
            st="claude" if asked else "held" if got is None else "right" if got==val else "wrong"
            c[st]+=1
            if p.rows: places.save(k,p.memory)
            print(mode,k,d,st,"got",got,"truth",val,"|",(re.split(r"; ",asked[0].why)[-1][:140] if asked else p.rows[0].place.sentence[:140] if p.rows else ""))
    print("STAT",mode,c)
