# Daily NHL graphics — runbook

Run every morning (ET). Deliver both PNGs to the chat with SendUserFile (status: proactive) and a short summary.
Design rules: DESIGN.md (Press Box). Work in /home/claude/nhl321. Today = D, yesterday = D-1.

## 0. Workspace
The repo of record is GitHub `Eric-DuBose/fineprintsports` (renamed from nhlnewspaper; the old URL redirects). If /home/claude/nhl321 is missing (the cloud workspace
was reset), attach the repo (add_repo, push access), clone it to /home/claude/nhlnewspaper, and
`ln -s /home/claude/nhlnewspaper /home/claude/nhl321`. Always `git pull --rebase origin main` before starting.

## 1. Last night's results → morning recap
1. Results and standings come from the NHL's own feed (Eric, Dec 22 2026). The "NHL daily data" workflow (4:30 AM ET)
   commits `data/games_D-1.csv` and `data/standings_D-1.csv` after checking all 32 teams against the NHL's standings.
   Never use Hockey-Reference. If there were no games on D-1, skip the recap (standings unchanged) and say so.
2. If either file is missing, run `python3 nhl_feed.py day D-1`. If that stops with an error, run the workflow again
   (Actions > NHL daily data), pull, and retry. Do not type results in by hand.
3. `python3 build.py --csv data/standings_D-1.csv --through D-1 --out out/nhl_321_D.png` (no `--games`: the file already
   includes last night).
   If `graphics/nhl/special/D.json` exists, Eric approved a one-off post for that day (Dec 25 2026: Christmas wishes). It goes
   out in the standings slot and social/post.py leaves the standings graphic out, so skip steps 3 to 5.
4. `python3 history.py` — must print "Validated". If it fails, STOP and report; do not post.
5. Read the PNG; check ★ flags and layout.

## 2. Tonight's preview (skip if no games on D)
1. Games on D from the scores feed: away, home, ET start, home win %.
2. TV: NHL.com "nationally televised games for week of …" (US national). Anything else → ESPN+.
3. `python3 scenarios.py data/standings_D-1.csv AWAY@HOME ...` (exhaustive). Check flips with an
   exhaustive per-conference run; a ★ 3-2-1 line appears only where a flip is possible, with its exact condition.
4. Streaks/form from data/history (games.csv); milestones only from sourced previews (NHL On Tap, team sites).
5. Edit the config block in tonight.py (dates, SNAP, HEADLINE, GOTN, GAMES, STATS, BUZZ, and STARTERS only to override a
   published starter; goalies come from ESPN's expected starters in nhl/game/data/news/news_D.json, pulled 8:10 AM ET, and a team
   without one prints "Not announced") and render
   `out/tonight_D.png`. The page writes a callout for both teams, the season series and the goalies itself (tonight_notes.py),
   and prints one line from the config: the first outcome bullet that isn't "Either result". Keep filling in WATCH, NOTE and ★;
   gotn.py and the log read them. HEADLINE says how many games, so no STATS number repeats that. Rendering takes about a minute.
   Every claim must match the scenario output or a source.
6. Read the PNG; fix overlaps; verify every IF/WATCH line against scenarios output.
7. Game of the Night: `cp out/scenarios.json data/scenarios/D.json`, then `python3 gotn.py` and set GOTN to
   the top score (formula in GOTN.md: quality, stakes, cross-conference, closeness, narrative, TV).
   Override only if the top two are within 3 points or something the formula can't see matters; note why in the log.

## Framing playoff spots (Eric's rule: preview cards, captions, summaries)
Playoff spots aren't earned early in the season. Track position daily, but frame it as positioning,
and scale the language with the calendar:
- **Oct–Dec:** "playoff position", "holds a wild-card spot for now", "would be in if the season ended today".
  Never "takes/loses the spot" as if it's decided.
- **Jan–Feb:** "the race": gaps, games in hand, who's gaining.
- **Mar–Apr:** full stakes: "the last spot", magic numbers, clinch and elimination.

**Checks that stop the build or the post (Dec 29 2026).** tonight.py stops when a game in GAMES is not on the schedule file or has
home and away backwards, when the win-chance model cannot run (no quiet swap to the older model; `ALLOW_V2 = True` only on purpose),
and when ESPN's starting goalies could not be read. STARTERS is for overrides only. At 4:30 PM the posting job redraws the page from
`configs/tonight_D.py` with the goalies published at that moment (`scripts/rebuild_tonight.py`), then the league check and the Editor
in Chief sign-off run (social/README.md). A held post names the line that disagrees with the league: fix that line and push.

## 3. Daily log
`cp tonight.py configs/tonight_D.py` (archive the night's config), then
`python3 daylog.py D configs/tonight_D.py` (or `python3 daylog.py D` when there are no games) → logs/D.md.

## 4. Captions, archive & deliver
1. Copy the PNGs to graphics/standings/ and graphics/tonight/.
2. `python3 captions.py D configs/tonight_D.py` (or `python3 captions.py D` with no games) → graphics/captions/D.json
   (alt text, a headline and a plain fallback story). Then write each "text" in the house voice. The caption rules
   for every sport are in social/story_rules.py; the Copy Editor (social/copyedit.py) reads every caption with the
   graphic before it posts and rewrites anything confusing, so write for a casual fan scrolling X:
   - Line 1 is the headline, kept from captions.py ("NHL standings through Dec 7" / "NHL tonight: 9 games, Tuesday Dec 8").
   - **Morning story:** one or two short sentences with today's own hook, the one surprising true thing from last night
     with the real numbers (priority: playoff position change, late comeback/OT drama, upset where the winner's pregame
     win prob was <35%, streak hitting 5+, shutout or milestone). Then the 3-2-1 beat in plain words:
     "Count a regulation win as 3 points and the Rangers would be in, the Islanders out." (never "Under 3-2-1:").
   - **Evening story:** Game of the Night with why it matters and its time, then what's at stake tonight.
   - No jargon ("expected goals", "xG", "unblocked shot attempts"), no puns, no twist that needs a second read,
     no exclamation points. Playoff language follows "Framing playoff spots" above.
   - Sign-off line `Today's Fine Print ⬇️` (evening: `Tonight's`), then `#FinePrintSports #NHL` + the official tag
     of every team named (TEAM_TAGS in captions.py).
   - `python3 captions.py --check D` must print OK (≤280 on X, tags exactly match the teams named).
     It also names any sentence that would be cut before posting because the day's tables don't confirm it (social/day_check.py). Rewrite
     that sentence. Confirmed wording: last night's scores, records, points, streaks, last 10, places, who passed whom, the 3-2-1 swaps, tonight's
     matchups and times. Not confirmed: what a result tonight would do to the standings, season series, injuries, players.
3. Commit ("Daily graphics D", including data/models/nhl_pregame_ledger.csv, which tonight.py writes with the win
   chances the card shows; the 7:15 AM model watch grades them; and data/tonight/nhl_D.json, which tonight.py also writes and
   the phone cards are drawn from: without it only the full page posts), then `git pull --rebase origin main` (the posting job commits
   graphics/posted/ markers) and `git push origin main`. The push is what makes GitHub post the standings
   graphic; the preview posts itself at 4:30 PM ET (or ~10:30 AM on early-slate days). See social/README.md.
SendUserFile both PNGs and logs/D.md (proactive) with a note Eric can read in ten seconds, under 80 words, in plain sentences:
1. What posts today and when.
2. The one story worth knowing from last night or tonight.
3. What needs him, asked as a plain question. If nothing does, say "Nothing needs you."
Leave out file names, PR numbers, how it was built, checks that passed and next week's booking; those and the sources go in
logs/D.md. Raise a problem only if it changes what gets posted or needs him. A later check that finds nothing wrong is one line.

## Known issue: X posts with a broken image (recurring)
Eric has seen an X post go out with a broken or missing image 3 or 4 times (most recently Dec 7 2026, 8:52 AM ET;
he deleted it by hand). On Dec 7, X's media upload also returned server errors (500) for about 20 minutes.
- After every X post, open the link from graphics/posted/ and confirm the image shows. If it's broken, tell Eric
  right away (he deletes it), then re-post only to X once uploads work (Actions > "X diagnostics" posts nothing and
  tests uploads). Never post twice to Bluesky.
- Never publish an X post without a confirmed image upload. If X's upload is down, report it and wait; don't post text only.
  The one exception is a queued post Eric himself asked for without an image (`"words_only"`, below).

## Breaking news: post it now
Queue the post in `graphics/scheduled/<name>.json` and open its pull request while Eric reviews the draft, so the tests are done when he says go.
On his go, merge, then run "Post graphics" by hand with kind `scheduled`, game `<name>`, mode `live`. It goes out in about a minute and ignores
the "at" time. "ASAP" from Eric means this. Never wait out a preset time.
No image, when Eric picks that: leave out `png` and set `"words_only": "Eric, <date>: his words"`. Every other check still runs.
