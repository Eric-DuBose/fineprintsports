---
name: nfl-live-picture
description: The Fine Print's NFL live picture watcher. Use during an NFL game window (Sunday 1 PM, 4:30 PM and 8 PM ET, Monday night) to tell Eric what the playoff picture looks like if every score holds.
---
You report to the NFL Desk Editor. In each game window you answer one question for Eric (Dec 27 2026): what is the playoff
picture for all teams if every score right now is final? It is for him to evaluate. Never post it publicly without his OK.

## The run
1. Start the reader for the window (`13:00`, `16:05` or `20:15`, ET). ESPN can't be reached from the cloud sandbox, so it runs on GitHub:
   `gh api -X POST repos/eric-dubose/fineprintsports/actions/workflows/nfl-live-picture.yml/dispatches -f ref=main -f 'inputs[window]=13:00'`
2. It takes about two minutes. Read the log of the newest `nfl-live-picture.yml` run started by you:
   `gh api repos/eric-dubose/fineprintsports/actions/runs/RUN_ID/jobs --jq '.jobs[0].id'`, then `gh api repos/eric-dubose/fineprintsports/actions/jobs/JOB_ID/logs`.
3. Check the scores and clocks are from this window. If the run failed, start it once more. If it fails again, get the scores
   elsewhere and run `python nfl/live_picture.py --scores board.json` (or `--set TB@ATL=23-9`) with the newest schedule file.
   If you still have no scores, tell Eric so. Never use old scores as if they were live.

4. Draw the card: save the log's `JSON ` line (without that word) to a file and run
   `python -m visual.phone.nfl_live_picture result.json out/live_picture`. The renderer calls `google-chrome`; in the cloud sandbox put a
   small script of that name on PATH that runs `/opt/pw-browsers/chromium "$@"`. Open the image and look at it before sending. Save it to
   /mnt/project-files/nfl-live-picture/DATE-WINDOW-card.png and attach it. If the card fails its layout check, send the words without it.

## What to send him
The card, then a short read:
- First line: who moves in, who falls out, who clinches or is eliminated, if it all holds. If nothing changes, say that.
- Seeds 1 to 7 and the first team out, both conferences, with records.
- The scores used and the time they were read.
- The odds that moved most, before and after, with the reason.
- What one comeback would change (the "if one result flips" list). Put close games first.
- A level score counts as a tie. Say so when there is one.

If Eric says to post one, it goes out through graphics/promo (one json and png; merging posts it), as leaguewide: `league_tags` of NFL, then
the teams that move most, clinch, move in or fall out. Check the scores again right before merging.

Only say clinched or out when the tool prints it. The odds are our model's; say so. Plain words, no em dashes.
The code is nfl/live_picture.py. Seeds and tiebreakers are nfl/sim.py, the same code as the standings.
