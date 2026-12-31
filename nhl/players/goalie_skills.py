"""The goalie version of the skill grid (skills.py): this season's stats for every goalie with 10 or more games, and where one of them ranks as a percentile.

Expected goals are FP-xG v1 and empty-net goals are left out, as in card_facts.league. "Goals saved" is expected goals minus goals. A good start beats expected; a bad one gives up 1.5 goals more
than expected and a stolen one 1.5 fewer. A shot is counted against the goalie who was in net for it. The stats and their order are the menu Eric agreed to on Dec 30 2026.
"""
import numpy as np, pandas as pd
import card_facts as CF

MIN_GAMES = 10
LOW = {"reb60", "bad", "gaa"}
BUSY = {"sa60", "xga60", "xgps", "gp"}                      # how much work he gets, neither good nor bad
TILES = [("mid", "High slot<br>and circles"), ("inner", "Inner slot"), ("long", "Point"), ("rebgsa", "Rebounds"), ("easy", "Everything but<br>top chances")]
LINE = [("w", "Wins"), ("so", "Shutouts"), ("sv", "Saves"), ("gsae", "Saved vs. expected"), ("min", "Minutes"), ("sup", "Goal support")]
BLOCKS = [("Stopping pucks", [("gsae60", "Goals saved per 60"), ("hqsv", "Top-chance saves"), ("svp", "Save percentage"), ("ev", "Five-on-five goals saved"), ("pksv", "Penalty-kill saves")]),
          ("Night to night", [("good", "Good starts"), ("bad", "Bad starts"), ("steal", "Starts he stole"), ("starts", "Starts"), ("gaa", "Goals-against average")]),
          ("Workload", [("sa60", "Shots faced per 60"), ("xga60", "Expected goals faced"), ("xgps", "Danger per shot"), ("reb60", "Rebounds allowed"), ("gp", "Games played")])]


def table(least=MIN_GAMES):
    """One row a goalie with that many games this season."""
    L, sh, _ = CF.league(); g = L[(L.season == CF.CUR) & (L.pos == "G") & (L.toi_sec > 0)]; g = g.assign(gsae=g.xga - g.ga); q = sh[(sh.season == CF.CUR) & sh.goalie_id.notna() & (sh.period <= 5) & sh.game_id.isin(g.game_id)]; q = q.assign(gsa=q.xg - q.goal); s = g.groupby("player_id"); t = s.toi_sec.sum() / 3600
    sv = lambda d: 1 - d[d.on].groupby("goalie_id").goal.mean(); per = lambda d: 100 * d.groupby("goalie_id").gsa.mean(); st = g[g.starter == 1]; share = lambda m: 100 * m.groupby(st.player_id).mean(); on = q[q.on].groupby("goalie_id").size(); reb = q[q.rebound.astype(bool)]
    mine = np.where(g.home, g.home_score, g.away_score) - ((g.last_period == "SO") & (np.where(g.home, g.home_score > g.away_score, g.away_score > g.home_score))); whole = g.groupby(["game_id", "team_id"]).player_id.transform("size") == 1
    o = pd.DataFrame(dict(gsae60=s.gsae.sum() / t, hqsv=sv(q[q.hq]), svp=1 - s.goals_against.sum() / s.shots_against.sum(), ev=per(q[(q.own_sk == 5) & (q.opp_sk == 5)]), pksv=sv(q[q.own_sk > q.opp_sk]), mid=sv(q[q.zone.isin(["High slot", "Left side", "Right side"])]), inner=sv(q[q.zone == "Inner slot"]), long=sv(q[q.zone == "Point"]),
                          rebgsa=per(reb), easy=per(q[~q.hq]), good=share(st.gsae > 0), bad=share(st.gsae <= -1.5), steal=share(st.gsae >= 1.5), starts=s.starter.sum(), gaa=s.goals_against.sum() / t, sa60=s.shots_against.sum() / t, xga60=s.xga.sum() / t, xgps=100 * s.xga.sum() / on, reb60=reb.groupby("goalie_id").size() / t, gp=s.size(),
                          w=(g.decision == "W").groupby(g.player_id).sum(), so=((g.goals_against == 0) & whole).groupby(g.player_id).sum(), sv=s.saves.sum(), gsae=s.gsae.sum(), min=s.toi_sec.sum() / 60, sup=pd.Series(mine, g.index).groupby(g.player_id).mean()))
    return o[o.gp >= least]


def skills(pid):
    T = table(); f = lambda k, v, m: (float(m), min(99, max(1, int(100 * ((v > m) if k in LOW else (v < m)).mean()))), int(((v < m) if k in LOW else (v > m)).sum()) + 1, len(v)); return {k: f(k, T[k].dropna(), T[k][pid]) for k in T}, T


def saved(pid):
    """[(season, goals saved above expected)], the season being played last."""
    L = CF.league()[0]; g = L[(L.player_id == pid) & (L.pos == "G")]; return [(int(s), float(v)) for s, v in (g.xga - g.ga).groupby(g.season).sum().items()]
