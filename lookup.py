"""Player lookup data: every player's journey through the league -> data/lookup.json"""
import json,glob,collections
exec(open("trades.py").read().split("trades=[]")[0])   # apps, idx, mem, sp, pos_of, tenure, start_idx, nm, ps, CFG
TR=json.load(open("data/trades_raw.json"));tn={t["id"]:t["n"] for t in TR};REV={t["n"] for t in TR if t.get("reversed")}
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
moves=collections.defaultdict(list)   # pid -> [(pos, type, from_owner, to_owner, trade_no)]
rid_of={}                              # (season, owner) -> roster_id
for y in YRS:
    om=ownmap(y)
    for rid,o in om.items():rid_of[(y,o)]=rid
    for f in glob.glob(f"raw/{y}/tx*.json"):
        for t in json.load(open(f)):
            if t["status"]!="complete":continue
            p0=start_idx(y,t["leg"]);ad=t.get("adds") or {};dr=t.get("drops") or {}
            for pid,rid in ad.items():moves[pid].append((p0,t["type"],om.get(dr.get(pid)),om.get(rid),tn.get(t["transaction_id"])))
            for pid,rid in dr.items():
                if pid not in ad:moves[pid].append((p0,t["type"]+"-drop",om.get(rid),None,None))
def handed_over(o_prev,e,o_next,s_next):
    """same roster, new manager at a season change (e.g. mvirts -> CLBriones)"""
    y1,y2=idx[e][0],idx[s_next][0]
    return y1!=y2 and s_next==e+1 and o_prev!=o_next and rid_of.get((y1,o_prev)) is not None and rid_of.get((y1,o_prev))==rid_of.get((y2,o_next))
RETIRED={k:v for k,v in json.load(open("retirements.json")).items() if not k.startswith("_")}
KICKOFF=CFG.get("kickoff",{})
def _kick(y):
    import datetime as _d
    d=_d.date(int(y),9,1)
    while d.weekday()!=0:d+=_d.timedelta(1)
    return (d+_d.timedelta(3)).isoformat()
for _y in range(2020,2040):KICKOFF.setdefault(str(_y),_kick(_y))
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
        # a move can happen during the last week of the previous stint (after lineups locked), so that week counts
        c=[e for e in ev.get(pid,[]) if e[1]==s["o"] and max(prev_end,0)<=e[0]<=s["s"]+1 and (prev_end<0 or e[0]>=prev_end)]
        a=max(c,key=lambda e:e[0]) if c else None
        pts=0;st=0
        for i in range(s["s"],s["e"]+1):
            y,w=idx[i];x=sp.get((y,w,s["o"]),{}).get(pid)
            if x is not None:pts+=x;st+=1
        acq,det,frm=(a[2],a[3],a[4]) if a else ("","",None)
        if k>0 and (not a) and handed_over(stints[k-1]["o"],stints[k-1]["e"],s["o"],s["s"]):acq,det,frm="handover","",stints[k-1]["o"]
        rows.append([s["o"],s["s"],s["e"],acq,det,frm,st,round(pts,1),s["e"]-s["s"]+1])
        prev_end=s["e"]
    # how each stint ended
    for k,r in enumerate(rows):
        o,e=r[0],r[2];nxt=rows[k+1] if k+1<len(rows) else None
        hi=(nxt[1] if nxt else e+2)+1
        tr=sorted([m for m in moves.get(pid,[]) if m[1]=="trade" and m[2]==o and e<=m[0]<=hi and m[4] not in REV],key=lambda m:m[0])
        if e==last:r+=["current",None]
        elif tr:r+=["traded",tr[0][3]]
        elif nxt and nxt[3]=="handover":r+=["handover",nxt[0]]
        elif [m for m in moves.get(pid,[]) if m[2]==o and m[1]!="trade" and e-1<=m[0]<=hi]:r+=["released",None]
        else:
            ret=RETIRED.get(nm(pid))
            if ret and ret["date"]<=KICKOFF.get(str(int(idx[e][0])+1),"9999"):r+=["retired",ret["label"]]
            else:r+=["left",("later retired, "+ret["label"]) if ret else None]   # no drop on record
    # the arrival after a trade comes from the trade that actually delivered him
    for k in range(1,len(rows)):
        r=rows[k]
        if r[3] in("","handover") or (r[3]=="trade"):
            tr=[m for m in moves.get(pid,[]) if m[1]=="trade" and m[3]==r[0] and rows[k-1][2]<=m[0]<=r[1]+1 and m[4] not in REV]
            if tr and r[3]!="handover":m=max(tr,key=lambda m:m[0]);r[3],r[4],r[5]="trade",f"#{m[4]}",m[2]
    # trades that happened mid-stint without him leaving (e.g. reversed by the commissioner)
    for r in rows:
        notes=[]
        for m in moves.get(pid,[]):
            if m[1]=="trade" and m[2]==r[0] and r[1]<=m[0]<r[2]:
                back=[c for c in moves.get(pid,[]) if c[1]=="commissioner" and c[2]==m[3] and c[3]==r[0] and m[0]<=c[0]<=m[0]+4]
                notes.append(["trade",m[4],m[3],bool(back)])
        r.append(notes)
    for m in sorted([m for m in moves.get(pid,[]) if m[0]>last],key=lambda m:m[0]):
        cur=rows[-1]
        if cur[9]=="current" and m[2]==cur[0]:
            cur[9],cur[10]=("traded",m[3]) if m[1]=="trade" else ("released",None)
        if m[3]:
            kind={"trade":"trade","waiver":"waiver","free_agent":"free agent"}.get(m[1],m[1])
            rows.append([m[3],last+1,last+1,kind,f"#{m[4]}" if m[1]=="trade" else "",m[2],0,0,0,"current",None,[]])
    best=sorted([(x,a["y"],a["w"],a["lab"] if a["po"] else "",a["own"],a["opp"]) for a in apps for p0,x,_ in a["st"] if p0==pid],key=lambda t:-t[0])[:4]
    tot=sum(r[7] for r in rows)
    if not rows:continue
    p=P.get(pid) or {}
    out[pid]=[nm(pid),ps(pid),p.get("team") or "FA",p.get("age"),rows,[[round(b[0],2),b[1],b[2],b[3],b[4],b[5]] for b in best],round(tot,1)]
trades_by=collections.defaultdict(list)
for t in TR:
    for s in t["sides"]:
        for pl in s["players"]:trades_by[pl["pid"]].append([t["n"],t["y"],pl["frm"],s["own"],pl["pts"],1 if t.get("reversed") else 0])
for pid,v in out.items():v.append(trades_by.get(pid,[]))
json.dump(dict(weeks=[f"{y} Wk {w}" for y,w in idx]+[f"{idx[-1][0]} Wk {idx[-1][1]+1}"],last=last,players=out),open("data/lookup.json","w"),separators=(",",":"))
print(len(out),"players;",round(len(json.dumps(out,separators=(",",":")))/1024),"KB")
# sanity: a few
for q in ["Josh Allen","Alvin Kamara","Puka Nacua","Jahmyr Gibbs"]:
    pid=[k for k,v in out.items() if v[0]==q][0];v=out[pid]
    print(q,v[6],[(r[0][-4:],lab_of(r[1]),lab_of(r[2]),r[3],r[4],r[7],r[9]) for r in v[4]])
