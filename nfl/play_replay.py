"""Deserve to win for NFL recaps: the play replay (v3, Dec 22 2026). One set of numbers for Deserve to win, the modeled
final and The Verdict, so the boxes on a recap cannot disagree.  Paper: docs/whitepapers/nfl-deserve-to-win.md

Every play is worth its house EPA (expected points added), with the luckiest parts evened out:
  * a fumble on a run or pass keeps the yards and pays the league-average price of losing the ball, whoever fell on it;
  * a field goal is worth what a league-average kicker would have got from there;
  * extra points, two-point tries and kneel-downs are worth 0;
  * a kickoff is worth the field position it produced (or the return touchdown) against the league-average kickoff, and the
    team that has to kick off pays for that average on the play before (a touchdown is 7 minus 1.3), as it does after a punt.
Without the luck adjustments these values add up to the real margin.
The margin is home plays minus away plays. A replay deals each team's plays again (with replacement) and adds them up; Deserve
to win is the share of 20,000 replays a team wins. The seed is fixed, so a game always gives the same number.

    python nfl/play_replay.py fit SEASON_FILES...    refits data/play_replay.json (only with a changelog entry)

Finished games keep the number they were posted with: data/deserve_posted_2026.json (possession replay, through Week 15).
"""
import json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
K = json.loads((ROOT / "data/play_replay.json").read_text()) if (ROOT / "data/play_replay.json").exists() else None
POSTED = ROOT / "data/deserve_posted_2026.json"
N, SEED = 20000, 7
ST = ("kickoff", "punt", "field_goal", "extra_point")


def kickoff_end(g):
    """Expected points for the receiving team after each kickoff (7 or -7 when the kick itself was run in). NaN otherwise."""
    out = pd.Series(np.nan, index=g.index)
    ep, pos, half, gid = g.ep_h.values, g.posteam.values, g.game_half.values, g.game_id.values
    nxt, last = np.full(len(g), -1), -1
    for i in range(len(g) - 1, -1, -1):
        nxt[i] = last
        if not np.isnan(ep[i]): last = i
    for i in np.where((g.kickoff_attempt == 1) & g.posteam.notna())[0]:
        r = g.iloc[i]
        if r.touchdown == 1 and isinstance(r.td_team, str): out.iloc[i] = 7.0 if r.td_team == r.posteam else -7.0; continue
        j = nxt[i]
        if j >= 0 and gid[j] == gid[i] and half[j] == half[i]: out.iloc[i] = ep[j] if pos[j] == pos[i] else -ep[j]
    return out


def kick_charge(g, ko, k):
    """What the play before a kickoff pays for handing the ball over, from its own posteam's side. The scorer pays after a
    touchdown or field goal, the team that gave up the points after a safety: whoever kicks off."""
    out = np.zeros(len(g)); has = ko.notna().values
    score = ((g.touchdown == 1) | (g.field_goal_result == "made") | (g.safety == 1)).values & g.posteam.notna().values
    gid, half, pos = g.game_id.values, g.game_half.values, g.posteam.values
    for i in np.where(has)[0]:
        j = i - 1
        while j >= 0 and gid[j] == gid[i] and half[j] == half[i] and not score[j] and not has[j]: j -= 1
        if j >= 0 and gid[j] == gid[i] and half[j] == half[i] and score[j]: out[j] += k if pos[j] == pos[i] else -k
    return pd.Series(out, index=g.index)


def is_try(g): return g.extra_point_result.notna() | (g.two_point_attempt == 1) | (g.extra_point_attempt == 1)
def is_fumble(g): return (g.fumble == 1) & g.play_type.isin(["run", "pass"]) & g.epa_h.notna() & ~is_try(g) & (g.interception != 1)


def values(g, k=None):
    """One row per play that counts: the team that gets the credit (`posteam`), its value `v`, how much of that is evened-out
    luck (`luck`) and `unit` ('ball' or 'st')."""
    k = k or K; g = g.reset_index(drop=True); v = g.epa_h.astype(float)
    ko = kickoff_end(g); v = v.where(ko.isna(), ko - k["kickoff"]); paid = kick_charge(g, ko, k["kickoff"])
    f = is_fumble(g); lost = (g.fumble_lost == 1).astype(float); s = f & (g.sack == 1); r = f & (g.sack != 1)
    v[r] += (lost[r] - k["fumble_lost"]) * k["fumble_cost"]; v[s] += (lost[s] - k["sack_fumble_lost"]) * k["sack_fumble_cost"]
    fg = (g.play_type == "field_goal") & g.fg_xmake.notna() & g.epa_h.notna(); good = (g.field_goal_result == "made").astype(float)
    v[fg] -= (good[fg] - g.fg_xmake[fg]) * k["fg_swing"]
    # an average kicker's make also hands the ball over; a make that ended the half hands over nothing
    # (a miss run back for a touchdown keeps the other team's charge as well)
    was = paid.copy(); late = (good == 1) & (was == 0)
    paid[fg] = np.where(late[fg], 0.0, -k["kickoff"] * g.fg_xmake[fg] + np.where(good[fg] == 1, 0.0, was[fg]))
    raw = g.epa_h.astype(float).where(ko.isna(), ko - k["kickoff"]) + was   # the same accounts, luck left in
    v = v + paid
    out = g.assign(v=v, luck=v - raw, unit=np.where(g.play_type.isin(ST), "st", "ball"))
    return out[out.v.notna() & out.posteam.notna() & ~is_try(g) & (g.qb_kneel != 1)]


def replay(g, k=None, n=N, seed=SEED):
    """g: one game's plays from data/pbp_2026_house.pkl. Returns the margin (home minus away), each team's points with the
    ball and on special teams, the home share of replays won (p) and the replayed points for both teams (h, a)."""
    q = values(g, k); H, A = g.home_team.iloc[0], g.away_team.iloc[0]
    u = {(t, x): float(q.v[(q.posteam == t) & (q.unit == x)].sum()) for t in (H, A) for x in ("ball", "st")}
    st = u[H, "st"] - u[A, "st"]; m = u[H, "ball"] - u[A, "ball"] + st
    rng = np.random.default_rng(seed); dr = {}
    for t in (H, A):
        x = q.v[q.posteam == t].values
        dr[t] = rng.choice(x, (n, len(x))).sum(1) - x.sum()
    tot = max(float(g.home_score.iloc[0]) + float(g.away_score.iloc[0]) + float(q.luck.sum()), 6.0)   # points scored, luck evened out
    d = dr[H] - dr[A] + m
    return dict(home=H, away=A, m=m, st=st, u=u, tot=tot, h=(tot + m) / 2 + dr[H], a=(tot - m) / 2 + dr[A], n=len(q),
                p=float((d > 0).mean() + (d == 0).mean() / 2), sd=float(d.std()))


def posted(gid):
    """What this game was posted with, or None: {'home': share, 'xpts': {...}, 'n_poss': n}. These never change. Weeks 1 to 15
    sit in one file (possession replay); later games carry it in their own post file, written by run.py ("deserve")."""
    old = json.loads(POSTED.read_text()).get(gid) if POSTED.exists() else None
    if old: return old
    f = next((ROOT.parent / "graphics/nfl").glob(f"*/{gid}.json"), None)
    return json.loads(f.read_text()).get("deserve") if f else None


def home_share(g):
    """The number to show for a finished game anywhere outside its own recap (website, season pages)."""
    lk = posted(g.game_id.iloc[0])
    return lk.get("printed", lk["home"]) if lk else replay(g)["p"]


def fit(frames, season=None):
    """League averages on the house EPA scale. frames: scored seasons. kickoff: the newest season's average only, because the
    2024 and 2025 rules moved it from 1.07 to 1.30 points."""
    P = pd.concat(frames, ignore_index=True); f = is_fumble(P)
    fg = P[(P.play_type == "field_goal") & P.fg_xmake.notna() & P.epa_h.notna()]
    X = np.c_[np.ones(len(fg)), (fg.field_goal_result == "made").astype(float), fg.fg_xmake]
    ko = pd.concat([kickoff_end(g) for _, g in (season if season is not None else frames[-1]).groupby("game_id")])
    lost = P.fumble_lost == 1; fum = {}
    for name, m in (("fumble", f & (P.sack != 1)), ("sack_fumble", f & (P.sack == 1))):
        fum[name + "_lost"] = round(float(lost[m].mean()), 3); fum[name + "_cost"] = round(float(P.epa_h[m & ~lost].mean() - P.epa_h[m & lost].mean()), 3)
    return {**fum, "fg_swing": round(float(np.linalg.lstsq(X, fg.epa_h.values, rcond=None)[0][1]), 3), "kickoff": round(float(ko.mean()), 3)}


if __name__ == "__main__" and sys.argv[1:2] == ["fit"]:
    fr = [pd.read_pickle(x) for x in sys.argv[2:]]
    k = fit(fr); k["fit_on"] = "2019 to 2025, house EPA"; k["version"] = "3.0"
    (ROOT / "data/play_replay.json").write_text(json.dumps(k, indent=1) + "\n"); print(k)
