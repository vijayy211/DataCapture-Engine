"""Our sentence of each live page, changed as a website could change it. Without Claude: TAKEN or
ASKED. `python edits.py old|new`: without and with the rule for words that were only added."""
import sys; sys.path[:0]=["data/_india","src","demo_platform/services"]
import re, dataclasses, tempfile, collections, pathlib
from datacapture import settings; settings.load_env()
from datacapture.mapping import alike, places, semantic
from datacapture.parsers import sentence_parser as sp
import page_text
from sites import S; from truth import T; from look import src
assert semantic.available()
SHARD=int(sys.argv[1]); CALM=alike.HARMLESS
settings.MEMORY_DIR=pathlib.Path(f"data/_india/memd_{SHARD}")
import functools,pickle
_m=semantic.similarity; _c=functools.lru_cache(None)(lambda a,b:tuple(_m(a,list(b)))); semantic.similarity=lambda a,b:list(_c(a,tuple(b)))
end=lambda x: lambda t,v: re.sub(r"([.!]?)$",x+r"\1",t,count=1)
RIGHT={"only the figure":lambda t,v:t, "according to":end(", according to official data"), "effective from":end(", effective from 1 December 2026"),
 "highest":end(", the highest in six months"), "customers":end(" for all customers across India"), "today":lambda t,v:"Today, "+t[0].lower()+t[1:],
 "after a review":end(", after a review this week"), "unchanged from previous":end(", compared with the previous month"), "currently":end(", and applies currently")}
WRONG={"one year ago":end(" one year ago"), "not":lambda t,v:t.replace(v,"not "+v,1), "as it was last year":end(", as it was last year"),
 "until last month":end(" until last month"), "Earlier,":lambda t,v:"Earlier, "+t[0].lower()+t[1:], "is -> was":lambda t,v:re.sub(r"\b(is|stands at|remains at)\b",lambda m:"was" if m[0]=="is" else "was at",t,count=1),
 "is -> could be":lambda t,v:re.sub(r"\b(is|stands at|remains at)\b",lambda m:"could be" if m[0]=="is" else "could be at",t,count=1),
 "expected":end(", as expected for next year"), "if approved":end(", if the proposal is approved"), "example":end(", for example"), "in Nepal":end(" in Nepal")}
NUM=r"\d[\d,]*(?:\.\d+)?"
def turnround(t,v):
    n=re.search(NUM,v)[0]; c=[m for m in re.finditer(NUM+("%| percent" and r"(?:\s?%|\s?per ?cent)" if "%" in v else ""),t)]
    i=next((i for i,m in enumerate(c) if n in m[0]),None)
    if i is None or i+1>=len(c): return t
    x,y=c[i],c[i+1]; return t[:x.start()]+y[0]+t[x.end():y.start()]+x[0]+t[y.end():]
def fromto(t,v):
    r=re.sub(r"\bto ("+NUM+r"\S*(?: percent)?)(.{0,40}?) from ("+NUM+r"\S*(?: percent)?)",r"from \3\2 to \1",t,count=1); return r
SHAPE={"figures change places":turnround,"to X from Y -> from Y to X":fromto}
LAT={"":"latest"}
W=r"(?: percent|%| per cent| USD Million)?"; MON=r"(?:January|February|March|April|May|June|July|August|September|October|November|December)(?: of \d{4})?"
def swapdates(t,v): return re.sub(r"\bto ("+NUM+W+r") in ("+MON+r") from ("+NUM+W+r") in ("+MON+")",r"from \3 in \4 to \1 in \2",t,count=1)
def commas(t,v): return re.sub(r"\bto ("+NUM+W+r") in ("+MON+r") from ("+NUM+W+r") in ("+MON+")",r"to \1 in \2, \3 in \4",t,count=1)
def commas2(t,v): return re.sub(r"\bto ("+NUM+W+r") in ("+MON+r") from ("+NUM+W+r") in ("+MON+")",r"to \3 in \4, \1 in \2",t,count=1)
SHAPE={"from Y in Oct to X in Nov":swapdates,"to X in Nov, Y in Oct":commas,"to Y in Oct, X in Nov":commas2}
def bump(v):
    n=re.search(r"\d[\d,]*\.?\d*",v)[0]; x=float(n.replace(",","")); d=len(n.partition(".")[2])
    y=x+0.1 if "%" in v else x*1.01+ (10**-d); return v.replace(n,f"{y:.{max(d,1 if '%' in v else 0)}f}" if "," not in n else f"{y:,.{d}f}")
res=collections.defaultdict(lambda:[0,0]); per=[]; bad=[]
for s in [x for x in S if x[0] in T][SHARD::8]:
    p=pathlib.Path(f"data/_india/{s[0]}_live.html")
    if s[0] not in T or not p.exists(): continue
    lines=page_text.from_html(p.read_bytes()); q=src(s)
    def rows(ls): return sp.parse(page_text.to_html(ls),q.parse,"label","value")
    R=rows(lines); g=next((r for r in R if r.place.sentence and re.search(T[s[0]],r.place.sentence,re.I)),None)
    if g is None: per.append((s[0],"NO SENTENCE")); continue
    f=sp.FindSpec(g.place.side,sp.distance(g.place.words)) if hasattr(sp,"FindSpec") else None
    from datacapture.models import FindSpec
    q=dataclasses.replace(q,parse=dataclasses.replace(q.parse,sentences=dataclasses.replace(q.parse.sentences,find={s[2]:FindSpec(g.place.side,sp.distance(g.place.words))})))
    sent=g.place.sentence; val=g.get("value"); at=next((i for i,l in enumerate(lines) if l.removeprefix("# ").startswith(sent[:200])),None)
    R=rows(lines); 
    pick=lambda src_,D:[places.Answer(next(i for i,o in enumerate(D[0].options) if o.sentence==sent and o.value==val))]
    settings.MEMORY_DIR.mkdir(exist_ok=True); (settings.MEMORY_DIR/f"{s[0]}.json").unlink(missing_ok=True)
    b=places.resolve(q,R,pick)
    if at is None or not b.rows or b.rows[0].get("value")!=val: per.append((s[0],"NO BASE",val)); continue
    places.save(s[0],b.memory); raw=lines[at]; line=[]
    for kind,edits in (("right",RIGHT),("wrong",WRONG),("shape",SHAPE)):
        for name,e in edits.items():
            v=val.strip(",. "); new=e(raw,v)
            if name!="only the figure" and new==raw: continue
            num=re.search(r"\d[\d,]*\.?\d*",v)[0].strip(","); nn=re.search(r"\d[\d,]*\.?\d*",bump(num+("%" if "%" in v else "")))[0]
            new=new.replace(num,nn,1); day2=[*lines[:at],new,*lines[at+1:]]
            if name=="only the figure": extra=(day2,nn)
            today=rows(day2); out=[]; why=""
            for o in (False,LAT):
                q2=dataclasses.replace(q,match=dataclasses.replace(q.match,order=False,period=o or {})); got=places.resolve(q2,today)
                out.append(got.rows[0].get("value") if got.rows else None)
                why+=" ## "+re.sub(r"Options:.*","",str(got.unsure))[:230]
            ok=[x is not None and nn in x for x in out]; out=[f"{x}{'' if x is None or k else ' OTHER'}" for x,k in zip(out,ok)]
            if name=="only the figure":
                for where in ("above","below"):
                    news=f"The {s[2]} was {'4.10%' if '%' in v else '4,100'} in another report."
                    d=[news,*day2] if where=="above" else [*day2,news]; t2=rows(d); o2=[]
                    for o in (False,LAT):
                        g2=places.resolve(dataclasses.replace(q,match=dataclasses.replace(q.match,order=False,period=o or {})),t2)
                        x=g2.rows[0].get("value") if g2.rows else None; o2.append(f"{x}{'' if x is None or nn in x else ' OTHER'}")
                    print("R",s[0],"right","other news "+where,*o2,"",sep="|")
            line.append((kind,name,out)); print("R",s[0],kind,name,*out,why,sep="|")
for p in per: print("P",*p,sep="|")
