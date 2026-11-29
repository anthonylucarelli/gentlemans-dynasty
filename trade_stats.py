import json,collections,datetime
T=json.load(open("data/trades_raw.json"))
START=json.load(open("cfg.json"))["kickoff"]
for t in T:
    s=sorted(t["sides"],key=lambda s:-s["pts"]);t["win"]=s[0]["own"];t["diff"]=round(s[0]["pts"]-s[-1]["pts"],2)
    d=datetime.datetime.fromtimestamp(t["ts"]/1000,datetime.UTC).strftime("%Y-%m-%d")
    t["when"]="Offseason" if d<START[t["y"]] else f"Week {t['leg']}"
    t["phase"]="Offseason" if d<START[t["y"]] else ("Weeks 1–4" if t["leg"]<=4 else "Weeks 5–8" if t["leg"]<=8 else "Weeks 9–12" if t["leg"]<=12 else "Weeks 13+")
O={"trades":T}
T_ALL=T;T=[t for t in T if not t.get("reversed")]
O["reversed"]=[t["n"] for t in T_ALL if t.get("reversed")]
closed=[t for t in T if not t["open"]]
O["lopsided"]=[t["n"] for t in sorted(T,key=lambda t:-t["diff"])[:6]]
O["balanced"]=[t["n"] for t in sorted([t for t in closed if min(s["pts"] for s in t["sides"])>=150],key=lambda t:t["diff"])[:5]]
O["blockbusters"]=[t["n"] for t in sorted(T,key=lambda t:(-t["assets"],-sum(s["pts"] for s in t["sides"])))[:3]]
# players traded most
pc=collections.defaultdict(list)
for t in T:
    for s in t["sides"]:
        for p in s["players"]:pc[p["pid"]].append(dict(n=t["n"],y=t["y"],to=s["own"],frm=p["frm"],p=p["p"],pos=p["pos"]))
O["mostTraded"]=[dict(p=v[0]["p"],pos=v[0]["pos"],k=len(v),path=[dict(y=x["y"],frm=x["frm"],to=x["to"]) for x in v]) for k,v in sorted(pc.items(),key=lambda kv:-len(kv[1]))[:8]]
# boomerangs
boom=[]
for pid,v in pc.items():
    for i,a in enumerate(v):
        for b in v[i+1:]:
            if b["to"]==a["frm"]:boom.append(dict(p=a["p"],pos=a["pos"],own=a["frm"],out=a["y"],back=b["y"]));break
O["boomerangs"]=boom[:8]
# best single acquisitions
acq=[dict(n=t["n"],y=t["y"],own=s["own"],p=p["p"],pos=p["pos"],pts=p["pts"],st=p["st"]) for t in T for s in t["sides"] for p in s["players"]]
acq+= [dict(n=t["n"],y=t["y"],own=s["own"],p=f'{k["label"]} pick → {k["player"]}',pos=k.get("ppos",""),pts=k["pts"],st=k.get("st",0)) for t in T for s in t["sides"] for k in s["picks"] if k["player"]]
O["bestAcq"]=sorted(acq,key=lambda a:-a["pts"])[:8]
# managers
M=collections.defaultdict(lambda:dict(n=0,w=0,l=0,open=0,net=0,pin=0,pout=0,plin=0,plout=0,faab=0,partners=collections.Counter()))
for t in T:
    ss=t["sides"]
    for s in ss:
        m=M[s["own"]];m["n"]+=1
        others=[o for o in ss if o is not s]
        m["net"]+=s["pts"]-sum(o["pts"] for o in others)/len(others)
        if t["open"]:m["open"]+=1
        elif s["own"]==t["win"]:m["w"]+=1
        else:m["l"]+=1
        m["pin"]+=len(s["picks"]);m["plin"]+=len(s["players"])
        for o in others:m["partners"][o["own"]]+=1;m["pout"]+=0
        m["faab"]+=s["faab"]
    # picks/players sent: count what others received from this side
for t in T:
    for s in t["sides"]:
        for p in s["players"]:
            if p["frm"]:M[p["frm"]]["plout"]+=1
        for k in s["picks"]:
            if k["frm"]:M[k["frm"]]["pout"]+=1
O["managers"]={k:dict(n=v["n"],w=v["w"],l=v["l"],open=v["open"],net=round(v["net"],1),pin=v["pin"],pout=v["pout"],plin=v["plin"],plout=v["plout"],partner=v["partners"].most_common(1)[0] if v["partners"] else None) for k,v in M.items()}
pairs=collections.Counter()
for t in T:
    o=sorted(s["own"] for s in t["sides"])
    for i in range(len(o)):
        for j in range(i+1,len(o)):pairs[(o[i],o[j])]+=1
O["pairs"]=[[a,b,c] for (a,b),c in pairs.most_common(5)]
O["bySeason"]=collections.Counter(t["y"] for t in T)
O["byPhase"]=collections.Counter(t["phase"] for t in T)
O["picksMoved"]=sum(len(s["picks"]) for t in T for s in t["sides"])
O["playersMoved"]=sum(len(s["players"]) for t in T for s in t["sides"])
json.dump(O,open("data/trades.json","w"),separators=(",",":"))
print(len(json.dumps(O,separators=(",",":"))),dict(O["bySeason"]),dict(O["byPhase"]),O["picksMoved"],O["playersMoved"])
for n in O["lopsided"][:3]+O["balanced"][:2]:
    t=T[n-1];print(n,t["y"],t["when"],t["diff"],[(s["own"][-4:],s["pts"]) for s in t["sides"]])
print(O["mostTraded"][:3]);print(O["bestAcq"][:3]);print(sorted(O["managers"].items(),key=lambda kv:-kv[1]["net"])[:2])
# title-winning trade acquisitions
H=json.load(open("data/history.json"))
champ={s["y"]:[p for p in s["po"] if p[5]==1][0][1] for s in H["seasons"]}
P=json.load(open("raw/players.json"))
def nm(pid):p=P.get(pid) or {};return (p.get("first_name","")+" "+p.get("last_name","")).strip()
tw=[]
for y,c in champ.items():
    own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    m=[x for x in json.load(open(f"raw/{y}/m17.json")) if own[x["roster_id"]]==c][0]
    for pid,pts in zip(m["starters"],m["starters_points"]):
        hist=[x for x in pc.get(pid,[]) if x["y"]<=y]
        if hist and hist[-1]["to"]==c:
            tw.append(dict(y=y,own=c,p=nm(pid),pts=pts,via=hist[-1]["n"],frm=hist[-1]["frm"],ty=hist[-1]["y"]))
    # draft picks acquired by trade that became starters in the final
    for t in T:
        if t["y"]>y:continue
        for s in t["sides"]:
            if s["own"]!=c:continue
            for k in s["picks"]:
                if k["player"] and not k.get("moved"):
                    for pid,pts in zip(m["starters"],m["starters_points"]):
                        if nm(pid)==k["player"] and int(k["season"])<=int(y):
                            tw.append(dict(y=y,own=c,p=nm(pid)+f" (via {k['label']} pick)",pts=pts,via=t["n"],frm=k["frm"],ty=t["y"]))
O["titleTrades"]=tw
json.dump(O,open("data/trades.json","w"),separators=(",",":"))
print(tw)
