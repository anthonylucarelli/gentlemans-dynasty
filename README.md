# Gentleman's Dynasty League

League history site for our Sleeper dynasty league: this season (standings, power rankings, dynasty window), all-time records, toilet bowl history, player records, every trade, draft recaps and the waiver wire hall of fame since 2022.

**How it updates:** every Tuesday morning a GitHub Action runs `pipeline.py`, which pulls fresh data from the public Sleeper API, rebuilds the page and publishes it to GitHub Pages. To refresh right away, open **Actions → Update league site → Run workflow**.

**Files**
- `pipeline.py`: finds every season of the league, downloads data from Sleeper, and runs the steps below
- `pstats.py`: player records and lineup stats
- `trades.py`, `trade_stats.py`: trade scoring and trade leaderboards
- `extras.py`: draft recaps, waiver wire hall of fame, dynasty window and toilet bowl history
- `log_run.py`: adds a row to `logs/RUN_LOG.md` after every automated run
- `build.py`: fills `template.html` with the data to make `index.html`
- `template.html`: the page design

**New season:** change `CURRENT` at the top of `pipeline.py` to the new Sleeper league ID. Older seasons are found automatically.

Data comes from the Sleeper API (https://docs.sleeper.com). No API key is needed.
