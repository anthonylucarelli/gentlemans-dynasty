import json,collections
CFG=json.load(open("cfg.json"))
P=json.load(open("raw/players.json"))
def fp(pid):
    p=P.get(pid) or {};return set(p.get("fantasy_positions") or [p.get("position")])
def ps(pid):
    p=P.get(pid) or {};return p.get("position") or "?"
def nm(pid):
    p=P.get(pid) or {};n=(p.get("first_name","")+" "+p.get("last_name","")).strip();return n or ("Player "+pid)
SL={"QB":{"QB"},"RB":{"RB"},"WR":{"WR"},"TE":{"TE"},"FLEX":{"RB","WR","TE"}}
def optimal(pp,slots):
    used=set();tot=0
    for s in sorted(slots,key=lambda s:s=="FLEX"):
        c=[(v,k) for k,v in pp.items() if k not in used and fp(k)&SL[s]]
        if c:v,k=max(c);used.add(k);tot+=v
    return tot
apps=[]  # one per team per counted game
for y in CFG["years"]:
    lg=json.load(open(f"raw/{y}/league.json"));rp=lg["roster_positions"];slots=[s for s in rp if s in SL]
    own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    reg=lg["settings"]["playoff_week_start"]-1;last=CFG["done"] if (y==CFG["cur"] and not CFG["curComplete"]) else 17
    br=json.load(open(f"raw/{y}/winners.json")) if y in CFG["past"] else []
    for w in range(1,last+1):
        ms=json.load(open(f"raw/{y}/m{w}.json"));by={m["roster_id"]:m for m in ms}
        pairs=[]
        if w<=reg:
            g=collections.defaultdict(list)
            for m in ms:g[m["matchup_id"]].append(m["roster_id"])
            pairs=[(a,b,0,"") for a,b in g.values()]
        else:
            pairs=[(b["t1"],b["t2"],1,{1:"Final",3:"3rd-place game",5:"5th-place game"}.get(b.get("p")) or ("Quarterfinal" if b["r"]==1 else "Semifinal")) for b in br if b["r"]==w-reg and isinstance(b.get("t1"),int) and isinstance(b.get("t2"),int)]
        for a,b,po,lab in pairs:
            for me,op in [(a,b),(b,a)]:
                m=by[me];o=by[op]
                st=[(pid,pts,rp[i]) for i,(pid,pts) in enumerate(zip(m["starters"],m["starters_points"])) if pid!="0"]
                bench=[(pid,m["players_points"].get(pid,0)) for pid in m["players"] if pid not in m["starters"]]
                apps.append(dict(y=y,w=w,po=po,lab=lab,own=own[me],opp=own[op],pts=m["points"],opts=o["points"],st=st,bench=bench,opt=optimal(m["players_points"],slots)))
print(len(apps),"team-games")
O={}
def rec(a,pid,pts,extra={}):
    d=dict(p=nm(pid),pos=ps(pid),pts=round(pts,2),y=a["y"],w=a["w"],po=a["po"],lab=a["lab"],own=a["own"],opp=a["opp"]);d.update(extra);return d
starts=[(a,pid,pts,slot) for a in apps for pid,pts,slot in a["st"]]
benches=[(a,pid,pts) for a in apps for pid,pts in a["bench"]]
O["topStarts"]=[rec(a,p,x) for a,p,x,_ in sorted(starts,key=lambda t:-t[2])[:10]]
O["topBench"]=[rec(a,p,x) for a,p,x in sorted(benches,key=lambda t:-t[2])[:8]]
O["worstStarts"]=[rec(a,p,x) for a,p,x,_ in sorted(starts,key=lambda t:t[2])[:8]]
O["posBest"]={q:rec(*max(((a,p,x) for a,p,x,_ in starts if ps(p)==q),key=lambda t:t[2])) for q in ["QB","RB","WR","TE"]}
# season average as starter (league-wide), for letdowns
sav=collections.defaultdict(list)
for a,p,x,_ in starts:sav[(a["y"],p)].append(x)
let=[]
for a,p,x,_ in starts:
    L=sav[(a["y"],p)]
    if len(L)>=6:
        avg=sum(L)/len(L);let.append((avg-x,a,p,x,avg))
let.sort(key=lambda t:-t[0])
O["letdowns"]=[rec(a,p,x,{"avg":round(avg,2),"gap":round(g,2)}) for g,a,p,x,avg in let[:8]]
# bench mistakes: bench player vs lowest eligible starter he could have replaced
mis=[]
for a in apps:
    for bp,bx in a["bench"]:
        el=[(sx,sp,slot) for sp,sx,slot in a["st"] if fp(bp)&SL.get(slot,set())]
        if el:
            sx,sp,slot=min(el)
            if bx>sx:mis.append((bx-sx,a,bp,bx,sp,sx))
mis.sort(key=lambda t:-t[0])
O["benchMistakes"]=[rec(a,bp,bx,{"inst":nm(sp),"ipos":ps(sp),"ipts":round(sx,2),"gap":round(g,2),"won":a["pts"]>a["opts"]}) for g,a,bp,bx,sp,sx in mis[:8]]
# lineup cost games
lost=[a for a in apps if a["pts"]<a["opts"] and a["opt"]>a["opts"]]
O["lineupLosses"]=[dict(y=a["y"],w=a["w"],po=a["po"],lab=a["lab"],own=a["own"],opp=a["opp"],pts=a["pts"],opts=a["opts"],opt=round(a["opt"],2)) for a in sorted(lost,key=lambda a:-(a["opt"]-a["opts"]))[:8]]
O["leftMost"]=[dict(y=a["y"],w=a["w"],po=a["po"],lab=a["lab"],own=a["own"],opp=a["opp"],pts=a["pts"],opt=round(a["opt"],2),left=round(a["opt"]-a["pts"],2),won=a["pts"]>a["opts"]) for a in sorted(apps,key=lambda a:-(a["opt"]-a["pts"]))[:6]]
# per-manager coaching
M=collections.defaultdict(lambda:dict(g=0,pts=0,opt=0,lost=0,polost=0,zeros=0,perfect=0))
for a in apps:
    d=M[a["own"]];d["g"]+=1;d["pts"]+=a["pts"];d["opt"]+=a["opt"];d["perfect"]+=abs(a["opt"]-a["pts"])<0.01
    if a in lost:d["lost"]+=1;d["polost"]+=a["po"]
    d["zeros"]+=sum(1 for _,x,_ in a["st"] if x==0)
O["coach"]={k:dict(g=v["g"],eff=round(v["pts"]/v["opt"],4),left=round((v["opt"]-v["pts"])/v["g"],2),lost=v["lost"],polost=v["polost"],zeros=v["zeros"],perfect=v["perfect"]) for k,v in M.items()}
# player careers
car=collections.defaultdict(lambda:dict(pts=0,n=0,own=collections.Counter(),po=0,best=0))
for a,p,x,_ in starts:
    c=car[p];c["pts"]+=x;c["n"]+=1;c["own"][a["own"]]+=x;c["po"]+=x if a["po"] else 0;c["best"]=max(c["best"],x)
lead=sorted(car.items(),key=lambda t:-t[1]["pts"])[:15]
O["leaders"]=[dict(p=nm(p),pos=ps(p),pts=round(c["pts"],2),n=c["n"],avg=round(c["pts"]/c["n"],2),best=round(c["best"],2),mgrs=len(c["own"]),top=c["own"].most_common(1)[0][0]) for p,c in lead]
O["journeymen"]=[dict(p=nm(p),pos=ps(p),mgrs=len(c["own"]),n=c["n"],pts=round(c["pts"],2)) for p,c in sorted(car.items(),key=lambda t:(-len(t[1]["own"]),-t[1]["n"]))[:6]]
O["playoffHeroes"]=[dict(p=nm(p),pos=ps(p),pts=round(c["po"],2),own=c["own"].most_common(1)[0][0]) for p,c in sorted(car.items(),key=lambda t:-t[1]["po"])[:6]]
# franchise player per manager
fr=collections.defaultdict(collections.Counter);frn=collections.defaultdict(collections.Counter)
for a,p,x,_ in starts:fr[a["own"]][p]+=x;frn[a["own"]][p]+=1
O["franchise"]={o:[dict(p=nm(p),pos=ps(p),pts=round(x,2),n=frn[o][p]) for p,x in c.most_common(3)] for o,c in fr.items()}
# best player-season for one team
sea=collections.defaultdict(float);sean=collections.Counter()
for a,p,x,_ in starts:
    if not a["po"]:sea[(a["y"],a["own"],p)]+=x;sean[(a["y"],a["own"],p)]+=1
O["bestSeasons"]=[dict(y=y,own=o,p=nm(p),pos=ps(p),pts=round(x,2),n=sean[(y,o,p)]) for (y,o,p),x in sorted(sea.items(),key=lambda t:-t[1])[:8]]
O["meta"]=dict(games=len(apps)//2,starts=len(starts),players=len(car),through=(f"{CFG['cur']} Week {CFG['done']}" if not CFG["curComplete"] else CFG["cur"]))
json.dump(O,open("data/players_stats.json","w"),separators=(",",":"))
print(len(json.dumps(O,separators=(",",":"))))
for k in ["topStarts","topBench","worstStarts","letdowns","benchMistakes","lineupLosses"]:
    print("\n",k);[print(" ",x) for x in O[k][:4]]
print("\nleaders");[print(" ",x) for x in O["leaders"][:6]]
print("\ncoach",sorted(O["coach"].items(),key=lambda t:-t[1]["eff"])[:3])
