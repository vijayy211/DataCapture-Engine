import sys,collections
L=[l.rstrip("\n").split("|") for i in range(4) for l in open(f"data/_india/e{i}.txt",encoding="utf-8")]
r=collections.defaultdict(lambda:[0,0,0]); sites=set()
for l in L:
    if l[0]=="P": print(*l)
    if l[0]!="R": 
        if l[0]!="P": print(l)
        continue
    sites.add(l[1])
    for k in((l[2],l[3]),(l[2],"TOTAL")): r[k][0]+=1; r[k][1]+=l[4]!="None"; r[k][2]+=l[5]!="None"
print(len(sites),"sites",*sorted(sites)); print("kind / change / n / taken before / taken after")
for k,v in r.items(): print(f"{k[0]:6}{k[1]:24}{v[0]:4}{v[1]:4}{v[2]:4}")
