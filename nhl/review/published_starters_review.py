"""Published starters against the old projection (Statistician, Dec 28 2026; docs/models/CHANGELOG.md v3.2).
Part 1 builds walk-forward predictions under four goalie inputs; part 2 reports paired log loss with intervals over dates.
Run from the repo root with scikit-learn installed. Writes only under /tmp/sg."""

# ---- part 1: walk-forward predictions ----
import sys,time; sys.dont_write_bytecode=True
sys.path[:0]=["nhl/review","nhl/game"]
import common as C, numpy as np, pandas as pd, pickle
from multiprocessing import Pool
import pregame_v3 as V
B=V.build(C.oos_shots()); G,LU=B["G"],B["LU"]
st=LU[(LU.pos=="G")&(LU.starter==1)].drop_duplicates(["game_id","team_id"])
act={(g,t):p for g,t,p in zip(st.game_id,st.team_id,st.player_id)}
fin=G[G.hw.notna()]
allk=[(g,t) for g,h,a in zip(fin.gid,fin.h,fin.a) for t in (h,a)]
print("finished",len(fin),"team-games without a starter flag:",sum(k not in act for k in allk),flush=True)
def mk(m):
    if m=="A": return V.features_v3(B)                               # training rows and actual lineups
    if m=="A_unk": return V.features_v3(B,unknown=allk)
    if m=="A_old": return V.features_v3(B,starters={k:v for k,v in V.projected_starters(G,LU).items() if k in act})
    if m=="old": return V.features_v3(B,actual=False)
    if m=="act": return V.features_v3(B,actual=False,starters=act)
    if m=="unk": return V.features_v3(B,actual=False,unknown=allk)
def lg(F):
    F=F.copy(); F["gk_h"]=F["gk_a"]=V.P["gk_mu"]*30; F["gk_gap"]=0.0; return F
def run(a):
    n,F,Fp=a; f=V.SHIP; p=np.full(len(F),np.nan); ok=V._train_mask(F,f); X=F[f].values.astype(float); Xp=Fp[f].values.astype(float); y=F.hw.values; day=F.day.values
    for d0 in np.unique(day[F.hw.notna().values]):
        blk=np.where(day==d0)[0]; tr=ok&(day<d0)
        if tr.sum()<V.MIN_TRAIN: continue
        good=blk[~np.isnan(Xp[blk]).any(axis=1)]
        if len(good): p[good]=V.Model(f,V.C,1.0).fit(X[tr],y[tr]).predict(Xp[good])
    return n,p
if __name__=="__main__":
    ms=["A","A_unk","A_old","old","act","unk"]
    with Pool(4) as P:
        Fs=dict(zip(ms,P.map(mk,ms,chunksize=1)))
        Fs["A_lg"]=lg(Fs["A"]); Fs["lg"]=lg(Fs["old"])
        # one side published, other not
        for s,o in (("h","a"),("a","h")):
            F=Fs["act"].copy(); F["gk_"+o]=Fs["unk"]["gk_"+o]; F["gk_gap"]=F.gk_h-F.gk_a; Fs["one_"+s]=F
        R=dict(P.map(run,[(k,Fs["A"],v) for k,v in Fs.items()],chunksize=1))
    pickle.dump((Fs,R),open("/tmp/sg/res.pkl","wb")); print("done")

# ---- part 2: the comparison ----
import sys; sys.dont_write_bytecode=True
sys.path[:0]=["nhl/game"]
import pickle,numpy as np,pandas as pd
Fs,R=pickle.load(open("/tmp/sg/res.pkl","rb")); F=Fs["A"]; y=F.hw.values
m=~np.isnan(y)
for p in R.values(): m&=~np.isnan(p)
sea=F.season.values; day=F.day.values
ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p))
def boot(d,days,n=4000,seed=1):
    u,i=np.unique(days,return_inverse=True); s=np.bincount(i,d); c=np.bincount(i); r=np.random.default_rng(seed).integers(0,len(u),(n,len(u)))
    b=s[r].sum(1)/c[r].sum(1); return 1000*d.mean(),*(1000*np.percentile(b,[2.5,97.5]))
S={"all":m,"since 22-23":m&(sea>20212022),"dev":m&(sea>20212022)&(sea<20252026),"test":m&(sea>=20252026),**{str(s):m&(sea==s) for s in np.unique(sea)}}
print("Bootstrap over dates; thousandths, first minus second, negative = first better")
for k,M in S.items():
    print("\n",k,M.sum(),"games",len(np.unique(day[M])),"dates","home rate",y[M].mean().round(3))
    print("  LL",{n:round(ll(R[n])[M].mean(),4) for n in ("old","act","unk","lg","A","A_old","A_unk","A_lg")}, "Brier",{n:round(((R[n]-y)**2)[M].mean(),4) for n in ("old","act","unk","lg")},
     "base home", round(-(y[M].mean()*np.log(y[M].mean())+(1-y[M].mean())*np.log(1-y[M].mean())),4))
    for a,b in (("act","old"),("unk","old"),("unk","lg"),("lg","old"),("act","unk"),("act","lg"),("A","A_old"),("A_unk","A_lg"),("A_unk","A_old"),("one_h","old"),("one_a","old")):
        print("  %s - %s: %+.2f [%+.2f, %+.2f]"%(a,b,*boot((ll(R[a])-ll(R[b]))[M],day[M])))
for k in ("all","since 22-23","20252026","20262027"):
    M=S[k]
    print("\nMOVE",k)
    for a,b in (("act","old"),("unk","old"),("act","unk"),("one_h","old")):
        d=100*np.abs(R[a]-R[b])[M]; print("  ",a,b,"mean %.2f median %.2f p95 %.2f max %.2f; >2pt %.1f%%"%(d.mean(),np.median(d),np.percentile(d,95),d.max(),100*(d>2).mean()), "pick flips",int(((R[a]>.5)!=(R[b]>.5))[M].sum()))
    for nm in ("all finished",):
        o=Fs["old"]; h=(o.gk_id_h==F.gk_id_h).values[M]; a=(o.gk_id_a==F.gk_id_a).values[M]; b2h=(F.b2b_h==1).values[M]; b2a=(F.b2b_a==1).values[M]
        t=np.r_[h,a]; bb=np.r_[b2h,b2a]
        print("   right goalie %.1f%% of %d team-games; b2b %.1f%% (%d); else %.1f%%; both right %.1f%%"%(100*t.mean(),len(t),100*t[bb].mean(),bb.sum(),100*t[~bb].mean(),100*(h&a).mean()))
    w=~(h&a); d=(ll(R["act"])-ll(R["old"]))[M][w]; print("   games with a wrong projection:",w.sum(),"act-old %+.2f [%+.2f, %+.2f]"%boot(d,day[M][w]),"mean move %.2f"%(100*np.abs(R["act"]-R["old"])[M][w].mean()))
# all finished current season incl. early
M=(sea==20262027)&~np.isnan(y); o=Fs["old"]
print("season to date all finished",M.sum(),"right",np.r_[(o.gk_id_h==F.gk_id_h).values[M],(o.gk_id_a==F.gk_id_a).values[M]].mean())
# rating error in goals/game against the actual starter's rating
for k in ("all","20262027"):
    M=S[k]
    for n in ("old","unk","lg"):
        e=np.r_[(Fs[n].gk_h-F.gk_h).values[M],(Fs[n].gk_a-F.gk_a).values[M]]; print(k,n,"goalie rating RMSE vs actual %.4f bias %+.4f"%(np.sqrt((e**2).mean()),e.mean()))
# calibration slope
from sklearn.linear_model import LogisticRegression
import warnings; warnings.filterwarnings("ignore")
for k in ("all","20252026","20262027"):
    M=S[k]; print(k,{n:round(float(LogisticRegression(C=1e6).fit(np.log(R[n]/(1-R[n]))[M].reshape(-1,1),y[M]).coef_[0][0]),3) for n in ("old","act","unk","lg")})
M=S["all"]; q=pd.qcut(R["act"][M],10,labels=False); print(pd.DataFrame(dict(q=q,act=R["act"][M],unk=R["unk"][M],y=y[M])).groupby("q").mean().round(3))
print("gk identical in training rows with/without: ", Fs["A"].gk_id_h.notna().mean())
