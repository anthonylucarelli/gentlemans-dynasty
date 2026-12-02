"""Draft recaps, waiver hall of fame, dynasty window and toilet bowl data -> data/extras.json"""
import json,glob,collections,datetime
exec(open("trades.py").read().split("trades=[]")[0])   # apps, idx, mem, sp, tenure(), start_idx(), nm(), ps(), CFG
O={}
cy=CFG["cur"]
# league-wide starter points per player (any team, counted games), and by season
lgpts=collections.Counter();lgst=collections.Counter()
for a in apps:
    for pid,pts,_ in a["st"]:lgpts[pid]+=pts;lgst[pid]+=1
def ownmap(y):return {r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
# ---------------- drafts ----------------
rookie=[];startup=None
for y in YRS:
    for f in glob.glob(f"raw/{y}/draft_*.json"):
        d=json.load(open(f));picks=json.load(open(f.replace("draft_","picks_")))
        if not picks:continue
        if d["type"]=="snake":startup=(y,d,picks);continue
        rows=[]
        for p in picks:
            pid=p["player_id"];by=p["picked_by"];di=pos_of.get((d["season"],1),len(idx))
            team_pts,team_st,_=tenure(pid,by,di)
            s2r={int(k):v for k,v in (d.get("slot_to_roster_id") or {}).items()};orid=s2r.get(p["draft_slot"]);oo=ownmap(d["season"]).get(orid)
            rows.append(dict(no=p["pick_no"],rd=p["round"],slot=p["draft_slot"],by=by,p=nm(pid),pos=ps(pid),lg=round(lgpts[pid],1),st=lgst[pid],team=round(team_pts,1),
                             via=oo if oo and oo!=by else None,pk=f"pick-{d['season']}-{p['round']}-{orid}"))
        avg=sum(r["lg"] for r in rows)/len(rows)
        rd_avg={rd:sum(r["lg"] for r in rows if r["rd"]==rd)/max(1,sum(1 for r in rows if r["rd"]==rd)) for rd in set(r["rd"] for r in rows)}
        for r in rows:r["vor"]=round(r["lg"]-rd_avg[r["rd"]],1)
        rookie.append(dict(y=d["season"],rounds=d["settings"]["rounds"],avg=round(avg,1),picks=sorted(rows,key=lambda r:r["no"]),fresh=d["season"]==cy))
rookie.sort(key=lambda c:c["y"])
O["drafts"]=rookie
done=[c for c in rookie if not c["fresh"]]
allp=[dict(r,y=c["y"]) for c in done for r in c["picks"]]
O["steals"]=sorted([r for r in allp if r["rd"]>=2],key=lambda r:-r["vor"])[:8]
O["busts"]=sorted([r for r in allp if r["no"]<=5 and int(r["y"])<=int(cy)-2],key=lambda r:r["lg"])[:6]
O["bestPicks"]=sorted(allp,key=lambda r:-r["lg"])[:8]
D=collections.defaultdict(lambda:dict(n=0,lg=0,team=0,exp=0,best=None))
for c in done:
    for r in c["picks"]:
        m=D[r["by"]];m["n"]+=1;m["lg"]+=r["lg"];m["team"]+=r["team"];m["exp"]+=c["avg"]
        if not m["best"] or r["lg"]>m["best"]["lg"]:m["best"]=dict(p=r["p"],pos=r["pos"],y=c["y"],no=r["no"],lg=r["lg"])
O["drafters"]={k:dict(n=v["n"],lg=round(v["lg"],1),team=round(v["team"],1),idx=round(v["lg"]/v["exp"],2) if v["exp"] else 0,best=v["best"]) for k,v in D.items()}
cls=collections.defaultdict(float);cn=collections.Counter()
for c in done:
    for r in c["picks"]:cls[(c["y"],r["by"])]+=r["lg"];cn[(c["y"],r["by"])]+=1
O["bestClasses"]=[dict(y=y,by=b,lg=round(v,1),n=cn[(y,b)]) for (y,b),v in sorted(cls.items(),key=lambda kv:-kv[1])[:5]]
if startup:
    y,d,picks=startup;rows=[dict(no=p["pick_no"],rd=p["round"],by=p["picked_by"],p=nm(p["player_id"]),pos=ps(p["player_id"]),lg=round(lgpts[p["player_id"]],1)) for p in picks]
    ranked=sorted(rows,key=lambda r:-r["lg"])
    for i,r in enumerate(ranked):r["re"]=i+1
    O["startup"]=dict(y=y,n=len(rows),redraft=ranked[:20],
        risers=sorted([r for r in rows if r["re"]<=30],key=lambda r:r["re"]-r["no"])[:6],
        misses=sorted([r for r in rows if r["no"]<=20],key=lambda r:r["lg"])[:6])
# ---------------- waivers ----------------
adds=[];failed=[]
for y in YRS:
    own=ownmap(y)
    for f in glob.glob(f"raw/{y}/tx*.json"):
        for t in json.load(open(f)):
            if t["type"] not in("waiver","free_agent") or not t.get("adds"):continue
            bid=(t.get("settings") or {}).get("waiver_bid",0) if t["type"]=="waiver" else 0
            for pid,rid in t["adds"].items():
                rec=dict(y=y,leg=t["leg"],ts=t["created"],typ=t["type"],own=own[rid],pid=pid,p=nm(pid),pos=ps(pid),bid=bid)
                if t["status"]=="complete":adds.append(rec)
                elif "claimed by another" in ((t.get("metadata") or {}).get("notes") or ""):failed.append(rec)
for a in adds:
    pts,st,wk=tenure(a["pid"],a["own"],start_idx(a["y"],a["leg"]));a["pts"]=round(pts,1);a["st"]=st;a["wk"]=wk
adds.sort(key=lambda a:a["ts"])
strip=lambda a:{k:v for k,v in a.items() if k not in("pid","ts")}
O["pickups"]=[strip(a) for a in sorted(adds,key=lambda a:-a["pts"])[:10]]
O["freebies"]=[strip(a) for a in sorted([a for a in adds if a["bid"]==0],key=lambda a:-a["pts"])[:5]]
O["faabBusts"]=[strip(a) for a in sorted([a for a in adds if a["bid"]>=15],key=lambda a:(a["pts"],-a["bid"]))[:6]]
O["bigBids"]=[strip(a) for a in sorted([a for a in adds if a["bid"]>0],key=lambda a:-a["bid"])[:6]]
got=[]
for f in failed:
    win=[a for a in adds if a["pid"]==f["pid"] and a["y"]==f["y"] and a["leg"]==f["leg"] and a["typ"]=="waiver" and a["own"]!=f["own"]]
    if win:
        w=win[0];got.append(dict(y=f["y"],leg=f["leg"],p=f["p"],pos=f["pos"],loser=f["own"],lbid=f["bid"],winner=w["own"],wbid=w["bid"],pts=w["pts"]))
merged={}
for g in got:
    k=(g["y"],g["leg"],g["p"],g["winner"])
    if k not in merged:merged[k]=dict(g,losers=[])
    merged[k]["losers"].append(dict(own=g["loser"],bid=g["lbid"]))
for m in merged.values():m.pop("loser",None);m.pop("lbid",None)
O["gotAway"]=sorted(merged.values(),key=lambda g:-g["pts"])[:8]
W=collections.defaultdict(lambda:dict(n=0,faab=0,pts=0,paid=0,paidpts=0,lost=0))
for a in adds:
    m=W[a["own"]];m["n"]+=1;m["faab"]+=a["bid"];m["pts"]+=a["pts"]
    if a["bid"]>0:m["paid"]+=1;m["paidpts"]+=a["pts"]
for f in failed:W[f["own"]]["lost"]+=1
O["waiverMgrs"]={k:dict(n=v["n"],faab=v["faab"],pts=round(v["pts"],1),ppd=round(v["paidpts"]/v["faab"],1) if v["faab"] else None,lost=v["lost"]) for k,v in W.items()}
O["waiverMeta"]=dict(adds=len(adds),faab=sum(a["bid"] for a in adds),budget=json.load(open(f"raw/{cy}/league.json"))["settings"].get("waiver_budget"))
# ---------------- dynasty window (current rosters) ----------------
today=datetime.date.today()
def age(pid):
    b=(P.get(pid) or {}).get("birth_date")
    if not b:return (P.get(pid) or {}).get("age")
    y,m,d=map(int,b.split("-"));return (today-datetime.date(y,m,d)).days/365.25
cur_pts=collections.defaultdict(collections.Counter)
for a in apps:
    if a["y"]==cy:
        for pid,pts,_ in a["st"]:cur_pts[a["own"]][pid]+=pts
B=[("24 and under",0,25),("25–27",25,28),("28–30",28,31),("31+",31,99)]
dyn={}
for r in json.load(open(f"raw/{cy}/rosters.json")):
    o=r["owner_id"];pl=[p for p in (r.get("players") or []) if ps(p) in("QB","RB","WR","TE")]
    pts=cur_pts[o];tot=sum(pts.values()) or 1
    w=sum(age(p)*x for p,x in pts.items() if age(p) and x>0)/max(1e-9,sum(x for p,x in pts.items() if age(p) and x>0))
    share={lab:round(sum(x for p,x in pts.items() if age(p) and lo<=age(p)<hi and x>0)/tot*100,1) for lab,lo,hi in B}
    young=sorted([p for p in pl if age(p) and age(p)<25],key=lambda p:-lgpts[p])
    top=sorted(pts.items(),key=lambda kv:-kv[1])[:3]
    dyn[o]=dict(core=round(w,1),roster=round(sum(age(p) for p in pl if age(p))/max(1,sum(1 for p in pl if age(p))),1),share=share,
        young=len(young),youngTop=[nm(p) for p in young[:3]],top=[dict(p=nm(p),pos=ps(p),age=round(age(p) or 0,1),pts=round(x,1)) for p,x in top])
O["dynasty"]=dict(buckets=[b[0] for b in B],teams=dyn,asOf=today.isoformat())
# ---------------- toilet bowl ----------------
tb=[]
for y in CFG["past"]:
    own=ownmap(y);L=json.load(open(f"raw/{y}/league.json"));reg=L["settings"]["playoff_week_start"]-1
    games=[]
    for b in json.load(open(f"raw/{y}/losers.json")):
        sc={m["roster_id"]:m["points"] for m in json.load(open(f"raw/{y}/m{reg+b['r']}.json"))}
        # in a toilet bowl the team listed as "w" is the one that LOST the game and moves on
        games.append(dict(r=b["r"],p=b.get("p") or 0,adv=own[b["w"]],safe=own[b["l"]],ap=sc[b["w"]],sp=sc[b["l"]]))
    last=[g for g in games if g["p"]==1][0]
    tb.append(dict(y=y,banner=(L.get("metadata") or {}).get("trophy_loser_banner_text"),last=last["adv"],ninth=last["safe"],games=games,
                   place={**{g["adv"]:10 for g in games if g["p"]==1},**{g["safe"]:9 for g in games if g["p"]==1},**{g["adv"]:8 for g in games if g["p"]==3},**{g["safe"]:7 for g in games if g["p"]==3}}))
O["toilet"]=tb
# ---------------- championship rings ----------------
# every player on the 1st/2nd/3rd-place roster in the final week (starters, bench, IR and taxi) gets the finish
rings={};fmvp=[]
for y in CFG["past"]:
    own=ownmap(y);L=json.load(open(f"raw/{y}/league.json"));reg=L["settings"]["playoff_week_start"]-1
    W=json.load(open(f"raw/{y}/winners.json"));f=[b for b in W if b.get("p")==1][0];th=[b for b in W if b.get("p")==3]
    plc={f["w"]:1,f["l"]:2}
    if th:plc[th[0]["w"]]=3
    fm=json.load(open(f"raw/{y}/m{reg+f['r']}.json"));opts=next((t.get("points") or 0) for t in fm if t["roster_id"]==f["l"])
    for t in fm:
        k=plc.get(t["roster_id"])
        if not k:continue
        o=own[t["roster_id"]]
        for pid in t.get("players") or []:
            r=rings.setdefault(pid,dict(p=nm(pid),pos=ps(pid),r=[]));r["r"].append([y,k,o])
        if k==1:
            sp=t.get("starters_points") or [];best=max((x,pid) for x,pid in zip(sp,t.get("starters") or []) if pid and pid!="0")
            fmvp.append(dict(y=y,pid=best[1],p=nm(best[1]),pos=ps(best[1]),pts=round(best[0],2),o=o,tot=round(t.get("points") or 0,2),opp=own[f["l"]],oppts=round(opts,2)))
O["rings"]=dict(players=rings,mvp=fmvp)
json.dump(O,open("data/extras.json","w"),separators=(",",":"))
print(len(json.dumps(O,separators=(",",":"))))
