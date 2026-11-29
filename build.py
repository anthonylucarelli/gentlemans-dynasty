t=open('template.html').read()
for k,f in [('__SNAPSHOT__','snapshot'),('__HISTORY__','history'),('__PLAYERS__','players_stats'),('__TRADES__','trades')]:t=t.replace(k,open(f'data/{f}.json').read())
open('index.html','w').write(t)
