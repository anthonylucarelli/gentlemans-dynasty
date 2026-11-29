import json,collections,glob,datetime
exec(open("pstats.py").read().split("print(len(apps)")[0])   # builds apps, helpers nm/ps
CFG=json.load(open("cfg.json"))
YRS=CFG["years"]
LAST={} if CFG["curComplete"] else {CFG["cur"]:CFG["done"]}
CY=int(CFG["cur"])
# chronological weeks, roster membership (all weeks), starter points in counted games
idx=[];mem={}
for y in YRS:
    own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    for w in range(1,LAST.get(y,17)+1):
        idx.append((y,w))
        for m in json.load(open(f"raw/{y}/m{w}.json")):
            mem[(y,w,own[m["roster_id"]])]=set(m["players"] or [])
pos_of={k:i for i,k in enumerate(idx)}
sp=collections.defaultdict(dict)
for a in apps:
    for pid,pts,_ in a["st"]:sp[(a["y"],a["w"],a["own"])][pid]=pts
def tenure(pid,owner,start):
    """starter points for owner from chronological index start, while player stays on the roster"""
    pts=0;st=0;wk=0;i=start;began=False
    while i<len(idx):
        y,w=idx[i];on=pid in mem.get((y,w,owner),set())
        if not on:
            if began or i>start+1:break
            i+=1;continue
        began=True;wk+=1
        x=sp.get((y,w,owner),{}).get(pid)
        if x is not None:pts+=x;st+=1
        i+=1
    return pts,st,wk
def start_idx(y,leg):
    leg=max(1,leg)
    for i,(yy,w) in enumerate(idx):
        if yy==y and w>=leg:return i
        if yy>y:return i
    return len(idx)
# drafts: (season, round, original_roster_owner) -> (player, picked_by, start idx)
draftmap={}
for y in YRS:
    own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    for f in glob.glob(f"raw/{y}/draft_*.json"):
        d=json.load(open(f))
        if d["type"]!="linear":continue
        s2r={int(k):v for k,v in (d.get("slot_to_roster_id") or {}).items()}
        for p in json.load(open(f.replace("draft_","picks_"))):
            orig=s2r.get(p["draft_slot"])
            draftmap[(d["season"],p["round"],orig)]=(p["player_id"],p["picked_by"],p["pick_no"])
def rnd(n):return {1:"1st",2:"2nd",3:"3rd"}.get(n,f"{n}th")
trades=[]
for y in YRS:
    own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    for r in range(19):
        for t in json.load(open(f"raw/{y}/tx{r}.json")):
            if t["type"]!="trade" or t["status"]!="complete":continue
            si=start_idx(y,t["leg"]);sides={}
            for rid in t["roster_ids"]:sides[own[rid]]=dict(own=own[rid],players=[],picks=[],faab=0,pts=0)
            for pid,rid in (t.get("adds") or {}).items():
                o=own[rid];pts,st,wk=tenure(pid,o,si)
                frm=own.get((t.get("drops") or {}).get(pid))
                sides[o]["players"].append(dict(pid=pid,p=nm(pid),pos=ps(pid),pts=round(pts,2),st=st,wk=wk,frm=frm));sides[o]["pts"]+=pts
            for dp in t.get("draft_picks") or []:
                o=own[dp["owner_id"]];orig=own.get(dp["roster_id"])
                # if the original roster's owner changed over time, roster->owner of draft season
                key=(dp["season"],dp["round"],dp["roster_id"])
                info=dict(season=dp["season"],round=dp["round"],orig=orig,label=f"{dp['season']} {rnd(dp['round'])}",frm=own.get(dp["previous_owner_id"]),pts=0,player=None)
                hit=draftmap.get(key)
                if hit:
                    pid,by,no=hit;info["player"]=nm(pid);info["ppos"]=ps(pid);info["pickno"]=no
                    if by==o:
                        ds=pos_of.get((dp["season"],1),len(idx));pts,st,wk=tenure(pid,o,ds);info["pts"]=round(pts,2);info["st"]=st
                    else:info["moved"]=True   # pick was traded on again before the draft
                elif int(dp["season"])>=CY and not hit:info["future"]=True
                sides[o]["picks"].append(info);sides[o]["pts"]+=info["pts"]
            for wb in t.get("waiver_budget") or []:
                sides[own[wb["receiver"]]]["faab"]+=wb["amount"]
            ss=list(sides.values())
            for s in ss:s["pts"]=round(s["pts"],2)
            dt=datetime.datetime.fromtimestamp(t["created"]/1000,datetime.UTC)
            trades.append(dict(id=t["transaction_id"],y=y,leg=t["leg"],date=dt.strftime("%b %-d, %Y"),ts=t["created"],sides=ss,
                               assets=sum(len(s["players"])+len(s["picks"]) for s in ss),
                               open=any(p.get("future") or int(p["season"])>=CY for s in ss for p in s["picks"]) or y==CFG["cur"]))
# trades the commissioner fully undid: every player sent back within a few weeks, and
# (when Sleeper still tracks the pick) every traded future pick back with its sender
comm=collections.defaultdict(list)
for y in YRS:
    om={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    for f in glob.glob(f"raw/{y}/tx*.json"):
        for x in json.load(open(f)):
            if x["type"]=="commissioner" and x["status"]=="complete":
                for pid,rid in (x.get("adds") or {}).items():comm[pid].append((start_idx(y,x["leg"]),om.get((x.get("drops") or {}).get(pid)),om.get(rid)))
tpo={}
try:
    cy=CFG["cur"];om=ownmap_cur={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{cy}/rosters.json"))}
    for x in json.load(open(f"raw/{cy}/traded_picks.json")):tpo[(str(x["season"]),x["round"],x["roster_id"])]=om.get(x["owner_id"])
except Exception:pass
for tr in trades:
    pos=start_idx(tr["y"],tr["leg"]);moved=[(s["own"],p) for s in tr["sides"] for p in s["players"]]
    if not moved:continue
    back=all(any(c[1]==own and c[2]==p["frm"] and pos<=c[0]<=pos+4 for c in comm.get(p["pid"],[])) for own,p in moved)
    if back:
        for s in tr["sides"]:
            for k in s["picks"]:
                cur=tpo.get((k["season"],k["round"],next((r for r,o in ownmap_cur.items() if o==k["orig"]),None))) if tpo else None
                if k.get("future") and tpo and (cur or k["orig"])!=k["frm"]:back=False
    tr["reversed"]=back
    if back:
        tr["open"]=False
        for s in tr["sides"]:s["pts"]=0
trades.sort(key=lambda t:t["ts"])
for i,t in enumerate(trades):t["n"]=i+1
print(len(trades),"trades;",sum(len(t["sides"])>2 for t in trades),"multi-team")
# sanity: show 3 biggest diffs
for t in sorted(trades,key=lambda t:-abs(t["sides"][0]["pts"]-t["sides"][-1]["pts"]))[:3]:
    print(t["y"],t["leg"],[(s["own"][-4:],s["pts"],[p["p"] for p in s["players"]],[p["label"]+"→"+str(p["player"]) for p in s["picks"]]) for s in t["sides"]])
json.dump(trades,open("data/trades_raw.json","w"))
