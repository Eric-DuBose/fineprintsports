"""Parsing and labeling checks that feed several NHL models (recap tags, tonight-card PP%, zone time, xG rush flag).
Writes /tmp/nhl-review/labels.md. Uses NHL play-by-play only (nhl/game/data), no model.

A. Goal strength tag, recap (gamedata.py:120-123): " (PP)" when the scorer's team had more skaters. Checked against a
   corrected rule that counts a pulled goalie's extra attacker as even strength and a penalty shot as its own state.
B. Tonight card PP% (pregame.team_stats, pregame.py:107-111): same skater rule for power-play goals.
C. Offensive-zone time (gamedata.py:271-282): zoneCode of a blocked shot is written from the blocking team's view while
   eventOwnerTeamId is the shooting team, so the loop credits the shooter's offensive-zone time to the blocker.
D. xG rush flag (xg.py:109): prev_zone is the previous event owner's zone, not the shooter's.
E. Box-score reconciliation of goals, shots on goal and power-play goals for the saved target games.
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import glob, json
import numpy as np, pandas as pd
import common as C

ev = C.events()
out = ["# Labeling and parsing checks", ""]

def digits(s):
    s = pd.to_numeric(s, errors="coerce").fillna(1551).astype(int).astype(str).str.zfill(4)
    return [s.str[i].astype(int) for i in range(4)]   # away goalie, away skaters, home skaters, home goalie

# ---- A. goal tags
g = ev[(ev.type == "goal") & (ev.period_type != "SO")].copy()
ag, as_, hs, hg = digits(g.situation)
home = g.team_id == g.home_id
own = np.where(home, hs, as_); opp = np.where(home, as_, hs)
own_g = np.where(home, hg, ag); opp_g = np.where(home, ag, hg)
en = opp_g == 0
tag_code = np.where(en, "EN", np.where(own > opp, "PP", np.where(own < opp, "SH", "EV")))
pen_shot = (own == 1) & (opp == 0)
own_eff = own - (own_g == 0)               # a pulled goalie's sixth skater is not a man advantage
tag_fix = np.where(en, "EN", np.where(pen_shot, "PS", np.where(own_eff > opp, "PP", np.where(own_eff < opp, "SH", "EV"))))
g["code"], g["fix"] = tag_code, tag_fix
cur = g[g.season == C.CUR]
wrong = cur[cur.code != cur.fix]
out += ["## A. Goal strength tags on the recap", "",
        f"2026-27 goals (no shootout): {len(cur):,}. The recap rule tags {int((cur.code == 'PP').sum())} as power-play goals; "
        f"{int(((wrong.code == 'PP')).sum())} of those are wrong: {int(((wrong.code == 'PP') & (wrong.fix == 'EV')).sum())} extra-attacker goals with the scorer's own goalie pulled "
        f"(even strength officially) and {int(((wrong.code == 'PP') & (wrong.fix == 'PS')).sum())} penalty-shot goals. Other tags that change: {int((wrong.code != 'PP').sum())} "
        f"(see the table; an even-strength tag becomes shorthanded when a shorthanded team scores with its goalie pulled). "
        f"All seasons, goals whose tag changes: {int((g.code != g.fix).sum())} of {len(g):,}.", ""]
t = pd.crosstab(cur.code, cur.fix); out += ["Rows: recap tag. Columns: corrected tag (2026-27).", "", C.md_table(t.reset_index().rename(columns={"code": "recap tag"})), ""]

# ---- B. tonight-card PP goals per team (same rule as A, but no empty-net exclusion in pregame.team_stats)
cur2 = cur.copy()
cur2["pp_code"] = own[g.season.values == C.CUR] > opp[g.season.values == C.CUR]
cur2["pp_fix"] = cur2.fix == "PP"
by = cur2.groupby("team_id").agg(code=("pp_code", "sum"), fix=("pp_fix", "sum"))
by["diff"] = by.code - by.fix
out += ["## B. Tonight-card power-play goals (pregame.team_stats)", "",
        f"Power-play goals counted by the card's rule, 2026-27, league total {int(by.code.sum())}; corrected {int(by.fix.sum())}. "
        f"Per team the card over-counts by 0 to {int(by['diff'].max())} goals (median {by['diff'].median():.0f}); "
        f"the rule also counts empty-net goals scored with more skaters.", ""]

# ---- C. zone time, replicating gamedata.py:271-282 on the event table
SKIP = {"stoppage", "period-end", "goal", "game-end", "penalty", "delayed-penalty"}
e = ev[(ev.season == C.CUR) & (ev.period_type != "SO")].sort_values(["game_id", "idx"]).copy()
e["t"] = (e.period - 1) * 1200 + e.sec
nxt_t = e.groupby("game_id").t.shift(-1); nxt_p = e.groupby("game_id").period.shift(-1)
e["dt"] = nxt_t - e.t
ok = (~e.type.isin(SKIP)) & (nxt_p == e.period) & e.zone.notna() & e.team_id.notna() & (e.dt > 0) & (e.dt <= 60)
z = e[ok].copy()
home = z.team_id == z.home_id
def credit(zone):
    # returns +1 if the time goes to the home team as offensive-zone time, -1 away, 0 neutral
    own_o = zone == "O"; own_d = zone == "D"
    return np.where(own_o, np.where(home, 1, -1), np.where(own_d, np.where(home, -1, 1), 0))
z["c_code"] = credit(z.zone)
fixed_zone = np.where((z.type == "blocked-shot") & (z.reason.fillna("") != "teammate-blocked"),
                      z.zone.map({"O": "D", "D": "O", "N": "N"}), z.zone)
z["c_fix"] = credit(pd.Series(fixed_zone, index=z.index))
def share(col):
    hh = z[z[col] == 1].groupby("game_id").dt.sum(); aa = z[z[col] == -1].groupby("game_id").dt.sum()
    d = pd.concat([hh.rename("h"), aa.rename("a")], axis=1).fillna(0)
    return 100 * d.h / (d.h + d.a)
s_code, s_fix = share("c_code"), share("c_fix")
d = pd.concat([s_code.rename("code"), s_fix.rename("fix")], axis=1).dropna()
flip = ((d.code >= 50) != (d.fix >= 50)).mean()
# relation to shot attempts (Corsi) as an external sanity check
att = ev[(ev.season == C.CUR) & ev.type.isin(["shot-on-goal", "missed-shot", "goal", "blocked-shot"]) & (ev.period_type != "SO")]
cf = 100 * (att.team_id == att.home_id).groupby(att.game_id).mean()
d = d.join(cf.rename("cf"))
bs_share = (z.type == "blocked-shot").mean()
out += ["## C. Offensive-zone time estimate", "",
        f"2026-27 games: {len(d)}. Blocked shots are {100 * bs_share:.1f}% of the events that carry zone time. "
        f"Home share of offensive-zone time, as coded vs corrected: mean absolute change {np.mean(np.abs(d.code - d.fix)):.1f} points "
        f"(largest {np.max(np.abs(d.code - d.fix)):.1f}); the team shown with more zone time flips in {100 * flip:.1f}% of games.",
        f"Correlation with the home share of shot attempts (all situations): as coded {d.code.corr(d.cf):.2f}, corrected {d.fix.corr(d.cf):.2f}.", ""]

# coverage and the 60-second cap
gl = e.groupby("game_id").t.max()
cov = z.groupby("game_id").dt.sum() / gl
caps = []
for cap in (20, 30, 60, 120):
    zz = e[(~e.type.isin(SKIP)) & (nxt_p == e.period) & e.zone.notna() & e.team_id.notna() & (e.dt > 0) & (e.dt <= cap)].copy()
    hm = zz.team_id == zz.home_id
    fz = np.where((zz.type == "blocked-shot") & (zz.reason.fillna("") != "teammate-blocked"), zz.zone.map({"O": "D", "D": "O", "N": "N"}), zz.zone)
    c = np.where(fz == "O", np.where(hm, 1, -1), np.where(fz == "D", np.where(hm, -1, 1), 0))
    hh = zz.dt[c == 1].groupby(zz.game_id[c == 1]).sum(); aa = zz.dt[c == -1].groupby(zz.game_id[c == -1]).sum()
    sh_ = (100 * hh / (hh + aa)).reindex(d.index)
    caps.append(f"{cap} s: correlation with the 60 s version {sh_.corr(d.fix):.3f}, with shot-attempt share {sh_.corr(d.cf):.2f}")
out += [f"Time credited to a zone covers {100 * cov.mean():.0f}% of each game's clock on average (the rest is gaps after stoppages, goals and penalties, or gaps over the cap). "
        "Corrected version with other caps on the gap between events: " + "; ".join(caps) + ".", ""]

# ---- D. rush flag
sh = C.shots()
pz = C.prev_zone_shooter_view(sh, ev)
rush_fix = ((sh.dt <= 4) & pz.isin(["N", "D"])).astype(int)
agree = (rush_fix == sh.rush).mean()
out += ["## D. xG rush flag", "",
        f"Unblocked shots, all seasons: {len(sh):,}. Coded rush flag set on {int(sh.rush.sum()):,}; with the previous event's zone turned to the shooter's view, "
        f"{int(rush_fix.sum()):,}. The two agree on {100 * agree:.1f}% of shots. {int(((sh.rush == 1) & (rush_fix == 0)).sum()):,} coded rushes follow an event in the "
        f"shooter's offensive zone (an opponent's giveaway or hit in its own end, or a teammate's blocked shot), and {int(((sh.rush == 0) & (rush_fix == 1)).sum()):,} real "
        f"rushes are missed.", ""]

# ---- E. box-score reconciliation for the target games
rows = []
for f in sorted(glob.glob(str(C.GAME / "data/target/*_box.json"))):
    gid = int(f.split("/")[-1].split("_")[0])
    b = json.load(open(f)); p = json.load(open(f.replace("_box", "_pbp")))
    gg = g[g.game_id == gid]
    for side in ("homeTeam", "awayTeam"):
        tid = b[side]["id"]
        sk = b["playerByGameStats"][side]
        ppg_box = sum(x.get("powerPlayGoals", 0) for x in sk["forwards"] + sk["defense"])
        e_g = ev[(ev.game_id == gid) & (ev.team_id == tid)]
        sog_pbp = int((e_g.type.isin(["shot-on-goal", "goal"]) & (e_g.period_type != "SO")).sum())
        goals_pbp = int(((e_g.type == "goal") & (e_g.period_type != "SO")).sum())
        so_win = 1 if b.get("gameOutcome", {}).get("lastPeriodType") == "SO" and b[side]["score"] > b["awayTeam" if side == "homeTeam" else "homeTeam"]["score"] else 0
        rows.append(dict(game=gid, team=b[side]["abbrev"], goals_box=b[side]["score"], goals_pbp=goals_pbp + so_win,
                         sog_box=b[side]["sog"], sog_pbp=sog_pbp, ppg_box=ppg_box,
                         ppg_recap=int(((gg.team_id == tid) & (gg.code == "PP")).sum()), ppg_fixed=int(((gg.team_id == tid) & (gg.fix == "PP")).sum())))
R = pd.DataFrame(rows)
out += ["## E. Box-score reconciliation (saved target games)", "",
        f"{R.game.nunique()} games, {len(R)} team rows. Goals match on {int((R.goals_box == R.goals_pbp).sum())}, shots on goal on {int((R.sog_box == R.sog_pbp).sum())}, "
        f"power-play goals: recap rule {int((R.ppg_box == R.ppg_recap).sum())}, corrected rule {int((R.ppg_box == R.ppg_fixed).sum())}.", ""]
bad = R[(R.goals_box != R.goals_pbp) | (R.sog_box != R.sog_pbp) | (R.ppg_box != R.ppg_recap)]
if len(bad): out += [C.md_table(bad), ""]
# ---- G. power-play opportunities on the recap (gamedata.py:149-155, 293-295), replicated on the event table
e2 = ev[(ev.season == C.CUR) & (ev.period_type != "SO") & pd.to_numeric(ev.situation, errors="coerce").notna()].sort_values(["game_id", "idx"])
a_g2, a_s2, h_s2, h_g2 = digits(e2.situation)
e2 = e2.assign(m=((e2.period - 1) * 1200 + e2.sec) / 60, e=np.where((a_g2 == 1) & (h_g2 == 1), h_s2 - a_s2, 0))
win_rows = []; splits = 0
for gid, gq in e2.groupby("game_id"):
    end_m = gq.m.max()
    pts_ = list(zip(gq.m, gq.e)) + [(end_m + 1, 0)]
    pps, cur_, start = [], 0, 0
    for t, ee in pts_:
        if ee != cur_:
            if cur_: pps.append((start, 1 if cur_ > 0 else -1, t))
            cur_, start = ee, t
    cnt = [x for x in pps if x[2] - x[0] > .2]
    splits += sum(1 for a_, b_ in zip(pps, pps[1:]) if a_[1] == b_[1] and abs(b_[0] - a_[2]) < 1e-9 and a_[2] - a_[0] > .2 and b_[2] - b_[0] > .2)
    pen = ev[(ev.game_id == gid) & (ev.type == "penalty") & ev.pen_min.isin([2, 4])] if False else None
    win_rows.append(dict(game_id=gid, home=sum(1 for x in cnt if x[1] == 1), away=sum(1 for x in cnt if x[1] == -1)))
W_ = pd.DataFrame(win_rows).set_index("game_id")
pn = ev[(ev.season == C.CUR) & (ev.type == "penalty") & ev.pen_min.isin([2, 4, 5])]
keys = pn.groupby(["game_id", "period", "sec"]).team_id.transform("nunique")
pn = pn[keys == 1]                                      # drop same-second penalties to both teams (often coincidental)
drawn_home = (pn.team_id != pn.home_id).groupby(pn.game_id).sum(); drawn_away = (pn.team_id == pn.home_id).groupby(pn.game_id).sum()
W_ = W_.join(drawn_home.rename("pen_home")).join(drawn_away.rename("pen_away")).fillna(0)
diff = pd.concat([W_.home - W_.pen_home, W_.away - W_.pen_away])
out += ["## G. Power-play opportunities on the recap", "",
        f"2026-27, {len(W_)} games. The recap counts a power play each time the skater gap with both goalies in changes to a nonzero value and lasts over 12 seconds. "
        f"Back-to-back windows for the same team with no gap between them (for example a 5-on-3 that becomes a 5-on-4; the NHL also counts two penalties as two opportunities, so these are not errors by themselves): {splits}. "
        f"Against a count of the opponent's minor and major penalties (same-second penalties to both teams dropped), the recap count is higher in {100 * (diff > 0).mean():.1f}% "
        f"of team-games, lower in {100 * (diff < 0).mean():.1f}%, equal in {100 * (diff == 0).mean():.1f}%. Neither is the official count, which is not in the offline data.", ""]

# ---- F. zone code vs geometry: whose view is each event's zoneCode written from?
e = ev[ev.x.notna() & ev.zone.isin(["O", "D", "N"]) & ev.team_id.notna() & ev.home_def_side.isin(["left", "right"])]
home = e.team_id == e.home_id
att_right = np.where(home, e.home_def_side == "left", e.home_def_side != "left")
xo = np.where(att_right, e.x, -e.x)                       # + = toward the net the event owner attacks
geo = np.where(xo > 25, "O", np.where(xo < -25, "D", "N"))
rows_f = []
for t in ["faceoff", "shot-on-goal", "missed-shot", "goal", "hit", "giveaway", "takeaway", "blocked-shot"]:
    m = (e.type == t).values
    rows_f.append(dict(event=t, events=int(m.sum()), agree_with_owner_view=float((e.zone.values[m] == geo[m]).mean())))
out += ["## F. Zone codes against coordinates (all seasons)", "",
        "Share of events whose zoneCode matches the zone computed from x and the owner's attacking direction (blue lines at x = +/-25).", "",
        C.md_table(pd.DataFrame(rows_f), "{:.3f}"), ""]
b = ev[(ev.type == "blocked-shot") & (ev.season >= 20232024)]
tb = b.reason.fillna("") == "teammate-blocked"
out += [f"Blocked shots since 2023-24: {len(b):,}; 'teammate-blocked' (shot hit the shooter's own teammate) {100 * tb.mean():.1f}%; "
        f"{100 * (b[tb].zone == 'O').mean():.1f}% of those carry zone O, the shooter's view. Before 2023-24 the reason field is empty.", ""]
C.write("labels.md", "\n".join(out))
