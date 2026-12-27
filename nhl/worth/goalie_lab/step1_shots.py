"""Goalie lab, step 1: every shot with its goalie, shooter, rink and what followed. Research code behind docs/whitepapers/nhl-goalie-skill.md; nothing on a card reads it. Run the steps in order from the repo root; files go to /tmp/gl."""
import pathlib; pathlib.Path('/tmp/gl').mkdir(exist_ok=True)
import sys; sys.path[:0]=['nhl/players','nhl/game','nhl/contracts']
import card_facts as CF, xg, numpy as np, pandas as pd
L,sh,P=CF.league(); L=L.assign(day=pd.to_datetime(L.date)); g=L.drop_duplicates('game_id').set_index('game_id')
s=sh[~sh.empty_net.astype(bool)&sh.goalie_id.notna()].copy(); s['day']=s.game_id.map(g.day); s=s[s.day.notna()]
s['home']=s.game_id.map(g.home_id).astype(int); s['deft']=np.where(s.team_id==s.home,s.game_id.map(L.groupby('game_id').team_id.agg(lambda x:0)),0)
t=L.groupby('game_id').team_id.unique(); a=pd.DataFrame(t.tolist(),index=t.index); aw=np.where(a[0]==g.home_id.reindex(a.index),a[1],a[0]); s['away']=s.game_id.map(pd.Series(aw,a.index)).astype(int); s['deft']=np.where(s.team_id==s.home,s.away,s.home)
s=s[(s.period<=4)]; s=s.sort_values(['game_id','idx'])
# does another shot by the same team follow within 3 s in play (rebound given up)
n=s.groupby('game_id'); same=(n.team_id.shift(-1)==s.team_id)&(n.period.shift(-1)==s.period)&(n.sec.shift(-1)-s.sec<=3)
s['sog']=s.type.isin(['shot-on-goal','goal']); s['reb_next']=(same&s.sog&(s.goal==0)).astype(int)
print(s.type.value_counts(),s.groupby('season').agg(x=('xg','sum'),g=('goal','sum'),r=('reb_next','mean'),sog=('sog','mean')))
s[['game_id','season','day','goalie_id','p1','home','deft','goal','xg','sog','reb_next','dist','lat','depth','angle','rebound','rush','shot_type','own_sk','opp_sk','period']].to_pickle('/tmp/gl/shots.pkl')
G=L[L.pos=='G'][['game_id','day','season','player_id','team_id','starter','toi_sec','xga','gsae','shots_against','saves']]; G.to_pickle('/tmp/gl/games.pkl')
