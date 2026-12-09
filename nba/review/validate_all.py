"""Run the whole NBA model review in order and print a one-line summary per model. Read-only for the repo; results
go to /tmp/nba-review/*.json. Takes about 20 minutes (the eight-season rating grid is the slow part).

  python -I nba/review/fetch_history.py      # once: prior seasons from the sportsdataverse-data GitHub releases
  python nba/review/validate_all.py          # everything
  python nba/review/validate_all.py --quick  # skip the slow historical grid and tuning (reuses earlier output)
"""
import json, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
TMP = pathlib.Path("/tmp/nba-review")
ORDER = ["ratings_compare", "hist_ratings", "hist_tune", "shared_rating", "xfg_check", "ingame_check", "season_sim_check",
         "model_check", "box_checks", "injury_check", "gotn_rarity_check", "audit_checks", "ordering_fix_test", "ingame_prescale", "injury_card_dec8", "ingame_tables", "hca_path", "distance_check", "gamescore_check"]
SLOW = {"hist_ratings", "hist_tune"}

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
    rc, ht, sr = J["ratings_compare"], J["hist_tune"], J["shared_rating"]
    s = rc["all_from_oct27"]["scores"]
    print("\nSUMMARY (Brier unless noted; lower is better)")
    print(f"#12 FPR fallback this season {s['FPR fallback (model.py)']['brier']} vs Pythagorean {s['Pythagorean log5']['brier']}, coin .25;"
          f" best Pythag exponent {J['model_check']['pythag']['best_exponent']}")
    print(f"#13 recap power this season {s['recap (power)']['brier']}; held-out {sr['held_out_2022_23_to_2025_26']['recap as published (power, sd 13.3)']['brier']}")
    print(f"#14 card predict this season {s['card (predict)']['brier']}; held-out (no shot data) {sr['held_out_2022_23_to_2025_26']['card as published, no shot data (predict, sd 13.5)']['brier']}")
    print(f"#15 season sim day-42 wins MAE {J['season_sim_check']['held_out']['day 42']['mae_wins']} coverage {J['season_sim_check']['held_out']['day 42']['p10_p90_coverage']}")
    ig = J["ingame_check"]
    print(f"#16 in-game WP 2025-26 {ig['2026']['house']['brier']} vs score+time {ig['2026']['score_time_logistic_fit_on_other_season']['brier']}")
    x = J["xfg_check"]
    print(f"#17 xFG log loss 2025-26 {x['2026']['x_house']['logloss']} vs distance band {x['2026']['x_band']['logloss']} vs league {x['2026']['x_league']['logloss']}")
    print(f"#18 Four Factors R2 {J['box_checks']['four_factors_this_season']['r2']}")
    print(f"#19 Game Score max diff vs Hollinger {J['box_checks']['game_score']['max_abs_diff_vs_hollinger']}")
    print(f"#20 rarity KS p (low point, 2026-27 vs 2025-26) {J['gotn_rarity_check']['rarity']['low']['ks_p']}")
    print(f"#21 GOTN Spearman score vs closeness {J['gotn_rarity_check']['gotn']['spearman_score_vs_minus_abs_margin']}")
    print(f"shared rating held-out {sr['held_out_2022_23_to_2025_26']['shared']['brier']}; market 2025-26 {ht['market_2025_26']['market_sd12']['brier']}")
