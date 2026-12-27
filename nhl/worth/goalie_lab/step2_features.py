"""Goalie lab, step 2: ratings by shot type and mixed logits, on ten dates. Research code behind docs/whitepapers/nhl-goalie-skill.md; nothing on a card reads it. Run the steps in order from the repo root; files go to /tmp/gl."""
# ratings and features at each date, from shots before it
import os; os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd,scipy.sparse as sp,sys
from multiprocessing import Pool
from scipy.linalg import cho_factor,cho_solve
sys.path[:0]=['nhl/contracts','nhl/players']
from sklearn.linear_model import LogisticRegression
S=pd.read_pickle('/tmp/gl/shots.pkl'); S=S[S.xg>0].copy(); S['lo']=np.log(S.xg.clip(1e-5,.999)/(1-S.xg.clip(1e-5,.999)))
S['xq']=0.
for y,d in S[S.sog].groupby('season'):
    X=np.c_[d.lo,d.lo**2,pd.get_dummies(d.shot_type).values]; S.loc[d.index,'xq']=LogisticRegression(max_iter=500).fit(X,d.goal).predict_proba(X)[:,1]
D=[pd.Timestamp(x) for y in range(2022,2027) for x in (f'{y}-01-01',f'{y}-09-01')]; END=D[1:]+[pd.Timestamp('2027-01-01')]
GID=np.sort(S.goalie_id.unique()).astype(int)
def mixed(d,w,y,off,lam):
    """goals ~ offset + goalie + shooter + defending team this season + rink, each pulled to zero; returns goalie effects (log odds) and their posterior variance"""
    cs=[pd.factorize(d.goalie_id)[0],pd.factorize(d.p1.fillna(0))[0],pd.factorize(d.deft*1e5+d.season//10000)[0],pd.factorize(d.home)[0]]; n=[c.max()+1 for c in cs]; o=np.r_[0,np.cumsum(n)]
    X=sp.csr_matrix((np.ones(4*len(d)),(np.tile(np.arange(len(d)),4),np.concatenate([c+k for c,k in zip(cs,o)]))),(len(d),o[-1])); pen=np.repeat(lam,n); b=np.zeros(o[-1]); a=0.
    for _ in range(3):
        p=1/(1+np.exp(-(off+a+X@b))); W=w*p*(1-p); a+=(w*(y-p)).sum()/W.sum(); p=1/(1+np.exp(-(off+a+X@b))); H=(X.T@X.multiply(W[:,None])).toarray(); H[np.diag_indices_from(H)]+=pen; c=cho_factor(H); b+=cho_solve(c,X.T@(w*(y-p))-pen*b)
    ids=pd.factorize(d.goalie_id)[1].astype(int); inv=cho_solve(c,np.eye(len(H),n[0])); return pd.Series(-b[:n[0]],ids),pd.Series(np.diag(inv[:n[0]]),ids)
def one(k):
    t=D[k]; d=S[S.day<t]; age=(t-d.day).dt.days.values/365.25; out={}
    f=S[(S.day>=t)&(S.day<END[k])].groupby('goalie_id'); out['xga']=f.xg.sum(); out['ga']=f.goal.sum(); q=S[(S.day>=t)&(S.day<END[k])&S.sog].groupby('goalie_id'); out['xgas']=q.xq.sum()
    for m in (.5,.7,.85):
        w=m**age; r=w*(d.xg-d.goal)
        def add(nm,mask): out[f'{nm}|{m}|r']=r[mask].groupby(d.goalie_id[mask]).sum(); out[f'{nm}|{m}|x']=(w*d.xg)[mask].groupby(d.goalie_id[mask]).sum()
        add('all',slice(None)) if False else add('all',d.xg>0)
        if True:
            for nm,mk in dict(low=d.xg<.04,mid=(d.xg>=.04)&(d.xg<.12),high=d.xg>=.12,ev=(d.own_sk==5)&(d.opp_sk==5),pk=d.own_sk>d.opp_sk,reb=d.rebound>0,rush=d.rush>0,clean=(d.rebound==0)&(d.rush==0),wrist=d.shot_type.isin(['wrist','snap']),slap=d.shot_type=='slap',tip=d.shot_type.isin(['tip-in','deflected']),back=d.shot_type=='backhand',wide=d.lat.abs()>22,left=d.lat<-5,right=d.lat>5).items(): add(nm,mk)
        g=d.sog; rr=(w*(d.xq-d.goal))[g]; out[f'sog|{m}|r']=rr.groupby(d.goalie_id[g]).sum(); out[f'sog|{m}|x']=(w*d.xq)[g].groupby(d.goalie_id[g]).sum()
        # rebounds given up against the usual rate for such shots
        z=d[g&(d.goal==0)]; u=pd.cut(z.xg,[0,.01,.02,.04,.07,.12,1]).astype(str)+z.shot_type.isin(['slap']).astype(str)+z.season.astype(str); e=z.reb_next.groupby(u).transform('mean'); ww=w[(g&(d.goal==0)).values]
        out[f'rebc|{m}|r']=(ww*(e-z.reb_next)).groupby(z.goalie_id).sum(); out[f'rebc|{m}|x']=(ww*e).groupby(z.goalie_id).sum()
        # missed shots drawn against the usual share (big, square goalies make shooters miss)
        u2=pd.cut(d.xg,[0,.01,.02,.04,.07,.12,1]).astype(str)+d.season.astype(str)+d.home.astype(str); e=(~d.sog).astype(float).groupby(u2).transform('mean'); out[f'miss|{m}|r']=(w*((~d.sog)*1.-e)).groupby(d.goalie_id).sum(); out[f'miss|{m}|x']=(w*e).groupby(d.goalie_id).sum()
        for nm,lam in dict(a=(150,60,200,300),b=(300,60,200,300),c=(150,60,60,300),d=(150,1e6,1e6,1e6),e=(300,1e6,1e6,1e6),f=(75,60,200,300)).items():
            b,v=mixed(d,w,d.goal.values,d.lo.values,lam); out[f'mix{nm}|{m}|b']=b; out[f'mix{nm}|{m}|v']=v
        dd=d[g]; lo=np.log(dd.xq/(1-dd.xq)).values
        for nm,lam in dict(sa=(150,60,200,300),sb=(300,60,200,300),sd=(150,1e6,1e6,1e6)).items():
            b,v=mixed(dd,w[g.values],dd.goal.values,lo,lam); out[f'mix{nm}|{m}|b']=b; out[f'mix{nm}|{m}|v']=v
    o=pd.DataFrame(out); o.index=o.index.astype(int); o.index.name='goalie_id'; o['k']=k; return o.reset_index()
if __name__=='__main__':
    ks=[int(x) for x in sys.argv[1:]] or range(10)
    with Pool(4) as p: R=p.map(one,sorted(ks,reverse=True),chunksize=1)
    pd.concat(R).to_pickle('/tmp/gl/feat.pkl'); print(pd.concat(R).groupby('k')[['xga','ga']].sum())
