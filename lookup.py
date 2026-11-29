"""Player lookup data: every player's journey through the league -> data/lookup.json"""
import json,glob,collections
exec(open("trades.py").read().split("trades=[]")[0])   # apps, idx, mem, sp, pos_of, tenure, start_idx, nm, ps, CFG
TR=json.load(open("data/trades_raw.json"));tn={t["id"]:t["n"] for t in TR}
last=len(idx)-1
# weekly roster membership per player -> stints
own_by_week=collections.defaultdict(dict)   # pid -> {i: owner}
for (y,w,o),pl in mem.items():
    i=pos_of.get((y,w))
    if i is None:continue
    for p in pl:own_by_week[p][i]=o
# acquisition events
ev=collections.defaultdict(list)   # pid -> [(pos, owner, label, kind, extra)]
def ownmap(y):return {r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
for y in YRS:
    om=ownmap(y)
    for f in glob.glob(f"raw/{y}/tx*.json"):
        for t in json.load(open(f)):
            if t["status"]!="complete" or not t.get("adds"):continue
            p0=start_idx(y,t["leg"])
            for pid,rid in t["adds"].items():
                o=om.get(rid)
                if t["type"]=="trade":
                    frm=om.get((t.get("drops") or {}).get(pid))
                    ev[pid].append((p0,o,"trade",f"#{tn.get(t['transaction_id'],'?')}",frm))
                elif t["type"]=="waiver":ev[pid].append((p0,o,"waiver",f"${(t.get('settings') or {}).get('waiver_bid',0)}",None))
                elif t["type"]=="free_agent":ev[pid].append((p0,o,"free agent","",None))
                elif t["type"]=="commissioner":ev[pid].append((p0,o,"commissioner","",None))
    for f in glob.glob(f"raw/{y}/draft_*.json"):
        d=json.load(open(f))
        for pk in json.load(open(f.replace("draft_","picks_"))):
            if d["type"]=="snake":lab,ex=("startup draft",f"pick {pk['pick_no']}")
            else:lab,ex=("rookie draft",f"{d['season']} {pk['round']}.{str(pk['draft_slot']).zfill(2)}")
            ev[pk["player_id"]].append((pos_of.get((d["season"],1),0),pk["picked_by"],lab,ex,None))
lab_of=lambda i:f"{idx[i][0]} Wk {idx[i][1]}"
out={}
for pid,wk in own_by_week.items():
    if ps(pid) not in("QB","RB","WR","TE"):continue
    ii=sorted(wk);stints=[];cur=None
    for i in ii:
        o=wk[i]
        if cur and cur["o"]==o and i==cur["e"]+1:cur["e"]=i
        else:
            if cur:stints.append(cur)
            cur=dict(o=o,s=i,e=i)
    stints.append(cur)
    rows=[];prev_end=-1
    for k,s in enumerate(stints):
        c=[e for e in ev.get(pid,[]) if e[1]==s["o"] and prev_end<e[0]<=s["s"]+1]
        a=max(c,key=lambda e:e[0]) if c else None
        pts=0;st=0
        for i in range(s["s"],s["e"]+1):
            y,w=idx[i];x=sp.get((y,w,s["o"]),{}).get(pid)
            if x is not None:pts+=x;st+=1
        rows.append([s["o"],s["s"],s["e"],a[2] if a else "",a[3] if a else "",a[4] if a else None,st,round(pts,1),s["e"]-s["s"]+1])
        prev_end=s["e"]
    # how each stint ended
    for k,r in enumerate(rows):
        if r[2]==last:r.append("current")
        elif k+1<len(rows) and rows[k+1][3]=="trade" and rows[k+1][5]==r[0]:r.append("traded")
        else:r.append("released")
    best=sorted([(x,a["y"],a["w"],a["lab"] if a["po"] else "",a["own"],a["opp"]) for a in apps for p0,x,_ in a["st"] if p0==pid],key=lambda t:-t[0])[:4]
    tot=sum(r[7] for r in rows)
    if not rows:continue
    p=P.get(pid) or {}
    out[pid]=[nm(pid),ps(pid),p.get("team") or "FA",p.get("age"),rows,[[round(b[0],2),b[1],b[2],b[3],b[4],b[5]] for b in best],round(tot,1)]
trades_by=collections.defaultdict(list)
for t in TR:
    for s in t["sides"]:
        for pl in s["players"]:trades_by[pl["pid"]].append([t["n"],t["y"],pl["frm"],s["own"],pl["pts"]])
for pid,v in out.items():v.append(trades_by.get(pid,[]))
json.dump(dict(weeks=[f"{y} Wk {w}" for y,w in idx],last=last,players=out),open("data/lookup.json","w"),separators=(",",":"))
print(len(out),"players;",round(len(json.dumps(out,separators=(",",":")))/1024),"KB")
# sanity: a few
for q in ["Josh Allen","Alvin Kamara","Puka Nacua","Jahmyr Gibbs"]:
    pid=[k for k,v in out.items() if v[0]==q][0];v=out[pid]
    print(q,v[6],[(r[0][-4:],lab_of(r[1]),lab_of(r[2]),r[3],r[4],r[7],r[9]) for r in v[4]])
