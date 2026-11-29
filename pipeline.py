"""Rebuild the Gentleman's Dynasty League site from fresh Sleeper data.
Usage: python3 pipeline.py   (needs api.sleeper.app reachable; writes index.html)"""
import json,os,urllib.request,datetime,subprocess,sys,shutil,concurrent.futures as cf
CURRENT="1326985781285257216"
API="https://api.sleeper.app/v1"
def j(u):return json.load(urllib.request.urlopen(API+u,timeout=60))
# 1. discover the season chain
leagues={};lid=CURRENT
while lid and lid!="0":
    lg=j(f"/league/{lid}");leagues[lg["season"]]=dict(id=lid,status=lg["status"]);lid=lg.get("previous_league_id")
YRS=sorted(leagues);cur=YRS[-1];state=j("/state/nfl")
def now_ct():
    try:
        from zoneinfo import ZoneInfo;return datetime.datetime.now(ZoneInfo("America/Chicago"))
    except Exception:return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-6),"CT"))
def kickoff(y):
    d=datetime.date(int(y),9,1)
    while d.weekday()!=0:d+=datetime.timedelta(1)
    return (d+datetime.timedelta(3)).isoformat()
os.makedirs("data",exist_ok=True)
# 2. fetch (past complete seasons are cached; the current season is always re-fetched)
def get(url,path,force):
    if os.path.exists(path) and not force:return
    open(path,"wb").write(urllib.request.urlopen(url,timeout=90).read())
jobs=[]
for y in YRS:
    os.makedirs(f"raw/{y}",exist_ok=True);B=f"{API}/league/{leagues[y]['id']}";force=leagues[y]["status"]!="complete"
    for n,u in [("league",""),("users","/users"),("rosters","/rosters"),("winners","/winners_bracket"),("losers","/losers_bracket"),("drafts","/drafts")]:jobs.append((B+u,f"raw/{y}/{n}.json",force))
    last=17 if not force else max(1,min(int(state["week"]),17))
    for w in range(1,last+1):jobs.append((f"{B}/matchups/{w}",f"raw/{y}/m{w}.json",force))
    for r in range(0,19):jobs.append((f"{B}/transactions/{r}",f"raw/{y}/tx{r}.json",force))
    if force:jobs.append((f"{B}/traded_picks",f"raw/{y}/traded_picks.json",True))
pl="raw/players.json"
jobs.append((f"{API}/players/nfl",pl,not os.path.exists(pl) or (datetime.datetime.now().timestamp()-os.path.getmtime(pl))>6*86400))
with cf.ThreadPoolExecutor(6) as ex:list(ex.map(lambda a:get(*a),jobs))
jobs=[]
for y in YRS:
    for d in json.load(open(f"raw/{y}/drafts.json")):
        f=d["status"]!="complete"
        jobs+=[(f"{API}/draft/{d['draft_id']}",f"raw/{y}/draft_{d['draft_id']}.json",f),(f"{API}/draft/{d['draft_id']}/picks",f"raw/{y}/picks_{d['draft_id']}.json",f)]
with cf.ThreadPoolExecutor(6) as ex:list(ex.map(lambda a:get(*a),jobs))
# 3. config shared by the stat scripts
ros=json.load(open(f"raw/{cur}/rosters.json"));done=max(r["settings"]["wins"]+r["settings"]["losses"]+r["settings"].get("ties",0) for r in ros)
curdone=leagues[cur]["status"]=="complete"
past=[y for y in YRS if leagues[y]["status"]=="complete"]
cfg=dict(years=YRS,cur=cur,curComplete=curdone,done=done,past=past,kickoff={y:kickoff(y) for y in YRS},stateWeek=int(state["week"]),
         asOf=now_ct().strftime("%a %b %-d, %Y, %-I:%M %p ")+now_ct().strftime("%Z").replace("CST","CT").replace("CDT","CT"))
json.dump(cfg,open("cfg.json","w"))
# 4. current-season snapshot (team section) and team history
lg=json.load(open(f"raw/{cur}/league.json"));us=json.load(open(f"raw/{cur}/users.json"))
n=lambda a,b:(a or 0)+(b or 0)/100
weeks={}
for w in range(1,min(cfg["stateWeek"],lg["settings"]["playoff_week_start"]-1)+1):
    if os.path.exists(f"raw/{cur}/m{w}.json"):weeks[str(w)]=[[m["roster_id"],m["matchup_id"],m["points"] or 0] for m in json.load(open(f"raw/{cur}/m{w}.json")) if m["matchup_id"] is not None]
snap=dict(league=dict(id=CURRENT,name=lg["name"],season=lg["season"],avatar=lg.get("avatar") or "",teams=lg["total_rosters"],playoffStart=lg["settings"]["playoff_week_start"],playoffTeams=lg["settings"]["playoff_teams"]),
  users=[dict(id=u["user_id"],name=u["display_name"],team=(u.get("metadata") or {}).get("team_name") or "") for u in us],
  rosters=[dict(r=r["roster_id"],owner=r["owner_id"],w=r["settings"]["wins"],l=r["settings"]["losses"],t=r["settings"].get("ties",0),pf=n(r["settings"].get("fpts"),r["settings"].get("fpts_decimal")),pa=n(r["settings"].get("fpts_against"),r["settings"].get("fpts_against_decimal")),pp=n(r["settings"].get("ppts"),r["settings"].get("ppts_decimal"))) for r in ros],
  weeks=weeks,stateWeek=cfg["stateWeek"],asOf=cfg["asOf"])
json.dump(snap,open("data/snapshot.json","w"),separators=(",",":"))
H={"former":{},"titles":{},"seasons":[]}
curids={u["user_id"] for u in us}
for y in past:
    L=json.load(open(f"raw/{y}/league.json"));own={r["roster_id"]:r["owner_id"] for r in json.load(open(f"raw/{y}/rosters.json"))}
    tt=(L.get("metadata") or {}).get("trophy_winner_banner_text") or "Champion";H["titles"][y]=tt.title() if tt.isupper() else tt
    for u in json.load(open(f"raw/{y}/users.json")):
        if u["user_id"] not in curids:H["former"][u["user_id"]]=u["display_name"]
    st=[[r["owner_id"],r["settings"]["wins"],r["settings"]["losses"],n(r["settings"].get("fpts"),r["settings"].get("fpts_decimal")),n(r["settings"].get("fpts_against"),r["settings"].get("fpts_against_decimal")),n(r["settings"].get("ppts"),r["settings"].get("ppts_decimal"))] for r in json.load(open(f"raw/{y}/rosters.json"))]
    reg=L["settings"]["playoff_week_start"]-1;wk={}
    for w in range(1,reg+1):wk[str(w)]=[[own[m["roster_id"]],m["matchup_id"],m["points"]] for m in json.load(open(f"raw/{y}/m{w}.json"))]
    po=[]
    for b in json.load(open(f"raw/{y}/winners.json")):
        s={m["roster_id"]:m["points"] for m in json.load(open(f"raw/{y}/m{reg+b['r']}.json"))}
        po.append([b["r"],own[b["w"]],own[b["l"]],s[b["w"]],s[b["l"]],b.get("p") or 0])
    H["seasons"].append(dict(y=y,st=st,weeks=wk,po=po))
json.dump(H,open("data/history.json","w"),separators=(",",":"))
# 5. player and trade stats, then the page
for s in ["pstats.py","trades.py","trade_stats.py","extras.py","lookup.py","picks.py","build.py"]:subprocess.run([sys.executable,s],check=True,stdout=subprocess.DEVNULL)
open("build_summary.txt","w").write(f"{cur} through Week {done}" if not curdone else f"{cur} season complete")
print(f"Built index.html · seasons {YRS[0]}–{cur} · current season through Week {done} · as of {cfg['asOf']}")
