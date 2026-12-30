"""Replay the real versions of each page, oldest first, through places.resolve().
first version: the right place is told (as a person/Claude does at the start).
A doubt is counted; then the right answer of that day is taken as Claude's answer."""
import sys; sys.path.insert(0,"data/_real")
import re, json, pathlib, shutil, dataclasses
from datacapture import settings; settings.load_env()
import live
from sites import S
from datacapture.parsers import sentence_parser as sp
from datacapture.mapping import places, semantic
from datacapture.models import FindSpec
mem=pathlib.Path("data/_real/mem"+"_".join(sys.argv[1:])); shutil.rmtree(mem,ignore_errors=True); settings.MEMORY_DIR=mem
# the sentence that gives the CURRENT figure, and side/words between name and value
import truth
assert semantic.available()
CONF=int(sys.argv[1]) if len(sys.argv)>1 else 80
if "updown" in sys.argv:
    from datacapture.mapping import alike
    alike.TURN_WORDS|=frozenset("up down higher lower rose fell increased decreased".split())
T={}; out=[]
for s in S:
    k=s[0]; files=[]
    for h in pathlib.Path("data/_real/arch").glob(k+"_*.html"):
        files.append((h.with_suffix(".date").read_text(),h))
    files.append(("20261229",pathlib.Path(f"data/_real/{k}_live.html")))
    files=[(d,h) for d,h in files if not (k=='halifax' and d in ('20261130','20261216'))]
    files=sorted({d:h for d,h in files}.items())
    src=live.src(*s,CONF); base=None; res=[]; prev=None
    for d,h in files:
        rows=sp.parse(h.read_bytes(),src.parse,"label","value")
        good=[i for i,r in enumerate(rows) if re.search(truth.T[k],r.place.sentence,re.I)]
        good=[i for i in good if truth.nth(k,rows,i)]
        val=rows[good[0]].get("value") if good else None
        if base is None:
            if not good: res.append((d,"NO-BASE",None,None,"")); continue
            r=rows[good[0]]
            find=FindSpec(r.place.side,sp.distance(r.place.words))
            src=dataclasses.replace(src,parse=dataclasses.replace(src.parse,sentences=dataclasses.replace(src.parse.sentences,find={s[2]:find})))
            rows=sp.parse(h.read_bytes(),src.parse,"label","value"); base=d
            good=[i for i,r in enumerate(rows) if re.search(truth.T[k],r.place.sentence,re.I) and truth.nth(k,rows,i)]
            p=places.resolve(src,rows,lambda q,D:[places.Answer(next(j for j,o in enumerate(D[0].options) if o.sentence==rows[good[0]].place.sentence and o.value==val),"base")])
            assert p.rows and p.rows[0].get("value")==val,(k,p); places.save(k,p.memory); res.append((d,"BASE",val,val,"")); continue

        asked=[]
        def ask(q,D):
            asked.extend(D); a=[]
            for x in D:
                j=next((j for j,o in enumerate(x.options) if good and o.sentence==rows[good[0]].place.sentence and o.value==val),None)
                a.append(places.Answer(j,"right one"))
            return a
        p=places.resolve(src,rows,ask)
        got=p.rows[0].get("value") if p.rows else None
        if asked: st="CLAUDE"; why=asked[0].why
        elif got is None: st="HELD"; why="; ".join(p.unsure)[:300]
        else: st="TAKEN"; why=p.rows[0].place.sentence
        if p.memory and p.rows: places.save(k,p.memory)
        res.append((d,st,got if st=="TAKEN" else None,val,why))
        prev=h.read_bytes()
    prev=None
    T[k]=res
    print("##",k)
    for r in res: print("  ",*r[:2],"got",r[2],"truth",r[3],"|",r[4][:420 if r[1]!="TAKEN" else 170])

def minus(k,why): return k in("redfin","halifax") and re.search(r"\bdown\b|\blower\b",why)
c=dict(right=0,claude=0,gone=0,wrong=0,sign=0); ch=dict(c); by={}
for k,R in T.items():
    b=dict(right=0,claude=0,gone=0,wrong=0,sign=0); pv=None
    for d,st,got,val,why in R:
        if st in("BASE","NO-BASE"): pv=val or pv; continue
        key="claude" if st=="CLAUDE" else "gone" if st=="HELD" else "sign" if got==val and minus(k,why) else "right" if got==val else "wrong"
        c[key]+=1; b[key]+=1
        if val!=pv: ch[key]+=1
        pv=val or pv
    by[k]=b
print("STAT",sys.argv[1:],"sites",sum(any(b.values()) for b in by.values()),"n",sum(c.values()),c,"| value changed:",sum(ch.values()),ch)
for k,b in by.items(): print("SITE",k,b)
W=[r[4] for R in T.values() for r in R if r[1]=="CLAUDE"]
print("WHY","topic",sum("another topic" in w for w in W),"swap",sum("swapped" in w for w in W),"score",sum(" is needed" in w and "topic" not in w for w in W),"alike",sum("almost alike" in w for w in W),"jump",sum("big jump" in w for w in W))
