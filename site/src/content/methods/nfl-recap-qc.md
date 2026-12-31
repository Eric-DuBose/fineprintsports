---
title: "NFL recap quality control"
dek: "The automatic checks every NFL recap must pass before it can post."
sport: nfl
version: "1.2"
updated: 2026-12-09
order: 33
---

## Summary
NFL recaps post automatically within minutes of a final, with no person reviewing them. On Dec 7, 2026 a recap named
CeeDee Lamb Player of the Game in a 36–10 loss while showing him at −5.9 expected points. The numbers were correct
under the rules we had, but the rules were wrong. This page lists the checks that now run on every game. A
**fail** holds the post (status `held: model QC`, and the posting script refuses it). A **warning** is logged and
the post goes out.

## Checks (fail)
1. **Score.** The header score equals the play-by-play's final running score.
2. **Player of the Game** is on the winning team, has positive EPA, positive win probability added, and a name.
3. **Our EPA against the industry's.** For every passer, rusher and receiver, the sum of our EPA on his plays is
   compared with nflverse EPA on the same plays. A gap over 6 points that is also over half the larger number, or
   opposite signs with both beyond ±3, fails: that is a model or data error, not a difference of opinion. Any
   player above ±40 EPA fails.
4. **Team EPA** within ±60 for the game.
5. **Win probability** is finite, within 0–100%, has at least 60 points, ends exactly at the result, and its last
   modeled snap comes in the final two minutes of regulation or in overtime. The chart always closes at the final
   score, so this last test is the one that catches a play-by-play feed that stopped early. A game with no pregame
   spread gets no win probability at all, and its recap is not built.
6. **Swing plays.** Three to five, no kneel-downs.
7. **Drive strip.** Every possession has an outcome label.
8. **Deserve to win** within 0–1 and built from at least 12 possessions.
9. **Graphic.** Renders, fits the page, caption fits X and contains the final score (checks from v1, unchanged).

## Checks (warning)
- A player with 80+ receiving yards and a touchdown and negative EPA, or 100+ rushing yards and a touchdown and EPA
  below −3, with no lost fumble or interception to explain it. (Lost fumbles are printed in the stat line, so a
  negative number next to a big line explains itself.)
- No play moved win probability by 2 points.
- Winner's deserve-to-win under 5%.
- Tie games.

## Stale copy
The written copy (Claude) can be older than the numbers, for example when a model changes and a recap is rebuilt.
The swing-play caption is kept only if every percentage it quotes appears in the swing list or the low point on the
graphic; otherwise the automatic caption is used and the swap is logged.

## Season sweep
Before a model change ships, every decided game of the season is rebuilt without rendering (`NO_RENDER=1`) and run
through these checks. Dec 8, 2026 (192 games), first pass: 8 games failed the box-score rule; looking at them found a real bug.
The feed had logged one Jets snap (Q4 7:31, Week 6 at New England) after a later Patriots snap, and because our EPA
walked plays in feed order, both plays got the wrong "next snap" and about −6 EPA each. Plays are now put in game
order (quarter and clock) before EPA, win probability and possessions are computed. Second pass: 190 pass, 2 fail
(Jayden Daniels, Week 9; Caleb Williams, Week 12). Both are end-of-half snaps near a team's own goal line, where our
EP model and nflverse's disagree by 6 to 7 points over a game. Those two would have been held for a person to review. The EP model was refit on December 9, which cleared Daniels (see
Changes). Re-running the Week 13
Cowboys–Seahawks game with the v1 rules fails three checks (Player of the Game on the losing side, negative EPA, and
Lamb's 99-yard, one-touchdown line with negative EPA), so that recap would have been held.

## Changes
- **1.2 (Dec 9, 2026):** after the expected-points model was refit (see *NFL expected points, EPA and field goals*), the
  season sweep passes 191 of 192 games. Daniels's Week 9 game now passes; Williams's Week 12 game is still held, with
  the gap spread over many plays rather than one bad estimate.
- **1.1 (Dec 9, 2026):** the win-probability check now tests where the model's last snap falls (before, it compared the
  chart's final point with the result, which the chart always matches). Season sweep after the change: 190 of 192
  pass, the same two holds. The weekly validation also scores the saved win-probability model on this season's games
  so far, and no longer leaves a tracked data file changed.
- **1.0 (Dec 8, 2026):** first version.

## Reproduce
`nfl/qc.py` (checks), `nfl/recap.py` (calls them; writes `qc` into the facts file), `nfl/run.py` and `nfl/live.py`
(hold the post), `social/post.py` (refuses a recap whose QC failed).
