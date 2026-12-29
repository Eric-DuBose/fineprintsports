import json,sys,gzip,glob
def cut(o,d=0,n=2):
    if isinstance(o,dict): return {k:cut(v,d+1,n) for k,v in o.items() if k not in('links','logo','logos','headshot','uid','guid','href','color','alternateColor','news')}
    if isinstance(o,list): return [cut(v,d+1,n) for v in o[:n]]+([f'...{len(o)}'] if len(o)>n else [])
    return o if not isinstance(o,str) else o[:70]
if __name__=="__main__":
    for f in sys.argv[1:]:
        d=json.load(gzip.open(f)); print('SHAPE',f)
        for k,v in d.items():
            n=6 if k in('plays','scoringPlays') else 2
            s=json.dumps(cut(v,0,n),ensure_ascii=False)
            for i in range(0,min(len(s),14000),900): print('SH',k,s[i:i+900])
        if 'boxscore' in d: 
            print('SHSTAT',json.dumps([[ (s.get('name'),s.get('displayValue')) for s in t.get('statistics',[])] for t in d['boxscore'].get('teams',[])][:2])[:3000])
