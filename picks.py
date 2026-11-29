"""Draft pick tracker: every traded pick's journey, future pick ownership -> data/picks.json"""
import json,glob,collections,datetime
exec(open("trades.py").read().split("trades=[]")[0])   # apps, idx, pos_of, tenure, start_idx, nm, ps, CFG, YRS
TR=json.load(open("data/trades_raw.json"));tn={t["id"]:t["n"] for t in TR};REV={t["id"] for t in TR if t.get("reversed")}
cy=CFG["cur"]
def ownmap(y):return {r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
OM={y:ownmap(y) for y in YRS};CUR=OM[cy]
own_in=lambda y,rid:(OM.get(y) or CUR).get(rid)
lg=collections.Counter()
for a in apps:
    for pid,x,_ in a["st"]:lg[pid]+=x
rounds={y:json.load(open(f"raw/{y}/league.json"))["settings"].get("draft_rounds",4) for y in YRS}
# rookie draft results by (season, round, original roster)
used={}
for y in YRS:
    for f in glob.glob(f"raw/{y}/draft_*.json"):
        d=json.load(open(f))
        if d["type"]!="linear" or d["status"]!="complete":continue
        s2r={int(k):v for k,v in (d.get("slot_to_roster_id") or {}).items()}
        for p in json.load(open(f.replace("draft_","picks_"))):
            used[(d["season"],p["round"],s2r.get(p["draft_slot"]))]=p
# every pick move in a trade that stood (reversed trades are left out)
moves=collections.defaultdict(list)
for y in YRS:
    om=OM[y]
    for f in glob.glob(f"raw/{y}/tx*.json"):
        for t in json.load(open(f)):
            if t["type"]!="trade" or t["status"]!="complete" or t["transaction_id"] in REV:continue
            for dp in t.get("draft_picks") or []:
                moves[(str(dp["season"]),dp["round"],dp["roster_id"])].append(dict(ts=t["created"],n=tn.get(t["transaction_id"]),y=y,
                    date=datetime.datetime.fromtimestamp(t["created"]/1000,datetime.UTC).strftime("%b %-d, %Y"),frm=om.get(dp["previous_owner_id"]),to=om.get(dp["owner_id"])))
rd=lambda r:{1:"1st",2:"2nd",3:"3rd"}.get(r,f"{r}th")
chains=[]
for (s,r,rid),mv in moves.items():
    mv.sort(key=lambda m:m["ts"])
    c=dict(id=f"pick-{s}-{r}-{rid}",season=s,round=r,label=f"{s} {rd(r)}",orig=own_in(s,rid),moves=[{k:m[k] for k in("n","y","date","frm","to")} for m in mv],holder=mv[-1]["to"])
    p=used.get((s,r,rid))
    if p:
        pid=p["player_id"];by=p["picked_by"]
        pts,st,_=tenure(pid,by,pos_of.get((s,1),len(idx)))
        c.update(status="used",pickno=p["pick_no"],slot=f"{r}.{str(p['draft_slot']).zfill(2)}",player=nm(pid),pos=ps(pid),by=by,lg=round(lg[pid],1),team=round(pts,1),starts=st)
    elif int(s)<=int(cy) and (s in [str(x) for x in YRS]) and any(d["status"]=="complete" for d in json.load(open(f"raw/{s}/drafts.json"))):
        c.update(status="unused")
    else:
        c.update(status="future")
    chains.append(c)
chains.sort(key=lambda c:(c["season"],c["round"],c.get("pickno") or 99))
# current ownership of future picks, from Sleeper's traded_picks for the current league
tp=json.load(open(f"raw/{cy}/traded_picks.json"))
fut_seasons=sorted({str(x["season"]) for x in tp if int(x["season"])>int(cy)} | {str(int(cy)+1)})
cur_owner={(str(x["season"]),x["round"],x["roster_id"]):CUR.get(x["owner_id"]) for x in tp}
board={}
for s in fut_seasons:
    rows=[]
    for rid,o in sorted(CUR.items()):
        rows.append(dict(orig=o,rid=rid,picks=[cur_owner.get((s,r,rid),o) for r in range(1,rounds[cy]+1)]))
    board[s]=rows
cap=collections.defaultdict(lambda:collections.defaultdict(lambda:[0]*rounds[cy]))
for s,rows in board.items():
    for row in rows:
        for i,o in enumerate(row["picks"]):cap[o][s][i]+=1
# managers: acquired / sent, best pick acquired, best player sent away as a pick
M=collections.defaultdict(lambda:dict(inn=0,out=0,best=None,gone=None))
for c in chains:
    for m in c["moves"]:
        M[m["to"]]["inn"]+=1;M[m["frm"]]["out"]+=1
    if c["status"]=="used":
        if c["by"]==c["holder"]:
            b=M[c["by"]]["best"]
            if not b or c["team"]>b["team"]:M[c["by"]]["best"]=dict(id=c["id"],label=c["label"],player=c["player"],pos=c["pos"],team=c["team"])
        o=c["orig"]
        if o!=c["by"]:
            g=M[o]["gone"]
            if not g or c["lg"]>g["lg"]:M[o]["gone"]=dict(id=c["id"],label=c["label"],player=c["player"],pos=c["pos"],lg=c["lg"],to=c["by"])
O=dict(chains=chains,board=board,futSeasons=fut_seasons,rounds=rounds[cy],
       capital={o:{s:v for s,v in d.items()} for o,d in cap.items()},managers=M,
       meta=dict(picks=len(chains),moves=sum(len(c["moves"]) for c in chains),used=sum(c["status"]=="used" for c in chains)))
json.dump(O,open("data/picks.json","w"),separators=(",",":"))
print(O["meta"],"future seasons",fut_seasons)
mt=sorted(chains,key=lambda c:-len(c["moves"]))[:3]
U={u["id"]:(u["team"] or u["name"]) for u in json.load(open("data/snapshot.json"))["users"]};n=lambda i:U.get(i,"mvirts" if i else "-")
for c in mt:print(c["label"],"orig",n(c["orig"]),[f'#{m["n"]} {n(m["frm"])}->{n(m["to"])}' for m in c["moves"]],c.get("player"),c.get("lg"),"used by",n(c.get("by")))
bad=[c["id"] for c in chains if c["status"]=="used" and c["by"]!=c["holder"]]
print("used by someone other than last trade's receiver:",len(bad),bad[:5])
print("future board check: 2027 picks per owner",{n(o):sum(v.get("2027",[0])) if isinstance(v.get("2027"),list) else 0 for o,v in O["capital"].items()})
