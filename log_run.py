"""Add one row to logs/RUN_LOG.md for a workflow run (called by the GitHub Action)."""
import os,datetime
try:
    from zoneinfo import ZoneInfo;now=datetime.datetime.now(ZoneInfo("America/Chicago"))
except Exception:now=datetime.datetime.utcnow()
e=os.environ.get
build,deploy=e("BUILD_RESULT","unknown"),e("DEPLOY_RESULT","unknown")
ok=build=="success" and deploy=="success"
status="✅ Success" if ok else ("⚠️ Cancelled" if "cancelled" in (build,deploy) else "❌ Failed")
trigger={"schedule":"Weekly schedule","workflow_dispatch":"Manual","push":"Code change"}.get(e("TRIGGER",""),e("TRIGGER",""))
data=e("SUMMARY","").strip() or "–"
url=f"{e('SERVER','https://github.com')}/{e('REPO','')}/actions/runs/{e('RUN_ID','')}"
row=f"| {now.strftime('%Y-%m-%d %-I:%M %p %Z')} | {status} | {trigger} | {data} | build: {build}, publish: {deploy} | [run #{e('RUN_NUMBER','')}]({url}) |"
path="logs/RUN_LOG.md";head=["# Update log","","Every automated rebuild of the site, newest first. Times are Central.","",
 "| When | Result | Trigger | Data | Steps | Details |","|---|---|---|---|---|---|"]
lines=open(path).read().splitlines() if os.path.exists(path) else head
i=lines.index("|---|---|---|---|---|---|")+1
lines.insert(i,row)
open(path,"w").write("\n".join(lines)+"\n")
print(row)
