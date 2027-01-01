# Model changelog (patch notes)

Every change to a house model gets an entry here in the same pull request, newest first. One entry per revision:
what changed, why, the out-of-sample evidence (log loss or Brier, paired 95% interval against the model it replaces),
and whether it changes anything we post. Model numbers match the registry in docs/whitepapers/README.md.

Acceptance rule (Eric, Dec 9): a change ships only if it beats the current model on unseen games with a 95% paired
interval that excludes a loss. Anything that changes what gets posted, or when, needs Eric's OK before merge.

Format:

    ## YYYY-MM-DD · <sport> <model> vX -> vY · PR #
    - Change: ...
    - Why: ...
    - Evidence: <metric> old -> new on <seasons>, paired gain [95% interval]; script: <path>
    - Posts affected: none | <what changes on which graphic>; Eric OK: <date / card> or "not needed"
    - Rolled back if: <the check that would undo it>

---

## 2027-01-01 · NHL pregame v3.5 -> v3.6 · PR (team goaltending)
- Change: when nobody has published a team's starter, its goaltending is the average of this season's starters. That average now leaves out goalies listed out or off the NHL roster.
- Why: Detroit waived John Gibson on Jan 1, and he still counted for 18 of its 41 starts.
- Evidence: 74 games Dec 20 to 31, with saved reports and no starter published: 50 win chances move, none by more than 1.2 points, no pick changes. On 2,600 games, leaving out goalies who hadn't dressed in the team's last 5 (a stand-in for gone), log loss is 0.0003 better on the 1,440 that move, interval -0.0007 to +0.0002, so no proven accuracy gain. It is a roster fix.
- Posts affected: only win chances posted before a starter is published. Jan 2 Edmonton at Detroit, if it came to that: Detroit 50.2%, was 50.5%.
- Rolled back if: a goalie still on the team is left out.

## 2027-01-01 · NHL pregame v3.5, input fix, no new version · PR (live fix)
- Change: who won each past game now comes from the league's final score, not from counting shootout events. One game of five seasons was wrong: Florida at Philadelphia, Dec 14 2026 (Philadelphia won 4-3 in a shootout; we had Florida).
- Why: the Jan 1 Florida at Nashville preview gave Florida 13 comeback wins and a 6-0-4 record past regulation. It is 12 and 5-0-5.
- Evidence: all 32 teams' small records now add up to the standings (preview.little_problems, checked before each preview posts).
- Posts affected: Florida's and Philadelphia's small records on previews. Win chance v3 takes its results from the schedule file and does not change.

## 2027-01-01 · NHL pregame v3.4 -> v3.5 · PR #433
- Change: when a missing player's spot is filled, the fill-in can't be someone the injury report lists day-to-day who missed the last game. A day-to-day player who dressed for the last game still counts as playing.
- Why: caught before posting on the Jan 1 Tonight page. Anton Silaev went on injured reserve and v3.4 put in Luke Hughes, who had missed the last game and was day-to-day. The Devils at Anaheim read 65.7%; without Hughes it is about 64%.
- Evidence: 123 games with saved reports, Dec 13 to 31: this never came up, so no past number changes and lineup accuracy is the same (0.66 wrong per team).
- Posts affected: NHL win chances only when a fill-in is day-to-day. Jan 1: New Jersey at Anaheim, before it posted.
- Known limits: of 44 fill-ins in those games, 34 dressed.

## 2027-01-01 · NHL pregame v3.3 -> v3.4 · PR #425
- Change: (1) a skater who dressed for the last game and is no longer on the NHL roster (sent down or traded) is taken out, like one listed out. (2) The spare who fills in can't be someone listed out or off the roster. (3) Vancouver has two Elias Petterssons; the injury report's listing of the center matched neither and was dropped. They are now told apart, and a test fails if another team ever has name twins. (4) A team whose roster does not answer keeps the day's earlier pull, and the run says which listed players it could not match.
- Why: Eric (Jan 1): "our models and projections should ALWAYS ... use the most accurate rosters including inactives, as possible."
- Evidence: saved 5:30 PM ET reports, Dec 13 to 30, 115 games, 230 lineups, against who dressed. Skaters wrong per lineup: last game's lineup 0.89, v3.3 0.75, v3.4 0.67; lineups exactly right 31%, 40%, 44%. All 47 players newly listed out and all 14 who left the roster did not play. Log loss against v3.3 -1.30 thousandths [-3.41, +0.43] (negative is better; not proven). Putting returning players back in was worse (0.72 wrong: 50 of 85 dressed), so that stays off.
- Posts affected: win chances and simulated finals on the Tonight page and NHL previews. 33 of 115 games moved from v3.3, 0.6 points on average, 3.2 at most.
- Known limits: what is left is mostly healthy scratches and late call-ups, which only the league's pregame lineup can settle, and our previews post before it is out. The season simulation does not use this.
- Rolled back if: a player taken out this way dresses in 2 of the next 60.

## 2027-01-01 · NHL pregame v3.2 -> v3.3 · PR #416
- Change: a skater who dressed for his team's last game and is now listed out, on injured reserve or suspended (ESPN's report, nhl/game/news.py) is taken out of the projected lineup; the team's most used recent spare at his position fills in. Nobody is put back in because of the report. If the live report does not answer, the day's saved pull is used. The fitted model is unchanged.
- Why: Eric (Dec 31): Kucherov was suspended on Dec 30, and the Dec 31 Lightning preview still counted him (59.7%, reposted at 58.5%).
- Evidence: no accuracy gain is shown. Simulated reports, 1,845 games in 2025-26 and 2026-27, log loss +0.58 thousandths [-0.10, +1.30] (positive is worse). The 16 saved real reports, 115 finished games Dec 13 to 30: -1.11 [-4.71, +2.61]. Where the number moved, it landed closer to the real lineup's number in 60% of games. This does not meet the Dec 9 acceptance rule and ships on Eric's instruction, so a player ruled out is not counted as playing.
- Posts affected: win chances and simulated finals on the Tonight page and NHL previews. In the replay 40 of 123 games moved, 1.2 points on average, 4.7 at most. Eric OK: Dec 31 card, "Yes, every team".
- Known limits: past games show the model underrates a missing star (about 4 points a game), and an absence fades from the number as the last-10 reference catches up. The season simulation (playoff odds), the shadow test and the app's game do not use this.

## 2027-01-01 · NFL win probability (FP-WP, model 23) v3.2 -> v3.3 · PR 426
- Change: in the last 2:00 of regulation, a team with the ball that is tied or down 1 or 2 is never rated below a plain plan: kneel until fourth down, then try the field goal. Nothing is fitted. In that plan a try past 70 yards never goes in.
- Why: Ravens at Bengals (Dec 31). Tied, 1:00 left, Ravens ball at the 28, Cincinnati out of timeouts: we gave the Bengals 37% and printed it. This version says about 20%.
- Evidence: log loss on covered snaps, 2010-18, test committed before its only run: -.0046 [-.0085, -.0004]. After two edge-case fixes the Model Reviewer asked for (fourth downs before the try, the 70-yard limit): -.0043 [-.0080, -.0004]. Snaps the rule raised: won 79.7%, v3.2 said 73.5%, v3.3 says 80.1%. Scripts: nfl/review/wp_rundown.py, nfl/review/wp_late_line.py. Model Reviewer: pass with conditions.
- Known: the pass is thin. Without 2016, 2017 or 2018 the interval includes zero, and tied teams alone are not proven (-.0030 [-.0074, .0020]). The number can jump as a game crosses 2:00, because the rule starts there. Check 2 of the definition of done (calibration each season) still fails, as it did in v3.2.
- Also tested: whether the pregame line counts too much late. No effect found, so nothing changed.
- Posts affected: NFL recaps of games from Jan 1, 2027 on (swing chart, swing plays, win probability added). Rebuilt, 68 snaps in 26 of 240 games this season would move, upward for the team with the ball, by 32 points at most. Posted games keep their numbers. Eric OK: Jan 1, "Turn it on" (decision card).
- Rolled back if: on games from Jan 2 on, v3.3 scores worse than v3.2 on covered snaps, with a 95% interval that excludes zero.

## 2026-12-31 · NHL player worth, card parts only (no change to any total)
- Change: the rating card cuts 5-on-5 value into offense, passing, finishing, defense and transition (nhl/worth/parts.py). Transition is the same regression run on chances 15 seconds or less after the puck was in the neutral zone or the attacking team's own end. Past seasons on the card's offense and defense chart now use only the games played by then; before, the regression behind them had also read later seasons. Hagel's 2021-22 offense printed 95: it is 52 without the later seasons, and 37 once transition is also taken out. The wins and worth charts, the trade page and every public number were not affected. ratings.past() now refuses an earlier day unless the shifts are loaded.
- Why: Eric's list of parts, Dec 30.
- Evidence: rated before each of the last five seasons and checked on it, the transition rating cut squared error every time, slope .71 to .97. At 8 seconds the gain was near zero. The parts add to the old total exactly.
- Model Reviewer, Dec 31: transition passes with limits. It beats zero (88.7 [76.9, 100.8] squared error removed) and beats giving each player a flat 18.5% of his offense and defense by 15.1 [8.2, 21.8]. One player's standard error (0.64 goals a season for forwards, 1.08 widened) is as large as the spread between players (0.52), so the card prints goals and a third, no percentile or rank. Its correlation with the offense tile is .62 for forwards and -.27 for defensemen. Finishing passes for forwards, passing passes with limits. Both are blocked for defensemen (passing weight .0073, standard error about .012; out of sample -3.7 [-7.2, -0.2]), so their card has one box for the two, goals only.
- Posts affected: none, the card is private.
- Rolled back if: the slope falls under .5 on 2026-27.

## 2026-12-30 · Daily model watch: NBA gap flag 8 -> 15 points
- Change: the watch flags an NBA game when our win chance is 15+ points from the no-vig market, same as the NFL. NHL stays at 8.
- Why: at 8 the flag fired on more than a third of NBA games, often the same teams, because our team rating and the market weigh last season and roster quality differently. That difference goes to the Jan 2 refinement run.
- Evidence: 150 games, Dec 8 to 29, against the morning spread: 37% are 8+ points apart, 9% are 15+, and the 90th percentile is 14.5. No model changed.
- Posts affected: none. Eric OK: Dec 30 card, "Raise it to 15".

## 2026-12-29 · NFL win probability (FP-WP, model 23) v3.1 -> v3.2 · PR 347
- Change: when the offense leads in the last 12:00, the late model is a second fit, trained on how the game's win chances moved after each snap as well as on who won. Tied and trailing teams, overtime and the full-game model are unchanged.
- Why: Eric (Dec 29): "How about we ... do it now, rather than hold it for a january review." On late third downs in field goal range with a team up 1 to 5, the chance before the snap was about 2 points too high, so a failed play cost too much (Giants at Lions, a sack printed as 95% to 84%).
- Evidence: log loss in the last 10:00 on 2010-18, never used to choose the settings or the scope, test committed before its only run: v3.2 minus v3.1 -.00052 [-.00089, -.00015]. Trained only on earlier seasons (Model Reviewer): -.00042 [-.00083, +.00002], which does not rule out a small loss. Third-down fault on 2010-18: 2.4 points -> 1.1. Scripts: nfl/review/wp_step.py, nfl/review/wp_step_fresh.py. Model Reviewer: blocked twice before the 2010-18 test, then pass with conditions.
- Known: those third downs are still about 1 point too high. On fourth down outside the 35, a team up 1 to 5 drifts up 0.5 to 0.9 points on average. The rule that keeps a stall before a kick off the swing list stays.
- Posts affected: NFL recaps of games from Dec 29 on (swing chart, swing plays, win probability added). Rebuilt, Player of the Game would change in 8 of 236 decided 2026 games. Posted games keep their numbers. Eric OK: Dec 29, "Turn it on" (decision card).
- Rolled back if: on games from Dec 31 on, v3.2 scores worse than v3.1 in the last 10:00 with a team in the lead, with a 95% interval that excludes zero.

## 2026-12-30 · NHL live win probability (model 3) v2 -> v2.1 · PR 371
- Change: one more term. When a team leads by exactly one, the model now weighs how far into the last five minutes of regulation the game is. Nothing else changes, and it's refit the same way.
- Why: Eric, Dec 29. The Predators at Lightning recap put Tampa Bay at 99.6% with 6 seconds left, printed as 100%, and Nashville tied it. One-goal leads held less often than v2 said in the last two minutes.
- Evidence: each season scored by a fit on the seasons before it, 5,879 games, 2021-22 to Dec 28. Log loss, one-goal leads in the last 5:00 .2946 -> .2890, gain .0056 [.0022, .0093]; last 1:00 .1859 -> .1732, gain .0127 [.0069, .0191]; every state .4973 -> .4972, gain .0001 [.0000, .0002]. Up one with 1:00 left: 97.2% -> 95.2%, really held 93.8%. The five-minute window was picked on the first four test seasons out of 2 to 20 minutes and pairs of windows. Script: nhl/review/late_lead_check.py.
- Known: it still reads high, by 1.4 points at 1:00 and 1.8 at 0:30. At 5:00 left it's 0.9 points further off than v2 (89.4% against 87.0% held). On 2026-27 alone the late gain is .0095 [-.0011, .0213], and all states together show none (-.0001 [-.0005, .0003]), so this season can't confirm it yet.
- Posts affected: NHL recaps of games from Dec 30 on (win-chance chart, swings, the loser's peak). Finished games keep their numbers (`gamedata.LATE_FROM`). The site's team metrics stay on v2. Eric OK: Dec 29, "Yes, correct it" (decision card).
- Rolled back if: at the monthly refinement, v2.1 scores worse than v2 on one-goal leads in the last 5:00 of games from Dec 30 on, with a 95% interval that excludes zero.
## 2026-12-29 · NBA pregame rosters: traded players join their new team when ESPN lists them there · PR 375
- Change: a player with no box score yet for his new team is put on it once ESPN's team rosters or injury report show him there (nba/rosters.py, read about 6:30 AM ET and again before the 5 PM page). His missed-game streak follows him from team to team. No model was refit.
- Why: Anthony Davis and Draymond Green (Dec 29). The model kept each on his old team until he played for the new one, while the same day's injury report already listed them on the new one.
- Evidence: replayed on this season's 141 games from Dec 8 to 28. Saved injury reports alone: 6 games changed teams' rosters, log loss .5398 -> .5281, gain .0116 [-.0099, .0332]; adding a roster list on each player's debut morning: 9 games, .5631 -> .5576, gain .0055 [-.0099, .0209]. Too few games to show an accuracy gain, so this is a fact correction and does not meet the Dec 9 acceptance rule. Every move matched the team the player next played for (21 of 21 player-days). Other games move by 0.16 points of win chance at most. Script: nba/review/traded_players_check.py. The Model Reviewer has not reviewed it.
- Known: ESPN's rosters were not saved before Dec 30, so how early they show a trade is untested. A trade ESPN lists and then drops goes back on the next read.
- Posts affected: NBA Tonight win chances and score picks, projected records on the standings, and recaps' pregame chance, from games on Dec 30. With the Dec 29 injury report, Houston at Golden State goes from 36% to 41% for Golden State, and Washington at Toronto from 61% to 70% for Toronto. Games through Dec 29 keep their numbers. Eric OK: Dec 29, "Yes, use their new teams" (decision card).
- Rolled back if: a player is put on a team he does not join and ESPN's next read does not put him back.

## 2026-12-29 · NHL last 5 adjusted for tonight's opponent (M-036), new, in test
- Change: new, on call only. The in-progress card can restate a team's last 5 games for tonight's opponent and rink (`story.py --last 5 --adjust`). Each past game's xG and shots are multiplied by one factor from season attack and defense ratings plus home ice. Goals, blocks, turnovers and high-quality % stay as they happened.
- Why: Eric, Dec 29. The last 5 opponents can be much stronger or weaker than tonight's.
- Evidence: walk-forward from Nov 10, 680 team-games, squared error against the plain last-5 average, full regulation: xG against 7.8% lower [2.5, 13.2], shots against 6.6% [1.7, 11.3], shots for 5.3% [1.5, 9.3], xG for 4.3% [-0.2, 9.1], which could still be noise. A factor for each period did no better on any of the four and worse on xG against in the 1st, so there is one per game. Points percentage added nothing. Script: nhl/review/last5_opponent.py.
- Known: the league average still predicts the next game a little better than any last-5 version, so the card describes recent games and is never captioned as what to expect.
- Posts affected: none. Eric OK: to build and test, Dec 29; he hasn't chosen it over the plain average.
- Rolled back if: the same script, rerun at the monthly refinement, shows no gain on shots or xG against.

## 2026-12-29 · NFL win probability (FP-WP, model 23) v3 -> v3.1 · PR 329
- Change: the chance before a field goal try is now the make chance times the value after a make, plus the miss chance times the value after a miss, both from the same model. Kicks of 60 yards or more use a make chance that keeps falling. No model was refit.
- Why: Giants at Lions (Dec 28). The recap printed the Lions' own made field goal as 92% to 85%. The snap before the kick was rated too high, in v3 and in v2.3 before it.
- Evidence: log loss on field goal tries, 2019-26, .4852 -> .4798, gain .0054 [.0029, .0080]; last 10:00 .3237 -> .3113, gain .0124 [.0053, .0191]. Made kicks that lower the kicker's own chance by over a point: 1,851 -> 17 of 7,139. The scope and the 60-yard threshold were settled on these same seasons. Script: nfl/review/wp_kicks.py. Model Reviewer: pass with conditions.
- Known: a failed play just before a kick can now cost more than it should, because that snap is still rated too high. Until January, the recap leaves such a play off its list of key swings (24 listed swings in 23 of 236 games this season). Sacks stay listed, except in the last 12:00 with the offense ahead by 1 to 5: 15 such sacks from 2019 to 2026, overstated by 6.2 points on average against nflverse [3.5, 8.6]. That range was chosen after seeing Giants at Lions and will sometimes hide a real swing (3 of the 8 biggest were also over 8 points by nflverse). When the chart has a bigger move than any listed play, the recap no longer calls a play the biggest.
- Posts affected: NFL recaps of games from Dec 28 on (swing chart, swing plays, win probability added). Rebuilt, Player of the Game would change in 12 of 234 decided 2026 games (Model Reviewer, before the long-kick change). Games already posted keep their numbers. Eric OK: Dec 29, "Use the fix" (decision card). Giants at Lions, first posted on v3, was rebuilt on v3.1 and replaced; Eric OK: Dec 29, "Yup."
- Rolled back if: on games from Dec 28 on, v3.1 scores worse than v3 on field goal tries with a 95% interval that excludes zero.

## 2026-12-29 · NHL pregame v3.1 -> v3.2 · PR 321
- Change: for a game not yet played, the starting goalie is ESPN's published probable starter (nhl/game/news.py). Our projected starter is no longer used in the posted number or on any card. Where no starter is published, no goalie is named and the input is the average rating of the goalies who started the team's earlier games this season, weighted by starts. The fitted model is unchanged and still trains on actual starters.
- Why: Eric (Dec 28): "Starting goalie should be pulled from expected starter sources ... Our model should not 'predict' the starter." That night a preview's goalie card named Hildeby while the win chance assumed Vasilevskiy. The old projection named the right goalie in 62.5% of team-games this season (772 of 1,236). The input is now a published fact, not a guess.
- Evidence: no accuracy gain is shown. Actual starters (the best any source can do) against the old projection, log loss .6607 -> .6609 on 7,022 unseen games since 2021-22, change +0.23 thousandths [-0.45, +0.90]; 2026-27 .6608 -> .6612, +0.45 [-1.25, +2.12] (positive is worse). Both intervals include zero, so this does not meet the Dec 9 acceptance rule and ships on Eric's instruction. The no-name input against the old projection: +0.38 [-0.20, +0.95]; against league average: -0.46 [-1.30, +0.36]. As a goalie estimate the no-name input misses the actual starter's rating by .075 goals a game, league average by .115. ESPN's past pages show the final starter, so its morning accuracy can't be backtested; it is graded forward from the saved news files. Script: nhl/review/published_starters_review.py.
- Posts affected: win chances on the Tonight card and NHL previews, and the goalies they name. This season the number moves 0.8 points on average between the old projection and the actual starter, 2.8 at the 95th percentile. Posted numbers stay as posted. Eric OK: Dec 28, his instruction in the thread "Operations: Cut errors in our posts".
- Rolled back if: proposed by the Statistician, not yet graded by any job: over the next 300 games, ESPN's last published starter before the post is right less often than the old projection on the same team-games.
- Still on the old projection, not posted to social: the site's playoff odds (nhl/game/season_sim.py), the shadow test (nhl/shadow/shadow.py) and the app's game (app/scripts/play.py).

## 2026-12-28 · Daily model watch: NFL gap flag 8 -> 15 points
- Change: the watch flags an NFL game when our win chance is 15+ points from the no-vig market. NHL and NBA stay at 8.
- Why: at 8 the flag fired on about 6 NFL games a week, most of them normal for this model.
- Evidence: rebuilt weeks 2019-26 against closing moneylines, 2,110 games: 38% are 8+ points apart; 15 is the 90th percentile, about 1.6 games a week. No model changed.
- Posts affected: none. Eric OK: Dec 28 card, "Raise it to 15".

## 2026-12-28 · NFL expected totals v2 and score pick v2 (model 27)
- Change: expected totals start from 20% of last season's scoring ratings and add a roof (+2.1) and backup quarterbacks (-1.5 each); the score pick's margin is now our printed line to the nearest whole point, and its total may sit about a point from ours to land on a common final.
- Why: Eric (Dec 28), on the Week 16 Scorecard: "These modeled final scores are ... pretty.... consistent. That feels wrong."
- Evidence: totals RMSE 13.671 -> 13.472 on 2,096 unseen games of 2019-26, squared-error gain 5.39 [3.06, 7.74], better in all eight seasons; 4.17 [1.90, 6.59] with last week's starter standing in for the Wednesday listing, and 2.68 [1.18, 4.30] with scoring ratings alone, the conservative figure because the inputs were explored with test results in view. Totals ran 2.0 too high in 2021 (interval excludes zero). Miss per team on the score pick 7.553 -> 7.474, gain 0.079 [0.030, 0.127]. The most common pick covers 17% of a week's games, was 42% (real finals: 10%). Spread record unchanged (50.1% -> 49.9%). Script: nfl/review/totals_review.py.
- Model Reviewer: pass with conditions, all made. Not met by the letter: 2021's average miss, and totals are still 31% less spread out than the market's (the old ones were 51%).
- Posts affected: score picks on the Wednesday preview, its cards and the Scorecard from Week 17. Winners, win chances, lines and playoff odds do not move. Posted picks and records stay as posted. Eric OK: Dec 28 card, "Fix the picker and the totals".
- Rolled back if: by the end of the season the new totals miss by more than the old formula would have on the same games.

## 2026-12-27 · NFL win probability (FP-WP, model 23) v2.3 -> v3 · PR 299
- Change: a separate model for the last 10:00 of regulation, trained on late snaps since 2006 with next-score and kneel-clock inputs, blended in from 12:00. A leader with the clock and the room to kneel it out gets 99.9%. The full-game model is unchanged.
- Why: Commanders 17, Vikings 10 (Dec 26). The recap had Washington at 46% before the late interception, against 62% from nflverse. The model read down 7 at the goal line as about down 1.
- Evidence: log loss in the last 5:00 of one-score games, 2023-26, .4539 -> .4423, gain .0115 [.0038, .0195]; whole game .4593 -> .4582, gain .0010 [.0003, .0017]. Without 2023 the late gain is .0070 [-.0013, .0155]. Scope, kneel rule and blend were settled after seeing these seasons. Still behind nflverse (.4303 late). Script: nfl/review/wp_late.py. Model Reviewer: pass with conditions, all made.
- Posts affected: NFL recaps of games from Dec 28 on (swing chart, swing plays, win probability added, Player of the Game). Games already posted keep their numbers. Eric OK: Dec 27 card ("Build it now").
- Rolled back if: on games from Dec 28 on, v3 scores worse than v2.3 in the last 10:00 with a 95% interval that excludes zero.

## 2026-12-27 · NHL goalie skill v1, goalie worth in dollars (private cards)
- Change: goalies rated by a state-space model with an age curve (nhl/worth/goalie_skill.py), settings learned from 2005-06 to 2020-21. Goalie worth prints for this season and next, to $0.1M (Eric, Dec 27), with the range in the bottom line.
- Why: Eric (Dec 27): judge goalies on goals saved above expected instead of game results, use more than one kind of evidence, push principal components, GLMs and deeper methods.
- Evidence: ten half seasons since January 2022, slope 1.12 [.75, 1.42], squared error removed 4.0% [1.3, 7.2] of the 10% or so that is not chance. Principal components, GLMs, mixed models, a Gaussian process and boosted trees did not beat it. Weak: 2023-24 and goalies who changed teams. Worth's main test (skaters and goalies on game results) is +0.0049 [-0.0030, +0.0132] over pay, still not proven.
- Model Reviewer: rating passes with conditions; dollars pass for private cards, provisional until a frozen test after the regular season.
- Posts affected: none (private cards).
- Rolled back if: the frozen ratings remove no error on games after Dec 27 and the interval over all halves includes 0.

## 2026-12-27 · NHL goalie contract price v2.4 -> v3 · PR 243
- Change: learned from 274 goalie deals since 2010 instead of 58, on his whole record, best workloads, career starts and past pay (nhl/contracts/goalies.py, goalie_deals.csv). Six wrong rows in signings.csv corrected. The worth refresh, broken since the on-ice files were added on Dec 26, runs again.
- Why: Eric (Dec 27): "How are the goalie contracts predicted so accurately by guys like Dom? ... What are we missing here?"; "We should grab contract history too."
- Evidence: 39 unseen deals from 2025 and 2026, average miss $1.14M -> $0.94M, gain $0.19M [-0.01, 0.40]; root mean squared miss $1.64M -> $1.31M, gain $0.33M [0.08, 0.55]. Not proven on the average miss; script: python3 nhl/contracts/resign.py --backtest. Model Reviewer: pass with conditions, all made.
- Goalies with fewer than 10 starts in three seasons get the median pay of such goalies: average miss $0.16M against the model's $0.25M on 60 deals from 2018 to 2024.
- Goalie worth in dollars: a second version was blocked. A candidate is frozen in nhl/worth/goalie_candidate.py and gets graded once, after the regular season, on games from Dec 27 on.
- Posts affected: none (private cards).
- Rolled back if: the 2027 goalie signings are priced worse than v2.4 would have (both logged in nhl/contracts/predictions/).

## 2026-12-27 · NHL preview: three most likely finals replace the score pick · display rule
- Change: the preview card lists the three most common finals of the 10,000 simulated games, either team winning, with
  their chances. The drawn projected final (PR 132) is gone. Sim inputs are rounded before the run, so the list and the
  grid come from identical games. Win chances are unchanged, so no version bump.
- Why: Eric (Dec 27) saw the box on a 4-3 while 4-1 came up more often, then dropped the score pick for the top three.
- Evidence: 18 games on Dec 26 and 27. The three finals cover about 18% of simulated games on average; both teams appear
  in 7 of 18. An exact score hits about 6% of the time at best, so exact scores are not graded.
- Review: no Model Reviewer run; no model output changed. Eric OK: Dec 27 in the thread.
- Posts affected: NHL game preview pick card and its alt text.
- Rolled back if: Eric wants a single score back.

## 2026-12-26 · NHL player card: average player in his role on the chart, map of the goals he sets up, 84 games · PR 243
- Change: the running total has a dotted line at the pace of the average player on the same line or pair this season (goalies: No. 1 goalies), and the table's role row is now that same average instead of the median. A second rink shows where the goals he had the first assist on were scored from, since 2024-25, with who finished them. The chart and the summer forecast's schedule now use 84 games from 2026-27.
- Why: Eric (Dec 26): "id love a dotted line that shows the avg top pair defensemen"; "what about a Where he sets up goals?"; "now 84 games."
- Evidence: descriptive counts. His own average covers his first N games of each past season, N being his games so far, so season length does not enter. The league's play-by-play file here has first assists only and does not record where a pass came from. later.json is unchanged: it was learned on seasons through 2025-26.
- Posts affected: none (private cards).

## 2026-12-26 · NHL player card: surplus by year, defense, comparisons at the bottom · PR 243
- Change: each year left on a deal shows worth, pay and the surplus between them. New stats: five-on-five expected goals against per 60 and share of expected goals with him on the ice, every season since 2021-22 (nhl/players/onice.py; rerun it after new shift reports). Comparable players show the deal they are on, worth, and expiry; players with no deal on file or no games this season give way to the next closest. No model numbers changed.
- Why: Eric (Dec 26): "if in 2030 his play puts him at worth 14m, and hes paid 9m, his surplus is 5m. That's the juice"; "Metrics for Defense matter too."
- Evidence: descriptive counts, not adjusted for teammates or opponents. Surplus is worth minus pay, so it carries worth's error; no green or red (Model Reviewer, Dec 26).
- Posts affected: none (private cards).

## 2026-12-26 · NHL player card: worth by year in place of far-off prices · PR 243
- Change: a next-deal price prints only when the contract ends next summer and nothing is signed. Everyone else gets worth and pay as shares of the cap for each year left. No model numbers changed.
- Why: Eric (Dec 26), on 2 x $6.86M for Jake Guentzel in 2031: "BROKEN... There's no way he gets a 3m decline in salary."
- Evidence: prices were never tested past three years out. Projected worth three years ahead: 1.16 wins against 1.14 that happened, 2.99 against 2.85 for top players. Model Reviewer passed it with four fixes, all made.
- Posts affected: none (private cards).

## 2026-12-26 · NHL re-sign cost v2.3 -> v2.4 · PR 243
- Change: a player's play is aged from today to the summer his next deal starts, skaters' deal length follows a Poisson curve in place of a straight line, and the card prints the chance he is still in the league: no price under 35%, the chance beside the price up to 65%. The typical miss grows with years until the deal. New data: every NHL season since 2005-06.
- Why: Eric (Dec 26), on 4 x $7.55M for John Carlson at 38: "Not sure we're accurately assessing aging and likelyhood of when players retire."
- Evidence: on real skater deals priced from play one, two and three years earlier, miss $1.41M -> $1.35M (gain [0.01, 0.10]), $1.67M -> $1.54M ([0.05, 0.22]), $1.98M -> $1.69M ([0.16, 0.43]). Length: 1.43 -> 1.31 years on left-out deals ([0.07, 0.18]); not proven on later summers alone (0.05 [-0.03, 0.13]). Odds of lasting: Brier 0.146 against 0.211 for everyone at that distance.
  No proven price gain for goalies or $8M+ deals. Scripts: nhl/contracts/later.py --test and --odds, nhl/contracts/resign.py --backtest.
- Posts affected: none. The on-demand player card reads it (private).

## 2026-12-26 · NHL re-sign cost v2.2 -> v2.3 · PR 243
- Change: "Worth at 27" removed. The card's worth now comes from the player worth model (nhl/worth), capped at 20% of the cap wherever it prints. The price ("What we think he gets") is unchanged.
- Why: Eric (Dec 25) asked for worth as its own model, and (Dec 26): "The cap max is ALWAYS 20% of the cap. No way should we ever state a player is worth > than that."

## 2026-12-26 · NHL player worth, new model v1 · PR 259
- Change: a new model says what a player's play is worth in dollars for one season. It rates skaters from six seasons of shifts, goalies from goals saved
  above expected, counts wins above a freely available player, and prices a win by spreading the league's cap money over its wins ($5.1M; free agents were paid $5.4M). Goalies get no dollar figure yet. The re-sign model still says what he will sign for.
- Why: Eric (Dec 25): "What the player is WORTH vs what the player is likely to be paid. I think it's worth noting both, and modeling both."
- Evidence: primary test, 5,848 games, log loss against the pay model's price +0.0042 [-0.0042, +0.0125]: ahead, not proven. Over 160 team seasons worth
  correlates .75 with goal difference and pay .62 (+.13 [+.05, +.21]). It beats pay at predicting a skater's own next-season results, and actual salary on expected goals (+.16 [+.08, +.23]; on goals the lead is not proven). No figure goes above 20% of the cap (Eric, Dec 26).
  Model Reviewer (Dec 26): skaters pass with conditions, applied; goalies blocked.
  Script: nhl/worth/worth.py --backtest.
- Printing: Eric (Dec 26) asked for more precision than "About $3M", so the card prints to the nearest $0.1M. The model and its likely miss are unchanged.
- Approval: Eric (Dec 26) approved it for private player cards, skaters only, with the single-game lead over pay not proven.
- Posts affected: none. The on-demand player card reads it (private).
- Rolled back if: at the summer relearn, worth no longer beats pay on team seasons or players' own results.

## 2026-12-26 · NHL re-sign cost v2.1 -> v2.2 · PR 243
- Change: a second number beside the price. "Worth at 27" is the same market model's price for the same play from a 27-year-old free agent (skaters 27 and older only). The price itself is unchanged and the card now calls it "Likely pay".
- Why: Eric (Dec 25): "What the player is WORTH vs what the player is likely to be paid. I think it's worth noting both, and modeling both." He also asked for the age curve to be checked for elite players.
- Evidence: letting the age discount vary by rank did not help (forward test -0.001 [-0.005, +0.003], 287 deals); only 5 of 443 deals are elite players aged 31+, so the data cannot settle it. Worth cannot be tested against deals and is printed to the nearest $1M.
- Review: Model Reviewer, pass with conditions, all applied (whitepaper section "Worth at 27"). Open: the curve may be too flat at the very top.

## 2026-12-26 · NHL re-sign cost v2 -> v2.1 · PR 243
- Change: seasons with no league cap number grow at the cap's long-run rate (4.6% a year, 2005-06 to 2025-26) in place of an assumed 5%.
  New: three comparable deals per player. New on the card, not part of the price: each skater's line or pair and special-teams role from shift reports.
- Why: Eric (Dec 25): known caps, then "the standard growth the NHL salary cap has seen"; comparables; classify each player's role.
- Evidence: prices move by under $0.05M; forward-test miss unchanged ($1.16M skaters, $1.12M goalies). Seven extra inputs tested, none kept (see the paper).
  Role check: strength matches the NHL's own code on 99.87% of 33,280 events; ice time matches the box score for 99% of player-games. Model Reviewer: passed with conditions, all made.
- Posts affected: none.
- Rolled back if: Eric wants a different growth rule.

## 2026-12-26 · NHL re-sign cost v1 -> v2 · PR 243
- Change: one price and one length, no range. Skaters are ranked at their position on what teams pay for, then priced on
  what the market pays that rank. A reported refused offer moves the price above that offer. Goalies get a price again.
- Why: Eric (Dec 25): no range, "based on the player's relative rank, and how much the market values that rank in millions and term".
- Evidence: average miss on 287 skater deals $1.15M -> $1.16M, gain -$0.01M [-0.08, +0.07]; 25 top-ranked $2.12M -> $1.73M,
  +$0.39M [-0.13, +0.93]; 39 goalies $1.05M -> $1.12M, -$0.06M [-0.13, 0.00]. It does not clear the acceptance rule and ships
  as a requested redesign. Script: nhl/contracts/resign.py --backtest. Model Reviewer: passed with conditions, all made (see the paper).
- Posts affected: none. Player cards are made on demand and not posted.
- Rolled back if: the next summer's deals miss by more than v1 would have.

## 2026-12-26 · NHL re-sign cost, new model v1 · PR 243
- Change: a new model prices a player's next contract (per year, length, range) from 501 signings since 2024, his recent
  play, age and free-agent status, and the projected salary cap.
- Why: Eric (Dec 25) asked for it on the player card.
- Evidence: forward test, average miss per skater deal $0.97M on 2025 and $1.35M on 2026, against $2.31M and $2.80M for
  the median price; goalies $1.16M and $0.93M against $1.97M and $1.46M. Script: nhl/contracts/resign.py --backtest.
  Model Reviewer: blocked, then passed with conditions, all met (see the paper). Goalie prices stay off the card. The future cap path is a requested feature and has not been shown to improve accuracy.
- Posts affected: none. Player cards are made on demand and not posted.
- Rolled back if: the next summer's deals miss by more than the median price does.

## 2026-12-25 · NHL preview projected final: display rule · PR 132
- Change: the projected final is one seeded draw from the sims the modeled winner wins by 1 to 3 goals (8 or fewer total),
  in place of the most common score. Win chances and the score grid are unchanged, so no version bump.
- Why: Eric (Dec 13): too many previews showed 3-2.
- Evidence: 17 games on Dec 11 and 12, 3-2 as the pick went from 14 to 3. Exact-score hit chance falls from about 7% to
  4.5%, picks average about a goal under the model's mean total, and margins of 4 or more never show.
- Review: Model Reviewer PASS WITH CONDITIONS (code conditions fixed). Eric OK: Dec 14 by card, merge Dec 25.
- Posts affected: NHL game preview pick card and its alt text.
- Rolled back if: Eric wants the most common score back.

## 2026-12-24 · NHL recap: puck-drop win chance is the card's posted number · PR 235
- Change: the recap's live win probability starts from the win chance the Tonight card posted (nhl/game/card_prior.py
  reads nhl_pregame_ledger.csv) in place of pregame v2. The live model itself is not refit. With no card row it falls
  back to v2 and prints a warning. Games before 2026-12-26 keep v2, so a rerender never moves a posted recap.
- Why: Eric (Dec 24). On 90 posted games the recap's underlying number differed from the card by 4 points on average and
  favored the other team in 14 (as printed: 10 opposite, 8 shown as 50-50).
- Evidence: live log loss per game-minute, leave one season out, 7,000 games: -3.05e-3 [-4.58, -1.41] against today.
  2025-26 +0.97e-3 [-2.54, +4.31], 2026-27 -4.25e-3 [-8.67, +0.11]. Refitting the live model on v3.1 numbers added
  nothing (-3.10e-3), so it was not done. The pooled figure includes seasons v3's inputs were chosen on, so read it as
  optimistic. Script: nhl/review/recap_prior_review.py.
- Review: Model Reviewer PASS WITH CONDITIONS; on the two newest seasons alone -0.67e-3 [-3.41, +2.06] (no sign of
  harm, gain unproven). Start date Dec 26 is the first slate after the merge.
- Posts affected: NHL game recaps from Dec 26. Eric OK: Dec 24, 11:07 PM ET.
- Rolled back if: a recap's puck-drop chance ever differs from that day's card, or the next monthly refinement shows the
  live model worse than with v2 with an interval excluding zero.

## 2026-12-23 · NHL season simulation, playoff strength goalie mix · PR 223
- Change: a team's playoff strength now uses its goalie mix (each goalie's rating weighted by his share of the last 20 starts) in place of tonight's probable starter. Games past each team's next one already used the mix.
- Why: Model Reviewer finding 3. One night's backup start moved a team's whole bracket (goalie input gaps up to 0.07 logit, TOR, STL, NYR, CBJ, COL).
- Evidence: a consistency fix with no fitted parameter. Regular-season playoff odds unchanged on Dec 23 (largest change 0.0 points). Cup odds move up to 0.8 points (UTA 5.5% -> 4.7%, CAR 35.7% -> 36.6%). Tests: tests/test_nhl_season_sim.py, 9 of 9.
- Site: any Cup chance above 25% now carries a caveat line (never tested past 25%; best-record teams won 2 Cups in 20 seasons). Posts must not use a Cup number above 25% until the 2025-26 playoffs are in the backtest. Site only, nothing posted.

## 2026-12-23 · NHL season simulation: playoff rounds backtested, playoff scale kept at 1, end-of-season strength fixed · PR 223
- Change: `PO_SCALE` (a multiplier on every playoff game's log odds) added to `nhl/game/season_sim.py` and the browser copy
  `site/public/app/nhl-sim.js`, exported in playoffs.json, shipped at 1 (no change to any number today). Teams with no
  regular-season game left now get their strength after all of their games (`placeholders()`); before, they entered the
  bracket at 0, an average team, on the last mornings of a season. `--backtest` now also scores playoff series and round
  odds; results file `nhl/game/data/playoff_series.csv` (2021-22 to 2024-25, checked against the standings in the game
  files) with `nhl/game/fetch_playoffs.py` to pull and check it against the NHL API.
- Why: Carolina at 36% to win the Cup on Dec 23 looked hot against history. Question: do the playoff odds run hot?
- Evidence: 60 series from the morning after each regular season: log loss 0.6155 shipped, 0.6931 every series 50/50, 0.6902
  home ice only (shipped better by 0.078 [0.015, 0.140] over whole seasons). Shrinking playoff games toward 50% lost on unseen
  seasons: scale 0.7 worse by 0.0137 per series [-0.004, +0.031] and by 0.0039 per team-round on 16 in-season mornings
  [0.0012, 0.0064 over mornings; -0.0004, +0.0081 over seasons]. Fitted scale 2.0 (top of the grid), 95% likelihood
  interval 0.7 to past 2; leave one season out picked 1.2 to 2 and did not beat 1 (+0.0044 [-0.025, +0.034]). Kept at 1 as a
  judgment call: four playoffs cannot support a sharper playoff, and outside evidence points the other way. Carolina's 36%
  comes from its strength (0.91 in log odds, 0.34 clear of the next team; no team on 20 past mornings was above 0.71).
  Regular-season playoff odds unchanged (Brier 0.0988, the backtest reproduces to four places). Script:
  `python3 nhl/game/season_sim.py --backtest`; report docs/whitepapers/review/nhl-season-sim-backtest.md.
- Posts affected: none. Site only (/nhl/playoffs/, team pages); Eric OK: not needed for the fix; a playoff scale below 1
  (for example 0.7, Carolina 27%) would be a method change against the backtest and is Eric's call.
- Rolled back if: the 2025-26 playoffs (or any later one) added to the backtest make a scale below 1 win on unseen seasons.

## 2026-12-22 · NHL recap: one expected-goals total, empty net left out
- Change: the header, the period totals and the caption facts now leave out shots at an empty net, as the story line, the chances
  table, the goalie table and Deserve to win already did. No model changed.
- Why: one page could print two totals. Golden Knights 4, Hurricanes 1 showed Vegas at 4.65 in the header and 3.45 in the table.
  On Canucks 5, Mammoth 1 the caption facts had Vancouver ahead 2.88 to 2.65; without the empty net Utah led 2.65 to 2.56.
- Posts affected: NHL recaps from the next game on. Recaps already posted stay as they are.

## 2026-12-22 · NFL Deserve to win v2.1 -> v3.0, player credit v2.2 -> v2.3 · PR 198
- Change: Deserve to win deals each team's plays again (house EPA; fumbles, field goals and kickoffs at the league average, tries
  and kneel-downs out) instead of redrawing each possession's ending. The Verdict and the modeled final use the same values.
  Credit: only tacklers on the defense count; the page prints half of a player's win probability added.
- Why: on Bears at Bills the two models on one page named different teams (Bears 74% to deserve it, Bills better in the
  units). Eric, Dec 22: "Models should remain consistent."
- Evidence: 2021 to 2025, predicting a team's rest of season: error 6.613 -> 6.468 points a game, gain 0.146 [-0.033, 0.331]; the
  score itself 6.495. The interval reaches just past zero, so check 1 of the definition of done is not met outright. Replay
  spread 0.88 to 1.00 in eight seasons (1.00 is right). Edge vs. real margin: slope 0.99. Script: nfl/review/play_replay_review.py.
- Review: the Model Reviewer blocked the first build. A touchdown was overpaid by the value of the kickoff after it (edge 1.3
  points too big per score), a fumble erased the whole play, and one game crashed. All three fixed before anything posted; a
  second review passed it with conditions, also closed.
- Trade-off: it follows the score more closely. The winner is under 50% in 8% of 2026 games, against 17% before.
- Posts affected: NFL game recaps from Week 16, new page; Eric OK: Dec 22 2026 (8:45 AM card "Switch to one model", 8:55 AM layout).
  Recaps through Week 15 keep their posted number (nfl/data/deserve_posted_2026.json), on the site too.
- Gate: replay spread 0.85 to 1.15 a season. It was set after seeing the results (first idea 0.90 to 1.10; the fix moved the
  spread from about 1.00 to 0.91, so replays run about 10% too wide and percentages lean a point or two toward 50). One season's
  sampling error is about 0.04. Eric to confirm the range at the January refinement.
- Rolled back if: a season's replay spread leaves 0.85 to 1.15, or its rest-of-season error passes the score's by 0.05 points.

## 2026-12-22 · NBA recap: Deserved to win, a new percentage · PR 185
- Change: the recap replays each possession at league make rates by shot type and distance (free throws at the shooter's
  own rate) and prints how often each team wins, to the nearest 5%. A putback only happens after a miss, and a make is
  given the league's second-chance value (0.38 points). Expected points in this panel come from the same replay.
- Why: Eric asked for the NHL recap's structure on the NBA page. A first version replayed every shot separately, counted
  a miss and its putback as two full shots, and was blocked in review (calibration slope 0.54 [0.34, 0.74]).
- Evidence: 424 games of 2026-27: calibration slope 1.10 [0.82, 1.37], intercept -0.04 [-0.25, 0.17], 223.2 expected
  points a game against 225.4 real. In-sample make rates; season-to-date rates gave 1.06 [0.79, 1.34] before the last fix.
- Known exception: two of four bins miss by more than 5 points (50 to 60% won 47% of 150 games; 70 to 80% won 82% of
  107). Review read it as noise. Recheck at about 600 games.
- Locked: the make rates used to be refitted whenever games were added. Of 226 games through Nov 19, 37 would print a
  different percentage today and 4 would favor the other team. The rates now sit in nba/ref/replay_rates_2026_27.json
  for the whole season (424 games, through Dec 21); a finished game's number cannot move. tests/test_replay_locked.py.
- Posts affected: NBA game recap, new layout; Eric OK: Dec 22 2026. No percentage prints before 50 games are played.
  Tonight card, "Shot quality" row: now averages the recap's own expected margins (was the older shot-by-shot count).
- Rolled back if: at 600 games the slope interval no longer contains 1.

## 2026-12-22 · NHL recap: faceoff chances counted within 10 seconds · PR 173
- Change: the recap graphic and caption facts credit a draw's winner with its shots within 10 seconds (was 20), stopping
  when the other team gets the puck. Goalie shots against are never below saves plus goals allowed.
- Why: over 106,872 draws (2025-26 and 2026-27) the winner's extra xG peaks 4 to 9 seconds after the draw, then levels off.
- Evidence: a counting rule, no fitted model changed. FP-xG, win chance and Deserve to Win are as before.
- Posts affected: NHL game recap, new layout; Eric OK: Dec 22 2026.
- Rolled back if: a recap's faceoff xG is ever higher than that team's total xG.

## 2026-12-12 · NBA models 13-15 v3: injuries and availability · PR 126
- Team rating is now a full-strength rating: each past game's margin is corrected for the players each team was
  missing (models.AVAILABILITY, K_R 0.95). Tonight's absences are charged once, in predict.py (K_T 0.7; gap cap 12
  kept as a guard, never reached). Both fitted on 2017-18 to 2021-22 with ten simulated morning reports per game.
- Player value: Game Score per 48 minutes, this season plus earlier seasons at half weight (nba/availability.py,
  nba/players.py, nba/ref/player_prior_2026_27.csv). The lineup plus-minus half tied Game Score alone on the pooled
  test and was dropped (W_RAPM 0); this season the simpler package is worse than the first pass (+0.0035 [+0.0010,
  +0.0060], 355 games), so the blend is scored again at the Jan 2 run.
- Chance a player sits: ESPN Out or suspended 1 (an open-ended Out after missing his team's last 5+ games 0.86; an
  Out whose comment gives a return date still ahead, or season-ending news, 1 until the date), Day-To-Day 0.45,
  unlisted after k missed games 0.54 to 0.966; roster = players with minutes this season; minutes go down the depth
  chart.
- Season sim: same term per future game; return dates in report comments counted from the day the news first
  appeared and void once the player has played; other absences fade with the streak chances.
- nba-daily fetches the injury report before the season sim. nba/one_number.py checks that the sim and the card print
  one number: a slate game missing from the schedule is a warning; a mismatch re-runs the projection once, and a
  second failure (or a crash of the check) holds only the tonight card in graphics/nba/held/ while the standings and
  the day's data commit and the job ends red. tonight.py logs the other path's chance for every game
  (nba/data/availability_shadow.csv) for the pre-registered forward test.
- Recap header: whole percents; recap facts: pregame margin in whole points. Card notes: whole points per player.
- Replaces the Dec 9 Game Score cost (0.22, 0.5-point floor, 6-point cap, questionable half), kept as the
  AVAILABILITY = False path.
- Tests (2022-23 to Dec 10 2026, 5,278 games, walk-forward, log loss averaged over ten simulated reports):
  -0.0056 [-0.0084, -0.0029] against the current model (each draw excludes a loss); streaks only -0.0038 [-0.0071,
  -0.0006]; 2024-25 worse (+0.0027 [-0.0027, +0.0086]). Calibration item 2 as amended Dec 12 (intercept interval
  contains 0, 5-point bin test kept): 3 of 5 test seasons (current model 1 of 5), an inherited home-edge failure.
  Season sim level with the old one. Workflow replayed verbatim: ESPN up, down and late, a schedule gap, a held card
  and a crashed check all end as designed.
  Review: docs/whitepapers/review/nba-injuries.md (first pass BLOCK; re-review PASS WITH CONDITIONS, all four met).
- Posts affected: tonight card win chances and projected scores, standings PROJ records, recap pregame chance. Eric OK: Dec 29, "Yes, use their new teams" (decision card).
- Rolled back if: the forward test (availability_shadow.csv) shows v3 worse than the Dec 9 path with an interval excluding zero, or one_number.py holds the card two days running.

## 2026-12-12 · NFL season simulation v1.4 -> v1.5 (whole percents; frozen, write-once pick record; download checks; QB value in shadow) · PR 126
- Change: (1) Whole percents: the preview's win chance and the standings' Super Bowl column print as whole percents
  ("<1%" below half a percent), like every other NFL percent. (2) Frozen record: the Wednesday preview's record is
  graded from nfl/data/pick_ledger_2026.csv, never recomputed. Weeks 1-13 are a backtest of the model as it stood
  at launch, Week 14 the lines read off the final Dec 9 graphic, and each later week the lines its preview printed,
  locked the first time it posts live and never changed after (a repost, a re-render or a model change cannot
  rewrite it). New workflow nfl-ledger.yml locks and commits each posted week after the posting run. (3) Download
  fallback: nflverse player files go to a temporary name and replace the old copy only after a complete download
  that passes a header, season and row-count check; every pull has a time limit (45 s, one try, for the shadow);
  a run that falls back says so on stdout and in the JSON. (4) QB value in shadow: new nfl/availability.py prices a
  change of starting quarterback per player (0.13 points plus 64.4 points per EPA per play of gap, refit with every
  input from earlier games). It is OFF for posts (sim.AVAIL = False); the flat 3.3-point rule stays, and the
  shadow lines are stored in each preview's JSON for the monthly scorecard. (5) Definition of done: Eric changed
  REFINEMENT.md item 2 (Dec 12) from a fixed |intercept| <= 0.10 to the noise-aware test (intercept 95% interval
  contains 0, an intercept beyond 0.10 listed as a caveat).
  Data: nflverse injuries, snap_counts, weekly_rosters, stats_player (used only by the shadow).
- Why: Eric (Dec 12) asked how much the models count injuries and each missing player; Model Reviewer verdict
  (C1-C5) and re-review (R1-R4): docs/whitepapers/review/nfl-injuries-reviewer.md, nfl-injuries-rereview.md.
- Evidence: production-like test (starters as games.csv listed them at 10 AM ET Wednesday, 2020-2026, settings
  chosen on 2017-2019): log loss 0.6391 (flat) -> 0.6355, paired -3.6e-3 [-7.3, +0.1] resampling games, [-7.6,
  +0.2] resampling weeks (reviewer, B = 50,000): does not pass, so not shipped. It misses by about 0.1e-3: 23% of
  2,000-draw bootstraps put the game interval below 0. Script: nfl/review/injuries.py; tests:
  nfl/test_availability.py (download checks and time limit, labels, write-once ledger).
- Posts affected: preview record line shows the frozen record (118-75 and 94-83-7 on Dec 12; the v1.4 code would
  print 123-70 and 97-80-7 on the same games). Footer: "Record: Weeks 1-13 replay the model as it stood at launch,
  each week from earlier games only; later weeks are our picks as posted. Spread record is W-L-push." Preview win
  chances and standings Super Bowl odds print as whole percents. No win chance, line or odds value changes
  otherwise (AVAIL off matches v1.4 exactly, same seed). Eric OK: pending (whole percents, record line, footer).
- Rolled back if: the ledger ever disagrees with a posted graphic, a locked week changes, or a failed download
  changes a posted number without the label.
- Shadow review: the monthly scorecard compares shadow lines with posted ones on posted games; the quarterback
  value is proposed again only if it passes the Wednesday-listing test with 2026-27 games added.

## 2026-12-12 · NHL pregame news model, injury report and lineup availability (shadow only, no posted number changes) · PR 126
- Change: no posted number changes. New nhl/game/news.py (ESPN injury report, NHL rosters; goalie sources behind
  flags, off) and nhl/game/availability.py (ice-time skater value, tonight's projected lineup, season lineup
  reference). pregame_v3.slate() computes a news-aware number next to the posted one; tonight.py logs it to
  data/models/nhl_pregame_news_shadow.csv. News job added to nhl-daily-data.yml (11:30 AM and 5:30 PM ET).
- Why: Eric (Dec 12): how much do the models count injuries and each missing player? Production used last game's
  lineup and projected goalies while the backtest used the real ones (definition of done, item 6).
- Evidence: news vs last lineup, test seasons +0.47e-3 [-0.49, +1.49], dev -0.14 [-0.69, +0.44]; production gap
  (last vs actual) -0.64 [-3.07, +1.84]; ice-time value vs offense +0.16 [-0.83, +1.11] test; season reference
  -1.87 [-2.96, -0.74] dev but +1.01 2025-26 and +0.67 test, dropped. Script: nhl/review/injuries_review.py.
- Posts affected: none (pregame_v3.USE_NEWS False). Eric OK: not needed; posting the news number waits for Eric.
- Rolled back if: the news pull fails three days running, or the shadow ledger shows the news number worse than the
  posted one with an interval excluding zero.

## 2026-12-12 · Review process: calibration check is noise-aware · PR 126
- Change: definition of done item 2 (docs/models/REFINEMENT.md) now asks that the calibration intercept's 95% interval
  contain 0 in each test season, in place of a fixed |intercept| <= 0.10 logit. Intercepts beyond 0.10 are still
  listed as caveats; the slope and 5-point reliability bin tests are unchanged.
- Why: a single NFL or NBA season is too small for the fixed bound; both the current and the new injury models failed
  it on seasons where the intercept's interval easily covered 0.
- Evidence: n/a (process). Posts affected: none. Eric OK: Dec 12, by card ("Noise-aware test").

## 2026-12-12 · NHL pregame v3.0 -> v3.1 (fast fixes after the Model Reviewer's BLOCK) · PR 111
- Change: projected starter on the second night of a back-to-back is the most used goalie other than last night's;
  slate() refuses when last night's starter is missing (card falls back to v2); past games that never finished are
  dropped before rest is counted; win chances shown as whole percents on every card, preview and caption (copycheck
  rounds or blocks decimals). New option pregame_v3.SEC_K (extra penalty on secondary inputs), left at 1.0.
- Why: Model Reviewer findings, docs/whitepapers/review/nhl-pregame-v3-reviewer.md. Eric chose "keep v3, fix fast".
- Evidence: back-to-back starter hit rate 21-33% -> 71-81%; production-like log loss +0.16 [-0.53, +0.95] thousandths
  (no measurable change). SEC_K 3 rejected: development seasons +1.84 [+0.03, +3.77] worse; tracked forward from Dec 13.
  Script: nhl/review/pregame_v3_retest.py.
- Posts affected: tonight card and previews show whole percents; posted numbers move about 1 point on back-to-back
  games. Eric OK: Dec 12, by card.
- Rolled back if: the forward test shows the backup projection or v3 worse than v2 with an interval excluding zero.

## 2026-12-12 · Review process: definition of done, Model Reviewer, daily model watch · PR (this one)
- Change: no model changed. Adds a fixed definition of done (docs/models/REFINEMENT.md), an independent Model Reviewer
  role (.claude/agents/model-reviewer.md) that grades every model change against it, and a daily model watch
  (scripts/model_watch.py, .github/workflows/model-watch.yml) that grades posted NHL win chances against results and
  the market and flags problems in the morning content check. tonight.py now logs what it posts to
  data/models/nhl_pregame_ledger.csv.
- Why: Eric (Dec 12) kept finding issues after "polished" reviews because the builder checked its own work against
  an average-only gate. Audit of the Dec 11 slate: v3 was 3 to 10 points more confident than the no-vig market on all
  four games (special teams and back-to-back stacking); season calibration fine (test-season slope 0.88 [0.68, 1.10]).
- Posts affected: none. Eric OK: Dec 12 in chat (the flag and the reviewer); special-teams test held for the Jan 2 run.

## 2026-12-12 · Data sources review · PR 108 (draft)
- Change: new data pull (pull/moneypuck.py, pull/odds.py, .github/workflows/data-pull.yml) and a terms review of the
  ten free sources in docs/data/SOURCES.md. No model changed.
- Why: Eric asked to add the free sources from Rusty Bill's list where they can improve accuracy.
- Evidence: MoneyPuck xG tested in NHL pregame v3 (nhl/review/moneypuck_review.py, docs/whitepapers/review/nhl-moneypuck.md).
  Swap house xG for MoneyPuck's: pooled test log loss +3.0e-3 [+1.0, +5.0] (worse). Add it: +0.1e-3 [-0.5, +0.7] (no gain).
  MoneyPuck 2020-21 as the first season's prior: -0.04e-3 [-0.07, -0.00], too small to justify the credit and terms. v3 unchanged.
- Posts affected: none.

## 2026-12-11 · NHL pregame win chance v2 -> v3 · PR 104
- Change: adds starting goalie GSAx, special teams xG, lineup vs usual (injuries, scratches) and back-to-back to v2's
  5v5 xG rating; refits every game date on all earlier dates.
- Evidence: walk-forward log loss 2026-27 .6513 vs v2 .6574, all seasons .6599 vs .6653; pooled test gain -5.3e-3
  [-8.4, -2.0]; worse on 2025-26 alone (+4.1 [-2.5, +10.6]). Script: nhl/review/pregame_v3_review.py.
- Posts affected: tonight card and previews. Eric OK: Dec 11, by card.

## 2026-12-09 · Upgrades across sports · PR 100
- NBA: one shared rating (models.rating) for recap, card and season sim; injury name matching.
- NHL: pregame v2 (shrink to last season, all earlier games); live win probability with the pregame prior.
- NFL: expected points v2 (regularized); SD_TOTAL 13.5; flat field-goal curve past the minimum; quarterback-change flag.
- Evidence: each beat the old model out of sample with a 95% interval excluding a loss (docs/whitepapers/review/).
- Dropped after testing: NBA sim without decay, NHL points %, NFL rating shock sd 4.

## 2026-12-09 · Error fixes across all 28 models · PR 99
- Fixes found in the full model review (docs/whitepapers/review/<sport>-findings.md). Eric OK: by card.
