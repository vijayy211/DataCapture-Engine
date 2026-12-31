import glob,collections,sys
sys.stdout.reconfigure(encoding="utf-8")
def load(p):
    d={}
    for f in glob.glob(p):
        for l in open(f,encoding="utf-8"):
            x=l.rstrip("\n").split("|")
            if x[0]=="R" and x[1] not in("au_toll","bt_toll"): d[tuple(x[1:4])]=(x[4],x[5],"|".join(x[6:]))
    return d
A,B=load("data/_india/before/o?.txt"),load("data/_india/o?.txt"); print(len(A),len(B))
t=collections.defaultdict(lambda:[0]*9)
for k,b in B.items():
    if k[2]=="figures change places": continue
    a=A[k]; g=(k[1],k[2] if k[1]=="shape" or "news" in k[2] else "edits")
    v=[*a[:2],*b[:2]]; t[g][0]+=1
    for i,x in enumerate(v): t[g][1+i]+= x!="None"; t[g][5+i]+= "OTHER" in x and k[0]!="pb_gst"
print("group n | taken: before false,true | after false,true | of them other figure, same four")
for k,v in t.items(): print(*k,v)
for k,b in B.items():
    a=A[k]
    if a[:2]!=b[:2] and k[1]!="right": print("DIFF",k,a[:2],b[:2])
    if k[1]=="wrong" and b[0]!="None" : print("WRONG TAKEN",k,b[:2])
    if "OTHER" in b[0]+b[1] and k[2]!="figures change places": print("OTHER",k,b[:2])
print("still asked, only figure:",[ (k[0],b[2][:260]) for k,b in B.items() if k[2]=="only the figure" and b[0]=="None"])
print("order false, right edits taken per page:",{s:(sum(A[k][0]!="None" for k in A if k[0]==s and k[1]=="right"),sum(B[k][0]!="None" for k in B if k[0]==s and k[1]=="right"),sum(k[0]==s and k[1]=="right" for k in B)) for s in sorted({k[0] for k in B})})
