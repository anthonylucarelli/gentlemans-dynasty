"""Check every player journey in data/lookup.json against Sleeper's transaction log.
Run after pipeline.py:  python3 tools/audit_lookup.py   (prints 'no problems' when everything matches)"""
import os,sys
os.chdir(os.path.join(os.path.dirname(__file__),".."))
import json,glob,collections
exec(open("lookup.py").read().split("out={}")[0])
REVERSED={t["n"] for t in TR if t.get("reversed")}
L=json.load(open("data/lookup.json"));W=L["weeks"];PL=L["players"]
probs=collections.Counter();ex=collections.defaultdict(list)
for pid,v in PL.items():
    rows=v[4]
    for k,r in enumerate(rows):
        o,s_,e,acq,_,frm,_,_,_,end,to=r[:11]
        if k>0 and not acq:probs["no arrival"]+=1;ex["no arrival"].append((v[0],W[s_]))
        if end=="released":
            tr=[m for m in moves[pid] if m[1]=="trade" and m[2]==o and e<=m[0]<=e+2]
            dr=[m for m in moves[pid] if m[2]==o and m[1]!="trade" and e-1<=m[0]<=e+2]
            if tr:probs["released but traded"]+=1;ex["released but traded"].append((v[0],W[e]))
            elif not dr:probs["released, no drop in log"]+=1;ex["released, no drop in log"].append((v[0],W[e],e==len(W)-1))
    for m in moves[pid]:
        if m[1]=="trade" and m[2] and m[3]:
            fromrow=any(r[0]==m[2] and r[9]=="traded" for r in rows); torow=any(r[0]==m[3] and r[3]=="trade" for r in rows)
            if m[4] in REVERSED:continue
            if not (fromrow or torow):probs["trade missing entirely"]+=1;ex["trade missing entirely"].append((v[0],m[4]))
print(dict(probs) or "no problems")
for k,v in ex.items():print(k,len(v),v[:10])
