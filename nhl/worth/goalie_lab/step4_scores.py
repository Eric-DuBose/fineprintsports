"""Goalie lab, step 4: what each family forecast, with intervals. Research code behind docs/whitepapers/nhl-goalie-skill.md; nothing on a card reads it. Run the steps in order from the repo root; files go to /tmp/gl."""
import pandas as pd,numpy as np,warnings; warnings.filterwarnings('ignore')
F,P=pd.read_pickle('/tmp/gl/pred.pkl'); 
def dev(mu,y): return 2*(np.where(y>0,y*np.log(np.maximum(y,1e-9)/mu),0)-(y-mu))
mu,y,k=F.mu.values,F.ga.values,F.k.values; b0=dev(mu,y)
gain={c:np.where(P[c].reindex(F.index).notna(),b0-dev(mu*np.exp(-P[c].reindex(F.index).fillna(0).values),y),0) for c in P}
fam=sorted({c[0] for c in P}); chosen={}
for f in fam: # choice for block t uses blocks 1..t-1 only
    v=np.zeros(len(F)); pv=np.full(len(F),np.nan); pick=[]
    for t in range(3,10):
        c=max([c for c in P if c[0]==f],key=lambda c:gain[c][(k<t)&(k>=1)].sum()); pick.append(c[1]); v[k==t]=gain[c][k==t]; pv[k==t]=P[c].reindex(F.index)[k==t]
    chosen[f]=(v,pv,pick)
def add(n,pv): v=np.where(np.isnan(pv),0,b0-dev(mu*np.exp(-np.nan_to_num(pv)),y)); chosen[n]=(v,pv,[])
add('blend all',np.mean([chosen[f][1] for f in fam],0)); add('blend record+clean',np.mean([chosen[f][1] for f in('record','clean shots')],0)); add('blend record+clean+glm small',np.mean([chosen[f][1] for f in('record','clean shots','glm small')],0))
fz=F.index*0
T=k>=3; ids=F.goalie_id.values[T]; u,inv=np.unique(ids,return_inverse=True); rng=np.random.default_rng(0); W=np.array([np.bincount(rng.integers(0,len(u),len(u)),minlength=len(u)) for _ in range(3000)])
S=lambda v:np.bincount(inv,v[T],len(u)); ref=S(chosen['record'][0]); B=b0[T].sum()
print('baseline deviance',round(B,1),'rows',T.sum(),'goalies',len(u))
for n,(v,pv,pk) in sorted(chosen.items(),key=lambda t:-t[1][0].sum()):
    z=S(v); lo,hi=np.percentile(W@z,[2.5,97.5]); l2,h2=np.percentile(W@(z-ref),[2.5,97.5]); q=pv[T]; e=((mu-y)/mu)[T]; w=mu[T]; sl=(w*q*e).sum()/(w*q*q).sum(); num=np.bincount(inv,w*q*e,len(u)); den=np.bincount(inv,w*q*q,len(u)); s1,s2=np.percentile((W@num)/(W@den),[2.5,97.5]); r2=1-(w*(e-q)**2).sum()/(w*e**2).sum()
    print(f'{n:30s} gain {z.sum():5.1f} [{lo:5.1f},{hi:5.1f}] vs record {z.sum()-ref.sum():5.1f} [{l2:5.1f},{h2:5.1f}] slope {sl:.2f} [{s1:.2f},{s2:.2f}] err removed {r2:.1%}', [round(v[k==t].sum(),1) for t in range(3,10)],pk)
