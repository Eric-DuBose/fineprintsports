"""Goalie lab, step 3: ten families of model, each trained on earlier half seasons. Research code behind docs/whitepapers/nhl-goalie-skill.md; nothing on a card reads it. Run the steps in order from the repo root; files go to /tmp/gl."""
import os; os.environ['OMP_NUM_THREADS']='1'
import sys,numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
sys.path[:0]=['nhl/contracts','nhl/players']

import goalies as g
from sklearn.linear_model import PoissonRegressor
from sklearn.decomposition import PCA
from sklearn.cross_decomposition import PLSRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF,WhiteKernel,ConstantKernel
from joblib import Parallel,delayed
F=pd.read_pickle('/tmp/gl/feat.pkl').reset_index(drop=True); D=[pd.Timestamp(x) for y in range(2022,2027) for x in (f'{y}-01-01',f'{y}-09-01')]
s,lg,born=g.seasons(); s=s[s.season<2021]; s=s.assign(r=s.gp*28*(s.sv_pct-s.season.map(lg)),x=s.gp*2.9)
G=pd.read_pickle('/tmp/gl/games.pkl')
rows=[]
for k,t in enumerate(D):
    a=t.year-.5-s.season-(.5 if t.month==1 else 0); 
    for m in (.5,.7,.85):
        w=m**np.maximum(t.year+(0 if t.month==1 else .67)-(s.season+1),0); q=pd.DataFrame(dict(i=s.player_id,r=w*s.r.fillna(0),x=w*s.x*s.r.notna())).groupby('i').sum(); F.loc[F.k==k,f'old|{m}|r']=F.goalie_id[F.k==k].map(q.r); F.loc[F.k==k,f'old|{m}|x']=F.goalie_id[F.k==k].map(q.x)
    p=G[(G.day<t)&(G.day>=t-pd.Timedelta(days=365))]; F.loc[F.k==k,'gp1']=F.goalie_id[F.k==k].map(p.groupby('player_id').size()); F.loc[F.k==k,'age']=[(t-born[i]).days/365.25 if i in born.index else 28 for i in F.goalie_id[F.k==k]]
F=F[F.xga.fillna(0)>0].reset_index(drop=True); F.ga=F.ga.fillna(0)
F['gp1']=F.gp1.fillna(0); F['mu']=F.xga*F.ga.groupby(F.k).transform('sum')/F.xga.groupby(F.k).transform('sum'); F['y']=(F.mu-F.ga)/F.mu
def dev(mu,y): return 2*(np.where(y>0,y*np.log(np.maximum(y,1e-9)/mu),0)-(y-mu))
NM='low mid high ev pk reb rush clean wrist slap tip back wide left right rebc miss sog all old'.split()
def rate(n,m,K): return (F[f'{n}|{m}|r'].fillna(0)/(F[f'{n}|{m}|x'].fillna(0)+K))
def allh(m,K,h=1.): return (F[f'all|{m}|r'].fillna(0)+h*F[f'old|{m}|r'].fillna(0))/(F[f'all|{m}|x'].fillna(0)+h*F[f'old|{m}|x'].fillna(0)+K)
def comp(m):  # component rates, each pulled to zero by its own record: K scaled to share of all shots
    K=dict(low=80,mid=160,high=160,ev=300,pk=80,reb=60,rush=40,clean=300,wrist=300,slap=40,tip=60,back=40,wide=80,left=160,right=160,rebc=60,miss=60,sog=400,all=400,old=400); return pd.DataFrame({n:rate(n,m,K[n]) for n in NM})
C={m:comp(m) for m in (.7,.85)}
ctx=pd.DataFrame(dict(age=(F.age-28)/5,age2=((F.age-28)/5)**2,work=np.sqrt(F.gp1),seen=np.log1p(F['all|0.85|x'].fillna(0)+F['old|0.85|x'].fillna(0))))
SK=['low','mid','high','ev','pk','reb','rush','clean','wrist','slap','tip','back','left','right','wide']
def center(v,k=F.k,w=F.mu): return v-(v*w).groupby(k).transform('sum')/w.groupby(k).transform('sum')
def pois(X,tr,te,al): # goals / mu, weights mu: Poisson with exposure
    m=make_pipeline(StandardScaler(),PoissonRegressor(alpha=al,max_iter=500)).fit(X[tr],(F.ga/F.mu)[tr],poissonregressor__sample_weight=F.mu[tr]); return -np.log(m.predict(X[te]))
M={}
def fam(name): 
    def d(f): M[name]=f; return f
    return d
def slope(v): return lambda tr,te,_: v[te]*np.polyfit(center(v)[tr],F.y[tr],1,w=np.sqrt(F.mu[tr]))[0]
R={('eb',m,K):center(allh(m,K,h)) for m in (.7,.85) for K in (200,400,800) for h in (0,.5,1.) for m in (m,)} if 0 else {(m,K,h):center(allh(m,K,h)) for m in (.5,.7,.85) for K in (200,400,800) for h in (0,.5,1.)}
RC={(m,K):center(rate('clean',m,K)) for m in (.5,.7,.85) for K in (150,300,600)}
X1={m:C[m][SK] for m in C}; X2={m:pd.concat([C[m][SK+['sog','all','old','rebc','miss']],ctx],axis=1) for m in C}; X3={m:pd.concat([C[m][['clean','reb','rush','high','pk','old']],ctx],axis=1) for m in C}
A=(.003,.01,.03,.1,.3)
def pca(X,n):
    def f(tr,te): Z=make_pipeline(StandardScaler(),PCA(n)).fit(X); T=pd.DataFrame(make_pipeline(StandardScaler(),PCA(n)).fit(X[tr]).transform(X),index=X.index); return pois(T,tr,te,.003)
    return f
def pls(X,n): 
    def f(tr,te):
        m=make_pipeline(StandardScaler(),PLSRegression(n)).fit(X[tr],F.y[tr]) # unweighted loadings on sqrt weights below
        return m.predict(X[te]).ravel()
    return f
def gbm(X,lr,l):
    def f(tr,te):
        o=0
        for s in range(3): o=o-np.log(HistGradientBoostingRegressor(loss='poisson',learning_rate=lr,max_iter=60,max_leaf_nodes=l,min_samples_leaf=40,l2_regularization=50,random_state=s,max_features=.5).fit(X[tr],(F.ga/F.mu)[tr],sample_weight=F.mu[tr]).predict(X[te]))/3
        return o
    return f
def gp(X,ls,sv):
    def f(tr,te):
        sc=StandardScaler().fit(X[tr]); a,b=sc.transform(X[tr]),sc.transform(X[te]); k=lambda p,q:sv*np.exp(-((p[:,None]-q[None])**2).sum(2)/2/ls**2/X.shape[1])+sv*(p@q.T)/X.shape[1]; return k(b,a)@np.linalg.solve(k(a,a)+np.diag(1/F.mu[tr].values),F.y[tr].values)
    return f
fams={'record':[(lambda v:lambda tr,te:v[te].values)(v) for v in R.values()],'clean shots':[(lambda v:lambda tr,te:v[te].values)(v) for v in RC.values()],
'mixed logit':[(lambda v:lambda tr,te:v[te].values)(center(F[f'mix{n}|{m}|b'].fillna(0))) for n in ('a','b','c','d','e','sa','sb','sd') for m in (.5,.7,.85)],
'glm types':[(lambda X,a:lambda tr,te:pois(X,tr,te,a))(X1[m],a) for m in X1 for a in A],'glm all':[(lambda X,a:lambda tr,te:pois(X,tr,te,a))(X2[m],a) for m in X2 for a in A],'glm small':[(lambda X,a:lambda tr,te:pois(X,tr,te,a))(X3[m],a) for m in X3 for a in A],
'pca':[pca(X[m],n) for X in (X1,X2) for m in X for n in (1,2,3,5,8)],'pls':[pls(X[m],n) for X in (X1,X2) for m in X for n in (1,2,3)],'trees':[gbm(X[m],lr,l) for X in (X2,X3) for m in (.85,) for lr in (.02,.05) for l in (3,6)],'gp':[gp(X[m],ls,sv) for X in (X1,X3) for m in (.85,) for ls in (1,2) for sv in (.0005,.002,.006)]}
def job(fm,i,te): # train on blocks < te
    tr=F.k<te; q=F.k==te; v=pd.Series(np.asarray(fams[fm][i](tr,q)),F.index[q]); return fm,i,te,center(v,F.k[q],F.mu[q])
if __name__=='__main__':
    out=Parallel(4)(delayed(job)(fm,i,te) for fm in fams for i in range(len(fams[fm])) for te in range(1,10))
    P={}
    for fm,i,te,v in out: P.setdefault((fm,i),[]).append(v)
    P=pd.DataFrame({k:pd.concat(v) for k,v in P.items()}); pd.to_pickle((F,P),'/tmp/gl/pred.pkl')
