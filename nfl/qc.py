"""Model quality control for NFL recaps. recap.py calls run() after building a game; the result goes into
raw/facts/<game_id>.json under "qc", and live.py holds the post (status "held: model QC ...") if any check FAILS.
Warnings are logged but do not block.  Methods: methods/nfl-recap-qc.md

Every check is something that would be embarrassing in public, e.g. a Player of the Game from the losing side or
with negative EPA (Week 13, CeeDee Lamb).
"""
import pathlib, sys
import numpy as np, pandas as pd
sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "social"))
import claims   # noqa: E402


def run(*, GID, WIN, LOSE, HOME, AWAY, HS, AS, g, gp, PLY, potg_id, kp, dr_labels, DW, DTI, box, wp_series, final_home_wp,
        edge=None, modeled=None, words="", fumbled=()):
    fails, warns = [], []
    F = fails.append; W = warns.append

    # 0. claims: what the page says, against the game (social/claims.py)
    if HS != AS:
        lead = (g.total_home_score - g.total_away_score) * (1 if WIN == HOME else -1)
        fails += claims.never_trailed(words, lead.dropna().tolist())
    fails += claims.fumbles(fumbled)

    # 1. score: header score = play-by-play running score at the end
    last = g.dropna(subset=["total_home_score"]).iloc[-1]
    if (int(last.total_home_score), int(last.total_away_score)) != (HS, AS):
        F(f"score mismatch: header {AWAY} {AS}-{HOME} {HS}, play-by-play {int(last.total_away_score)}-{int(last.total_home_score)}")
    
    # 2. Player of the Game
    p = PLY.loc[potg_id]
    if HS != AS and p.team != WIN: F(f"Player of the Game {p['name']} is on the losing team")
    if p.epa <= 0: F(f"Player of the Game {p['name']} has EPA {p.epa:+.1f} (must be positive)")
    if p.wpa <= 0: F(f"Player of the Game {p['name']} has win prob added {p.wpa*100:+.0f}% (must be positive)")
    if not isinstance(p["name"], str) or not p["name"].strip(): F("Player of the Game has no name (roster lookup failed)")

    # 3a. house EPA vs. the industry model (nflverse EPA) for every passer / rusher / receiver: a big disagreement means
    #     a model or data error (e.g. plays out of order), not an opinion. FAIL.
    P_ = gp[gp.epa.notna()]
    for col in ("passer_player_id", "rusher_player_id", "receiver_player_id"):
        for pid, x in P_[P_[col].notna()].groupby(col):
            h, n = x.epa_h.sum(), x.epa.sum(); d = abs(h - n)
            if (d > 6 and d > .5 * max(abs(h), abs(n))) or (np.sign(h) != np.sign(n) and abs(h) > 3 and abs(n) > 3):
                nm = PLY.loc[pid, "name"] if pid in PLY.index else pid
                F(f"{nm}: house EPA {h:+.1f} vs. nflverse {n:+.1f} on the same plays ({col.split('_')[0]})")
    # 3b. EPA signs vs. the box score. Negative EPA on a big line is real when a fumble or interception explains it,
    #     and the stat line then shows it; otherwise WARN so a person can look.
    for pid, r in PLY[PLY.side == "O"].iterrows():
        b = box(pid)
        rec = b.get("rec"); ru = b.get("rush")
        epa_o = r.epa - r.get("st_epa", 0)
        lost = int(b.get("fum", 0))
        if rec and rec[2] >= 80 and rec[3] >= 1 and epa_o < 0 and not lost:
            W(f"{r['name']}: {rec[0]} rec, {rec[2]} yds, {rec[3]} TD but EPA {epa_o:+.1f}")
        if ru and ru[1] >= 100 and ru[2] >= 1 and epa_o < -3 and not lost:
            W(f"{r['name']}: {ru[0]} carries, {ru[1]} yds, {ru[2]} TD but EPA {epa_o:+.1f}")
        if abs(epa_o) > 40: F(f"{r['name']}: EPA {epa_o:+.1f} is outside any plausible range")

    # 4. team EPA in a plausible range
    for t in (WIN, LOSE):
        tot = gp[gp.posteam == t].epa_h.sum()
        if abs(tot) > 60: F(f"{t} team EPA {tot:+.1f} is outside any plausible range")

    # 5. win probability: in [0, 1], ends at the result, runs to the end of the game, finite everywhere
    w = np.array([v for _, v in wp_series], float)
    if not np.isfinite(w).all() or (w < 0).any() or (w > 1).any(): F("win probability outside 0-100%")
    want = 1.0 if HS > AS else 0.0 if HS < AS else .5
    if abs(final_home_wp - want) > 1e-6: F("win probability chart does not end at the final result")
    # recap.py appends the final result to the chart, so the line above cannot catch a feed that stops early: the last
    # modeled snap must come in the last two minutes of regulation, or in overtime (2026: every game within 47 seconds)
    wm = g[g.home_wp_h.notna()]
    lastm = wm.iloc[-1] if len(wm) else None
    if lastm is None: F("no win-probability states for this game")
    elif lastm.qtr <= 4 and lastm.game_seconds_remaining > 120:
        F(f"win probability stops with {lastm.game_seconds_remaining:.0f}s left in regulation (play-by-play cut off?)")
    if len(w) < 60: F(f"only {len(w)} win-probability points (play-by-play incomplete?)")

    # 6. key swing plays: 3 to 5, each with a real description, none a kneel
    if not 3 <= len(kp) <= 5: F(f"{len(kp)} key plays in the swing list (need 3 to 5)")
    if (kp.qb_kneel == 1).any(): F("a kneel-down is listed as a key play")
    if kp.wa.abs().max() < .02: W("no play moved win probability by 2 points")

    # 7. drive strip: every possession labeled
    if any(l in ("?", "", None) for l in dr_labels): F("a possession in the drive strip has no outcome label")

    # 8. deserve to win
    if not 0 <= DW <= 1: F(f"deserve-to-win {DW} outside 0-1")
    if DTI.get("n_poss", 0) < 12: F(f"only {DTI.get('n_poss', 0)} possessions found for deserve-to-win")
    # 8b. the boxes must agree: Deserve to win, The Verdict and the modeled final come from one replay (Eric, Dec 22 2026:
    #     a page that names two different "better" teams should never get past review). A near coin flip is allowed to split
    #     by simulation noise only: under 0.3 points.
    if edge is not None and (DW > .5) != (edge > 0) and abs(edge) > .3:
        F(f"Deserve to win ({DW*100:.0f}% for the winner) and The Verdict ({edge:+.1f} points) name different teams")
    if modeled and (modeled["home"] > modeled["away"]) != ((DW > .5) == (WIN == HOME)) and abs(DW - .5) > .005:
        F(f"modeled final {AWAY} {modeled['away']}, {HOME} {modeled['home']} does not match Deserve to win {DW*100:.0f}%")
    if DW < .05 and HS != AS: W(f"winner deserve-to-win only {DW*100:.0f}% (check, but it can be real)")

    return {"pass": not fails, "fails": fails, "warns": warns}


# Eric, Dec 22 2026: one text scale on the whole page. 14 notes, 17 names and values, 22 callouts, 34 hero numbers, 44 title;
# the masthead has its own sizes.
SCALE = (14, 17, 22, 34, 44)


def page(res, *, clip, sizes, overlap):
    """Checks on the rendered page, added to run()'s result: no cut-off text, nothing over the footer, nothing under 14."""
    if clip: res["fails"].append(f"text cut off on the page: {'; '.join(clip[:3])}")
    if overlap > 0: res["fails"].append(f"the page runs {overlap:.0f}px into the footer")
    small = [x for x in sizes if x < SCALE[0] - .3]
    if small: res["fails"].append(f"text smaller than {SCALE[0]}: {small}")
    res["pass"] = not res["fails"]
    return res
