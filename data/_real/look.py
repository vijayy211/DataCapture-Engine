import sys; sys.path.insert(0,"data/_real")
import pathlib,re,json
from datacapture.parsers import sentence_parser as sp
A=pathlib.Path("data/_real/arch")
def show(k,d,pat,n=5):
    for h in sorted(A.glob(k+"_*.html")):
        dt=h.with_suffix(".date").read_text()
        if d and dt not in d: continue
        L=[s.text for s in sp.sentences(h.read_bytes())]
        m=[t for t in L if re.search(pat,t,re.I)]
        print("##",k,dt,"bytes",h.stat().st_size,"sentences",len(L)); [print("    ",t[:210]) for t in m[:n]]
show("bls",["20261202"],r"\d percent|all items|index",6)
show("ons",["20261201","20261215","20260902"],r"CPI|%",6)
show("halifax",["20261130","20261216","20260823","20261108"],r"%",6)
show("usinflationcalculator",None,r"inflation rate.*\d%|\d% for",3)
show("bajajfinserv",None,r"repo rate.*%",5)
show("redfin",None,r"home prices.*%",3)
show("newyorkfed",["20260901","20261014"],"inflation expectations",3)
