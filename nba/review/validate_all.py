"""Run the whole NBA model review in order and print a one-line summary per model. Read-only for the repo; results
go to /tmp/nba-review/*.json. Takes about 20 minutes (the eight-season rating grid is the slow part).

  python -I nba/review/fetch_history.py      # once: prior seasons from the sportsdataverse-data GitHub releases
  python -I nba/review/fetch_history.py --player-box-only   # player box scores 2022-23 to 2025-26 (upgrades_check)
  python nba/review/validate_all.py          # everything
  python nba/review/validate_all.py --quick  # skip the slow historical grid and tuning (reuses earlier output)
"""
import json, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
TMP = pathlib.Path("/tmp/nba-review")
ORDER = ["ratings_compare", "hist_ratings", "hist_tune", "shared_rating", "upgrades_check", "xfg_check", "ingame_check", "season_sim_check",
         "model_check", "box_checks", "injury_check", "gotn_rarity_check", "audit_checks", "ordering_fix_test", "ingame_prescale", "injury_card_dec8", "ingame_tables", "hca_path", "distance_check", "gamescore_check"]
SLOW = {"hist_ratings", "hist_tune", "upgrades_check"}

if __name__ == "__main__":
    quick = "--quick" in sys.argv
    if not (TMP / "hist" / "games_2026.csv").exists():
        sys.exit("run `python -I nba/review/fetch_history.py` first")
    for name in ORDER:
        if quick and name in SLOW and (TMP / f"{name}.json").exists():
            print(f"skip {name} (quick)"); continue
        t0 = time.time()
        r = subprocess.run([sys.executable, str(HERE / f"{name}.py")], capture_output=True, text=True)
        print(f"{name:20} {'ok' if r.returncode == 0 else 'FAILED'} {time.time() - t0:6.0f}s")
        if r.returncode:
            print(r.stderr[-2000:]); sys.exit(1)
    J = {n: json.loads((TMP / f"{n}.json").read_text()) for n in ORDER}
    rc, ht, sr, up = J["ratings_compare"], J["hist_tune"], J["shared_rating"], J["upgrades_check"]
    s = rc["all_from_oct27"]["scores"]
    same = up["production_same_game_same_day"]["max_abs_difference"]
    print("\nSUMMARY (Brier unless noted; lower is better)")
    print(f"#12 FPR fallback this season {s['FPR fallback (model.py)']['brier']} vs Pythagorean {s['Pythagorean log5']['brier']}, coin .25;"
          f" best Pythag exponent {J['model_check']['pythag']['best_exponent']}")
    print(f"#13/14 shared rating (recap and card since Dec 9) held-out {up['held_out']['shared']['brier']} vs recap before {up['held_out']['recap_today']['brier']}"
          f" and card before {up['held_out']['card_today']['brier']}; this season {up['this_season']['shared']['brier']};"
          f" recap vs card same game max gap {same['recap_vs_card']}, sim vs card {same.get('sim_vs_card', same.get('sim_vs_card_before_injuries'))}")
    inj = up["injuries"]["held_out_2022_23_to_2025_26"]
    print(f"#14 injuries (box-score absences) held-out Brier {inj['without_injuries']['brier']} -> {inj['with_injuries']['brier']}, diff {inj['brier_diff_with_minus_without']}")
    print(f"#15 season sim day-42 wins MAE {J['season_sim_check']['held_out']['day 42']['mae_wins']} coverage {J['season_sim_check']['held_out']['day 42']['p10_p90_coverage']};"
          f" all cuts {up['season_sim']['shared_hl40']['mae_wins']} vs before {up['season_sim']['sim_today']['mae_wins']}")
    ig = J["ingame_check"]
    print(f"#16 in-game WP 2025-26 {ig['2026']['house']['brier']} vs score+time {ig['2026']['score_time_logistic_fit_on_other_season']['brier']}")
    x = J["xfg_check"]
    print(f"#17 xFG log loss 2025-26 {x['2026']['x_house']['logloss']} vs distance band {x['2026']['x_band']['logloss']} vs league {x['2026']['x_league']['logloss']}")
    print(f"#18 Four Factors R2 {J['box_checks']['four_factors_this_season']['r2']}")
    print(f"#19 Game Score max diff vs Hollinger {J['box_checks']['game_score']['max_abs_diff_vs_hollinger']}")
    print(f"#20 rarity KS p (low point, 2026-27 vs 2025-26) {J['gotn_rarity_check']['rarity']['low']['ks_p']}")
    print(f"#21 GOTN Spearman score vs closeness {J['gotn_rarity_check']['gotn']['spearman_score_vs_minus_abs_margin']}")
    print(f"market 2025-26 {ht['market_2025_26']['market_sd12']['brier']} (shared rating on the same games: see hist_tune.json)")
