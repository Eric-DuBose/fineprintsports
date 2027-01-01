# NFL desk runbook

Run after each NFL window goes final (Thu night, Sun ~4:30 PM / ~8:15 PM / ~11:45 PM ET, Mon night).
The goal: a drafted, story-written recap for every newly final game, sent to Eric for approval. **Never post.**

## 1. Draft the graphics
```
git pull origin main
pip install -r nfl/requirements.txt --break-system-packages   # first run only
python nfl/run.py            # refreshes nflverse data, drafts every new final from the last 4 days
```
`run.py` prints one line per game (`overlap px` must be ≤ -6) and the caption files it wrote.
If nflverse hasn't published a game yet, it simply isn't drafted; the next run picks it up.

## 2. Write the story copy (one file per game)
Read `nfl/raw/facts/<game_id>.json` (score, upset rank, turning plays, matchup rows, unit winners,
player of the game) and write `nfl/stories/<game_id>.json` with:

| key | what |
|---|---|
| `kicker` | ≤ 45 chars, ALL CAPS on the page. A statement by default; a question only when the game really poses one |
| `deck` | 2 sentences, ≤ 230 chars, real numbers. First sentence also becomes the post hook |
| `turning_title` / `turning_caption` | only if the automatic ones read badly |
| `post` | optional custom post hook (else the deck's first sentence) |

The Verdict line and the three units are computed from the same values as Deserve to win (nfl/play_replay.py) and cannot be
written by hand (Eric, Dec 22 2026: one model, no boxes that disagree).

House style: neutral (no team's side), plain words, numbers over adjectives, no "phases" (say units),
spell out what a stat means the first time. Then re-render: `python nfl/run.py --game <id> --force --no-download`.

## 3. Check every graphic
Open each PNG (Read tool). Check: nothing overlaps or is cut off, no empty gaps, colors of the two
teams are clearly different, labels readable. Fix copy length rather than shrinking type.

## 4. Commit and send for approval
```
git add nfl/stories graphics/nfl && git commit -m "NFL drafts <date>" && git push origin main
```
Send every new PNG to Eric with SendUserFile (status: proactive) and one line each: score + hook.
Then tell him: **approve = GitHub → Actions → "Post graphics" → Run workflow → kind `nfl`, date `<gameday>`**
(game blank posts every draft that day; posting stays a dry run until the repo variable POST_MODE is `live`).

## 5. Release approved recaps, spaced out
Claude can't run workflows from its sandbox, so a release is a file: merging a PR that adds
`graphics/nfl/release/<game_id>.json` containing `{"date": "<gameday>"}` posts that one game to X and Bluesky.
Add one file per PR, 15 to 20 minutes apart, then check `graphics/posted/nfl-<game_id>.json` for the post links.

## 6. Fully automatic from Week 14
`.github/workflows/nfl-live.yml` runs every 10 minutes in game windows: it finds games that kicked off 2h40m+ ago
with no recap, builds their play-by-play from the NFL feed (`nfl/build_pbp.R`, nflfastR), drafts the recap, has
Claude write the copy (`nfl/write_story.py`, secret `ANTHROPIC_API_KEY`; without it the automatic copy is used),
checks it (`nfl/live.py`), commits it, and posts the oldest unposted one per run. A recap that fails a check gets
status `held: <why>` in its caption file and is not posted; fix it and set status to `auto` to release it.
Weeks before `AUTO_FROM_WEEK` in `nfl/live.py` are never auto-posted.
A game with no pregame spread in the feed or in `games.csv` gets no win probability (it is never scored as a pick'em):
`recap.py` stops with `HOLD: ...`, nothing is drafted, the run log shows `<game_id>: HELD, ...`, and the other games
go ahead. The next run tries again, so the recap builds once the line is in the schedule file.

## Model validation (standing)

`python nfl/validate.py` re-checks the recap models and writes `nfl/VALIDATION.md`:
house win probability (FP-WP) and deserve-to-win against held-out seasons, then every decided game of the
season through recap.py with `NO_RENDER=1` and the QC gate (qc.py). Gates: FP-WP Brier within 0.005 of
nflverse, AUC >= 0.83, calibration within 0.08; deserve-to-win replay spread 0.85 to 1.15 and rest-of-season error within 0.05 of the score;
at least 98% of games pass QC. It exits 1 on any failed gate. Run it weekly (Tuesday) and before merging
a change to any NFL model file; use `--retrain` after a model change. A game that fails QC live is held
from posting automatically (live.py, post.py). The run leaves no tracked file changed except `nfl/VALIDATION.md`
(it puts `nfl/data/game_table.pkl` back when it ends).

## When a post is held by the input check (nfl/input_check.py)
Before each weekly, odds, clinching and single-game post, every score, site and listed quarterback is compared with ESPN. Any
difference, or ESPN being unreachable, stops the run before anything is drawn.
- **ASK a quarterback:** look up who starts, then add a row to `nfl/data/qb_starters.csv` with the source. If the schedule file is right,
  put its name in both `qb_name` and `file_had`, with its own id. The next scheduled run posts.
- **WRONG a score or site:** nflverse or ESPN has it wrong. Check NFL.com. Never post around it.
