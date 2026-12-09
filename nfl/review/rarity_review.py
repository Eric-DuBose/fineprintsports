"""Review of model 28: rarity (upsets, comebacks, scorigami) in nfl/recap.py and nfl/build_game_table.py.

    python nfl/review/rarity_review.py [/path/to/538/nfl_games.csv]     # ~2 min; writes /tmp/nfl-review/rarity_review.json

1. Scorigami history. nfl/data/scores_1920_1998.csv (FiveThirtyEight nfl-elo-game) plus nfl/raw/games.csv (nflverse,
   1999 on). Checks: duplicates, AFL coverage, and (if FiveThirtyEight's last nfl_games.csv is given, e.g. extracted
   from the nfl-elo-game git history at commit f7d430b) agreement of the two independent sources on 1999-2020.
2. What recap.py prints for every decided 2026 game: the scorigami line as of the game (games on or before that
   date) and as recap.py computes it (every game in games.csv with a score, later games included), and the
   ordinal suffix it prints.
3. Upset and comeback numbers: recap.py uses house FP-WP for the hero callout ("BIGGEST UPSET", "LOW POINT") and the
   comeback line, but nflverse's vegas_home_wp (game_table.pkl) for the rarity-meter upset line and for the comparison
   distribution of comebacks. Counts how often the two disagree on a graphic.
"""
import json, sys
import numpy as np, pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import games, load, chrono, TMP, NFL  # noqa: E402
import wp_model as W  # noqa: E402


def ordinal_recap(n):
    """recap.py line 889, as written."""
    return f"{n}{'th' if n % 100 not in (1, 2, 3, 21, 22, 23) else {1: 'st', 2: 'nd', 3: 'rd'}[n % 10]}"


def ordinal_right(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def main():
    OUT = {}
    old = pd.read_csv(NFL / "data/scores_1920_1998.csv")
    G = games()
    new = G[G.home_score.notna()]
    OUT["history"] = {"rows_1920_1998": int(len(old)), "seasons": [int(old.season.min()), int(old.season.max())],
                      "duplicate_rows": int(old.duplicated(["date", "home", "away"]).sum()),
                      "afl_1960_69_teams_present": sorted(set(old[(old.season == 1965)].home) - set(old[(old.season == 1959)].home))[:12],
                      "nflverse_first_season": int(new.season.min()), "nflverse_rows_with_score": int(len(new))}
    if len(sys.argv) > 1:
        f = pd.read_csv(sys.argv[1])
        a = f[f.season.between(1999, 2020)].copy(); b = G[G.season.between(1999, 2020) & G.home_score.notna()].copy()
        key = lambda d, h, aw, hs, as_: sorted(zip(d[h].astype(str), d[aw].astype(str)))  # noqa: E731
        sa = sorted(tuple(sorted((int(x.score1), int(x.score2)))) for x in a.itertuples())
        sb = sorted(tuple(sorted((int(x.home_score), int(x.away_score)))) for x in b.itertuples())
        from collections import Counter
        ca, cb = Counter(sa), Counter(sb)
        OUT["cross_check_1999_2020"] = {"games_538": len(sa), "games_nflverse": len(sb),
                                        "score_pairs_differing": int(sum(((ca - cb) + (cb - ca)).values()))}
        # 1920-1998: is the repo file a faithful copy of the source?
        o = f[f.season <= 1998]
        so = Counter(tuple(sorted((int(x.score1), int(x.score2)))) for x in o.itertuples())
        sr = Counter(tuple(sorted((int(x.home_score), int(x.away_score)))) for x in old.itertuples())
        OUT["repo_file_vs_538_1920_1998"] = {"rows_538": int(len(o)), "rows_repo": int(len(old)), "score_pairs_differing": int(sum(((so - sr) + (sr - so)).values()))}
    # all-time unique scores
    allg = pd.concat([old[["season", "date", "home_score", "away_score"]].rename(columns={"date": "gameday"}),
                      new[["season", "gameday", "home_score", "away_score"]]])
    allg["hi"] = allg[["home_score", "away_score"]].max(1).astype(int); allg["lo"] = allg[["home_score", "away_score"]].min(1).astype(int)
    allg["gameday"] = pd.to_datetime(allg.gameday)
    OUT["unique_final_scores_through_2025"] = int(allg[allg.season <= 2025].drop_duplicates(["hi", "lo"]).shape[0])
    OUT["unique_final_scores_through_now"] = int(allg.drop_duplicates(["hi", "lo"]).shape[0])
    first = allg.sort_values("gameday").drop_duplicates(["hi", "lo"])
    OUT["scorigamis_by_season_2016_2026"] = first[first.season >= 2016].season.value_counts().sort_index().astype(int).to_dict()
    # 2026 games: what recap prints
    g26 = G[(G.season == 2026) & G.home_score.notna()]
    rows = []
    for x in g26.itertuples():
        hi, lo = max(x.home_score, x.away_score), min(x.home_score, x.away_score)
        same = allg[(allg.hi == hi) & (allg.lo == lo)]
        n_recap = len(same)                                           # recap.py: every game in the file
        n_asof = int((same.gameday <= pd.Timestamp(x.gameday)).sum())  # as of the game
        rows.append({"game_id": x.game_id, "score": f"{int(hi)}-{int(lo)}", "n_recap": n_recap, "n_asof": n_asof,
                     "printed": ordinal_recap(n_recap) if n_recap > 1 else "SCORIGAMI", "right": ordinal_right(n_asof) if n_asof > 1 else "SCORIGAMI"})
    R = pd.DataFrame(rows)
    OUT["scorigami_2026"] = {"games": int(len(R)), "scorigamis": R[R.n_asof <= 1][["game_id", "score"]].values.tolist(),
                             "suffix_wrong_today": int((R.n_recap > 1).sum() and sum(ordinal_recap(n) != ordinal_right(n) for n in R.n_recap if n > 1)),
                             "examples_suffix_wrong": [f"{s} -> {ordinal_recap(n)}" for s, n in zip(R.score, R.n_recap) if n > 1 and ordinal_recap(n) != ordinal_right(n)][:8],
                             "count_differs_if_rerendered_now": int((R.n_recap != R.n_asof).sum())}
    tot = [n for n in range(2, 400)]
    OUT["suffix_wrong_share_of_counts_2_399"] = float(np.mean([ordinal_recap(n) != ordinal_right(n) for n in tot]))
    print(json.dumps(OUT, indent=0, default=str)[:3000])

    # ---- upsets and comebacks: house FP-WP vs nflverse vegas WP on the same graphic
    p = chrono(load(2026)); W.apply(p)
    GT = pd.read_pickle(NFL / "data/game_table.pkl").set_index("game_id")
    comp = []
    for gid, g in p.groupby("game_id"):
        if gid not in GT.index: continue
        x = g[g.home_wp_h.notna()]
        hs, as_ = g.home_score.iloc[0], g.away_score.iloc[0]
        ww = x.home_wp_h.values if hs > as_ else 1 - x.home_wp_h.values
        gw = x[x.play_type.notna()]
        wwg = gw.home_wp_h.values if hs > as_ else 1 - gw.home_wp_h.values
        r = GT.loc[gid]
        low_house = float(wwg[1:].min()) if len(wwg) > 1 else float(wwg[0])
        comp.append({"game_id": gid, "pre_house": float(ww[0]), "pre_nflverse": float(r.winner_pre), "low_house": low_house,
                     "low_nflverse": float(r.winner_low_ingame),
                     "share_low_vs_nflverse_dist": float((GT.winner_low_ingame.values <= low_house + 1e-12).mean()),
                     "share_low_vs_own_dist": np.nan})
    C = pd.DataFrame(comp)
    C["both_upset_lines"] = (C.pre_house < .45) & (C.pre_nflverse < .5)
    C["pre_pct_differs"] = (C.pre_house * 100).round() != (C.pre_nflverse * 100).round()
    OUT["upset_two_numbers"] = {"games": int(len(C)), "pre_mean_abs_gap": float((C.pre_house - C.pre_nflverse).abs().mean()),
                                "pre_max_abs_gap": float((C.pre_house - C.pre_nflverse).abs().max()),
                                "graphics_with_both_upset_lines": int(C.both_upset_lines.sum()),
                                "of_which_printed_pct_differs": int((C.both_upset_lines & C.pre_pct_differs).sum()),
                                "examples": C[C.both_upset_lines & C.pre_pct_differs][["game_id", "pre_house", "pre_nflverse"]].round(3).head(6).values.tolist()}
    C["comeback_line"] = C.low_house < C.pre_nflverse - .05
    OUT["comeback_mixed_scales"] = {"games_with_comeback_line": int(C.comeback_line.sum()), "low_mean_abs_gap_house_vs_nflverse": float((C.low_house - C.low_nflverse).abs().mean()),
                                    "share_computed_mean": float(C[C.comeback_line].share_low_vs_nflverse_dist.mean())}
    print(json.dumps({k: OUT[k] for k in ("upset_two_numbers", "comeback_mixed_scales")}, indent=0, default=str))
    json.dump(OUT, open(TMP / "rarity_review.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
