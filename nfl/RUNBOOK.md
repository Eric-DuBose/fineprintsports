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
| `verdict` | one line, ≤ 55 chars ("Chicago's defense won this game.") |
| `turning_title` / `turning_caption` | only if the automatic ones read badly |
| `post` | optional custom post hook (else the deck's first sentence) |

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
