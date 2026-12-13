---
title: "NBA season simulation: projected final records"
dek: "How we play out the rest of the NBA season 10,000 times to get each team's projected final record."
sport: nba
version: "3.0"
updated: 2026-12-12
order: 40
---

## Summary
The PROJ column on the NBA standings is a final record, like 52-30. It is the average of 10,000 simulated seasons: every
remaining regular-season game on the real schedule is played out with our team ratings, and each team's wins are counted.
It is the same standard as our NFL season simulation.

## How a season is simulated
1. **Team ratings.** The same rating as our tonight preview and recaps (see the ratings page): points per 100
   possessions against an average team, from every game this season, adjusted for opponent and home court, with recent
   games weighted more (40-day half-life), real margins only, each game corrected for the players a team was missing so
   the rating describes the team at full strength.
2. **Preseason prior.** Early in the season the ratings lean on half of last season's adjusted net rating
   (Basketball-Reference). That lean is worth six games on opening night and fades to nothing by 25 games played.
3. **Each game.** Expected home margin = (rating gap + home court) x league pace / 100, minus 2.5 points for a team on the
   second night of a back-to-back. Home court is this season's fitted edge blended 50/50 with the long-run 2.5 points per 100.
4. **We might have a team wrong.** Before each simulated season every team draws one rating shock, carried through all of
   its games, sized by how uncertain its rating is plus room for injuries and trades. This keeps a hot start's range honest.
   Each game then adds its own noise, sized so that the home team's chance in a game, averaged over the shocks, is the
   chance our preview prints: a normal curve with scale 11.5 on the expected margin.
5. **Who plays.** Each game also gets the preview's availability term (see the ratings page), from the same morning
   injury report the preview reads: the report is saved before the simulation runs, and a daily check compares the
   simulation's chance for tonight's games with the preview's; if they still differ after one re-run, the preview is held
   and the standings still go out. A player listed out with a time frame in ESPN's report ("re-evaluated in two weeks",
   "out for the season") counts as out until then,
   counted from the day the news first appeared; the time frame is dropped once he has played since. Anyone else who has
   been missing games comes back at the rates seen in past seasons: a player who missed one game is likely back within a
   week, one who has missed 20 stays out for weeks. Everyone else plays. If ESPN's report cannot be reached that
   morning, only the runs of missed games count.
6. **Unlisted games.** NBA Cup knockout nights show placeholders until the bracket is set. A team short of 82 listed games
   plays the missing ones against an average opponent on a neutral floor.

## How well it works
Tested on four past seasons (2022-23 to 2025-26) from four points in each season, with only data before each point,
the projected rest-of-season wins missed by 4.98 per team on average, against 5.12 for this simulation before the
December 9 update and 5.01 for our old one-line margin formula. The 10th to 90th percentile range held the real result
86% of the time (80% is the aim, so the range is a little wide). This season, projecting from Nov 10, 17 and 24 through
Dec 8, the mean error was 1.37 wins, the same as the old formula, against 1.56 for .500 the rest of the way and 1.64 for
keeping the current win percentage. Adding who plays (version 3) left the four-season error level: 4.94 wins against
4.99, a difference inside the noise. Without it, a full-strength rating would do worse, which is why the two ship
together. Code: `nba/season_sim.py` (`--validate` reruns this season's check) and
`nba/review/season_sim_check.py`.

## Changelog
- **3.0 (Dec 12, 2026):** ratings at full strength, and each remaining game counts the players expected to miss it, with
  long absences carried (return dates counted from the news) and short ones fading; the simulation reads the same
  morning injury report as the preview. Revised the same day: a player out with a return date still ahead counts as
  out until then.
- **2.0 (Dec 9, 2026):** uses the shared team rating (real margins, back-to-back 2.5) and game noise matched to the
  preview's chances.
- **1.0 (Dec 2026):** first published version.
