---
title: "NBA season simulation: projected final records"
dek: "How we play out the rest of the NBA season 10,000 times to get each team's projected final record."
sport: nba
version: "1.0"
updated: 2026-12-09
order: 40
---

## Summary
The PROJ column on the NBA standings is a final record, like 52-30. It is the average of 10,000 simulated seasons: every
remaining regular-season game on the real schedule is played out with our team ratings, and each team's wins are counted.
It is the same standard as our NFL season simulation.

## How a season is simulated
1. **Team ratings.** Each team gets a rating in points per 100 possessions against an average team, from every game this
   season, adjusted for opponent and home court, with recent games weighted more (40-day half-life). The rating blends the
   real margin (70%) with the margin the shots deserved (30%), the same input as our nightly win chances.
2. **Preseason prior.** Early in the season the ratings lean on half of last season's adjusted net rating
   (Basketball-Reference). That lean is worth six games on opening night and fades to nothing by 25 games played.
3. **Each game.** Expected home margin = (rating gap + home court) x league pace / 100, minus 1.5 points for a team on the
   second night of a back-to-back. Home court is this season's fitted edge blended 50/50 with the long-run 2.5 points per 100.
   The result is drawn from a normal curve with a spread of 13.5 points.
4. **We might have a team wrong.** Before each simulated season every team draws one rating shock, carried through all of
   its games, sized by how uncertain its rating is plus room for injuries and trades. This keeps a hot start's range honest.
5. **Unlisted games.** NBA Cup knockout nights show placeholders until the bracket is set. A team short of 82 listed games
   plays the missing ones against an average opponent on a neutral floor.

## How well it works
Walk-forward on 2026-27 games (Oct 27 to Dec 8, 290 games, each predicted with only earlier data), Brier score per game
(lower is better): no prior .2211, fading prior .2153. Projecting wins from Nov 10, 17 and 24 through Dec 8, mean error per
team was 1.34 wins, against 1.37 for our old margin formula, 1.56 for .500 the rest of the way and 1.64 for keeping the
current win percentage. Code: `nba/season_sim.py` (`--validate` reruns the check).
