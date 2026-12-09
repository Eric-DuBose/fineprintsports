"""Model 6 review: Game Score and the three stars (gamedata.py:208-240). Writes /tmp/nhl-review/gamescore.md.

What can be checked without shift charts: (1) the size of the term Game Score drops (0.05 x on-ice 5-on-5 shot attempts
for minus against). A skater's on-ice differential can be no larger in size than his team's whole 5-on-5 differential,
so 0.05 x |team differential| bounds it. (2) How often plus-minus, the stand-in for 5-on-5 on-ice goals, includes
goals that are not 5-on-5 (power-play goals do not count in plus-minus; shorthanded and empty-net goals do; 5-on-5 GF/GA
in the published formula excludes all of them). Every 2026-27 game. Per-game reconciliation with the box score is in
recap_facts_review.py.
"""
import common as C  # first: sets OMP_NUM_THREADS
import numpy as np, pandas as pd

ev = C.events()
cur = ev[(ev.season == C.CUR) & (ev.period_type != "SO")]
att = cur[cur.type.isin(["shot-on-goal", "missed-shot", "goal", "blocked-shot"]) & (cur.situation == 1551)]
home_att = (att.team_id == att.home_id).groupby(att.game_id).sum(); all_att = att.groupby(att.game_id).size()
diff = (2 * home_att - all_att).abs()
bound = 0.05 * diff
g = cur[cur.type == "goal"]
sit = g.situation.fillna(1551).astype(int).astype(str).str.zfill(4)
ag, as_, hs, hg = (sit.str[i].astype(int) for i in range(4))
home = g.team_id == g.home_id
own = np.where(home, hs, as_); opp = np.where(home, as_, hs); opp_g = np.where(home, ag, hg); own_g = np.where(home, hg, ag)
five = (own == 5) & (opp == 5) & (opp_g == 1) & (own_g == 1)
pm_counts = ~((own - (own_g == 0)) > opp) & ~((own == 1) & (opp == 0))     # plus-minus skips power-play goals and penalty shots
out = ["# Game Score review", "", __doc__.strip(), "",
       f"2026-27, {len(diff)} games. The dropped attempt term is at most 0.05 x the team's 5-on-5 attempt differential: median bound {bound.median():.2f}, "
       f"90th percentile {bound.quantile(.9):.2f}, largest {bound.max():.2f} Game Score points. A skater is on the ice for roughly a third of his team's "
       f"5-on-5 time, so his own term is usually well under the bound.",
       f"Goals ({len(g):,}): 5-on-5 with both goalies in {100 * five.mean():.1f}%. Goals that move plus-minus but are not 5-on-5 GF/GA (shorthanded, empty net, "
       f"4-on-4, 3-on-3 overtime, extra attacker): {100 * (pm_counts & ~five).mean():.1f}% of all goals.", ""]
C.write("gamescore.md", "\n".join(out))
