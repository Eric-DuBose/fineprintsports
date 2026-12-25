# NHL shadow test: player on-ice ratings (pre-registered Dec 25 2026)

Question: does adding player on-ice ratings to the posted pregame model (v3) lower log loss on games it has never seen?
Nothing here is posted. A switch needs Eric's yes, after the Statistician and Model Reviewer.

- Log: `data/models/nhl_pregame_rapm_shadow.csv`, one row per game, written the morning of the game and never rewritten.
  All three numbers come from the same run and the same inputs, so they are a paired comparison.
- `p_v3` posted model. `p_player` v3 plus the rating gap. `p_combo` (primary challenger, chosen on 2022-25 only) swaps
  the lineup input for the rating, roster level (`lu_lvl_gap`) and lineup shooting talent.
- Frozen: ridge 3000 seconds, season weight 0.6, new-player prior -0.1, weekly refit (`player_ratings.py`). No tuning
  during the test. Past seasons are stored in `data/base.npz` and `data/history.csv`.
- Backtest before the test (log loss, v3 / combo): 2022-23 .6517/.6517, 2023-24 .6538/.6509, 2024-25 .6635/.6622,
  2025-26 .6808/.6799, 2026-27 to Dec 22 .6572/.6558; all .6619/.6606. Every 95% interval includes zero, so it does
  not pass the ship rule. About 20 other inputs were tried on the same games, so treat the backtest gain as optimistic.
- Reading it: compare on rows with `games_without_shifts` = 0 (flag other rows). A gain near .001 cannot be proven in
  one season; the log is a check that it does not get worse, plus direction.

Grade it: `python3 nhl/shadow/grade.py`. Workflow: `.github/workflows/nhl-shadow.yml` (6:15 AM ET). Data: NHL.
