import sys; sys.path.insert(0,"data/_real")
import live,requests,pathlib
from sites import S
from datacapture.parsers import sentence_parser as sp
for s in S:
    p=pathlib.Path(f"data/_real/{s[0]}_live.html")
    if not p.exists():
        r=requests.get(s[1],headers=live.H,timeout=25); p.write_bytes(r.content)
    c=live.src(*s); rows=sp.parse(p.read_bytes(),c.parse,"label","value")
    print("##",s[0],len(rows))
    for i,r in enumerate(rows[:9]): print("  ",i+1,r.get("value"),r.place.side,r.place.words,"|",r.place.heading[:35],"|",r.place.sentence[:150])
