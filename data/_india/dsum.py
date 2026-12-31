import glob,collections
t=collections.defaultdict(lambda:[0]*5); gone=set()
for f in glob.glob("data/_india/d?.txt"):
    for l in open(f,encoding="utf-8"):
        x=l.rstrip().split("|")
        if x[0]!="R" or x[1] in("au_toll","bt_toll"): continue
        g=(x[2],x[3] if x[2]=="shape" else "Nepal" if "Nepal" in x[3] else "news" if "news" in x[3] else "edits"); v=t[g]; v[0]+=1
        for i in(0,1): v[1+i]+=x[4+i]!="None"; v[3+i]+="OTHER" in x[4+i] and x[1]!="pb_gst"
        if x[4]!=x[5] or x[2]=="shape": print(x[1:6],"|".join(x[6:]).split("##")[-1][-240:] if x[5]=="None" else "")
print("n, taken off/latest, other figure off/latest")
for k,v in t.items(): print(k,v)
