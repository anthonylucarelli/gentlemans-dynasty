t=open('template.html').read()
for k,f in [('__SNAPSHOT__','snapshot'),('__HISTORY__','history'),('__PLAYERS__','players_stats'),('__TRADES__','trades'),('__EXTRAS__','extras'),('__LOOKUP__','lookup'),('__PICKS__','picks')]:t=t.replace(k,open(f'data/{f}.json').read())
import json
cfg=json.load(open('cfg.json'))
t=t.replace('__BUILT__',json.dumps(cfg['asOf']))
open('index.html','w').write(t)
