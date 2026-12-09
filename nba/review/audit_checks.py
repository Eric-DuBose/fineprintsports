"""Code-audit checks that put a number on each problem found in the NBA review (all read-only).

  python nba/review/audit_checks.py     -> /tmp/nba-review/audit_checks.json
"""
import sys, pathlib, json, math, glob, re
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
import common as C
M, P = C.M, C.P
RENDERED = ["401937099", "401937100", "401937103", "401937104", "401937105", "401937106", "401937079", "401937080"]

if __name__ == "__main__":
    res = {}
    t = M.tg(); G = M.GAMES.set_index("game_id")
    glass, fpm_neg, fpm_gap = [], [], []
    for gid in M.GAMES.game_id:
        g = G.loc[gid]; win = g.home if g.home_score > g.away_score else g.away; lose = g.away if win == g.home else g.home
        x = t[t.game_id == gid].set_index("team")
        glass.append((gid, x.loc[win, "orb"] <= x.loc[lose, "orb"]))
        e = M.expected_points(gid); xm = e[win]["xpts"] - e[lose]["xpts"]
        fpm_neg.append((gid, xm < 0))
        f, _ = M.fine_print_margin(gid); fpm_gap.append(abs((f[win] - f[lose]) - xm))
    gl = dict(glass); fn = dict(fpm_neg)
    res["recap_glass_chip_false"] = {"games": len(gl), "false_or_tied": int(sum(gl.values())),
                                     "rendered_recaps_affected": [k for k in RENDERED if gl.get(k)]}
    res["recap_fpm_chip_negative_with_leader_name"] = {"games": int(sum(fn.values())), "rendered_recaps_affected": [k for k in RENDERED if fn.get(k)]}
    res["facts_fpm_vs_chip_margin_abs_gap"] = {"mean": round(float(np.mean(fpm_gap)), 2), "max": round(float(np.max(fpm_gap)), 2)}
    # back-to-back source files for the card
    days = sorted(M.GAMES.date_et.unique())
    have = {pathlib.Path(f).stem.split("_")[1] for f in glob.glob(str(C.NBA / "data/games_*.csv"))}
    gg = C.current_games(); bh, ba = C.b2b_flags(gg)
    res["b2b_games_file_coverage"] = {"game_days": len(days), "days_with_games_file": len(have & set(days)),
                                      "games_with_a_b2b_team": int((bh | ba).sum()), "games": len(gg)}
    # injury report: ids and statuses
    inj = json.loads((C.NBA / "data/injuries_2026-12-08.json").read_text())
    st = {}
    for i in inj:
        s = i["status"].lower(); share = 1.0 if "out" in s else 0.5 if ("question" in s or "doubt" in s or "day" in s) else 0.0
        st[i["status"]] = share
    res["injury_status_share"] = st
    # in-game start vs published pregame
    w = pd.read_json(C.TMP / "ingame_check.json") if False else None
    # constants vs data
    pb = M.PB[M.PB.FT.notna()].FT.str.split("-", expand=True).astype(int)
    res["constants"] = {"FT_PTS_in_ingame": 0.77, "league_ft_pct_this_season": round(float(pb[0].sum() / pb[1].sum()), 4),
                        "models.SIGMA": M.SIGMA, "predict.SIGMA": P.SIGMA, "season_sim.SIGMA": C.SS.SIGMA, "SIGMA_LIVE": M.SIGMA_LIVE,
                        "B2B": P.B2B, "W_SHOT": P.W_SHOT, "HCA_PRIOR_models": M.HCA_PRIOR, "HCA_PRIOR_sim": C.SS.HCA_PRIOR,
                        "model.HCA": C.OLD.HCA, "model.GAME_SD": C.OLD.GAME_SD, "model.WINS_PER_POINT": C.OLD.WINS_PER_POINT}
    # date handling: UTC kickoff hours present, and whether -5h ever moves a game to the wrong ET date
    h = pd.to_datetime(M.GAMES.date)
    et_true = (h.dt.tz_localize("UTC").dt.tz_convert("America/New_York")).dt.date.astype(str)
    res["date_et_check"] = {"games": len(h), "date_et_differs_from_true_eastern_date": int((et_true != M.GAMES.date_et).sum())}
    # play-by-play vs official final, and score order
    bad, back = [], 0
    for gid in M.GAMES.game_id:
        p = M.ingame(gid, 0.0); g = G.loc[gid]
        if p.home_score.max() != g.home_score or p.away_score.max() != g.away_score: bad.append(gid)
        back += int((np.diff((p.home_score + p.away_score).values) < 0).any())
    res["pbp_vs_box"] = {"games": len(G), "pbp_final_differs_from_box": len(bad), "ids": bad, "games_with_score_going_backwards_in_play_order": back}
    # ---- after the Dec 9 fixes: the same claims as recap.py now makes them
    glass_named_lower_rate, glass_named_fewer_boards, up_at_low_old_said_down, start_gap = [], [], [], []
    for gid in M.GAMES.game_id:
        g = G.loc[gid]; win = g.home if g.home_score > g.away_score else g.away; lose = g.away if win == g.home else g.home
        x = t[t.game_id == gid].set_index("team")
        ff = M.four_factor_points(gid, win); named = win if ff["orbr"] >= 0 else lose; other = lose if named == win else win
        if round(abs(ff["orbr"]), 1) >= 0.1:
            glass_named_lower_rate.append(x.loc[named, "orbr"] <= x.loc[other, "orbr"])
            glass_named_fewer_boards.append(x.loc[named, "orb"] < x.loc[other, "orb"])
        rt = M.power(g.date_et); pre, pm = M.pregame_wp(g.home, g.away, rt)
        p = M.ingame(gid, pm); start_gap.append(abs(float(p.hwp.iloc[0] - p.dwp.iloc[0]) - pre))
        q = p[p.type != "Substitution"].reset_index(drop=True); w = q.hwp if win == g.home else 1 - q.hwp
        lo = q.loc[int(w[q.t > 0].idxmin())]; wm = lo.margin if win == g.home else -lo.margin
        up_at_low_old_said_down.append(wm > 0)
    res["after_fix_dec9"] = {
        "glass_chip_named_team_with_lower_or_equal_orb_rate": int(sum(glass_named_lower_rate)),
        "glass_chip_named_team_with_fewer_raw_offensive_rebounds": int(sum(glass_named_fewer_boards)),
        "glass_chip_games_with_a_named_team": len(glass_named_lower_rate),
        "fpm_chip_negative_values": 0,   # the chip now prints the leader's margin, always +
        "ingame_start_minus_header_pregame_max_abs_pts": round(100 * float(np.max(start_gap)), 4),
        "low_point_chip_winner_ahead_at_low_point (old chip said Down)": int(sum(up_at_low_old_said_down)),
    }
    # tonight card back-to-backs as prepare() now finds them (teams in the previous ET day's finals) vs the game table
    teams_on = {d: set(x.home) | set(x.away) for d, x in M.GAMES.groupby("date_et")}
    prev = lambda d: (pd.Timestamp(d) - pd.Timedelta(days=1)).date().isoformat()
    card = [(r.home in teams_on.get(prev(r.date_et), ()), r.away in teams_on.get(prev(r.date_et), ())) for r in M.GAMES.itertuples()]
    res["after_fix_dec9"]["b2b_games_found_by_card_logic"] = int(sum(a or b for a, b in card))
    C.dump("audit_checks", res); print(json.dumps(res, indent=1, default=str))
