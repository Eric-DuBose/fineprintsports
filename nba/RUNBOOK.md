# NBA desk runbook (prototype, draft-and-approve, nothing posts)

1. **Data.** GitHub Actions > "NBA data" > Run workflow. It pulls every final from ESPN's public API
   (cdn.nba.com refuses GitHub's runners), runs `nba/parse.py`, and commits the season tables in `nba/data/`
   to the branch it ran on. Pull that branch before rendering.
2. **Validate.** `python nba/models.py` must print "every box score matches its final", then the walk-forward
   pregame accuracy, in-game calibration and the current power ratings.
3. **Copy.** Write `nba/stories/<game_id>.json` (kicker, deck, verdict, post) from `nba/raw/facts/<game_id>.json`.
   Neutral voice, real numbers, no puns. Same rules as the NFL runbook.
4. **Render.** `python nba/recap.py <game_id>` writes `graphics/nba/<date>/NBA Recap AWAY at HOME.png`.
   "overlap px" must be ≤ −4 (negative = space above the footer). Open the PNG and check it.
5. **Approve.** Send to Eric in the Claude chat. Nothing posts until Eric approves a schedule.

Needs: Python 3 with pandas and numpy, Node with Playwright (for the screenshot), fonts Lora and Inter.
See `CONTENT.md` for the formats and `RESEARCH.md` for why.
