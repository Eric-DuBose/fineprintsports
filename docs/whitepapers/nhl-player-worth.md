# NHL player worth (v1)

Code: `nhl/worth/worth.py` (look a player up), `nhl/worth/ratings.py` (the ratings), `nhl/worth/backtest.py` (learning and tests).
Feeds: nothing yet. Meant to replace "Worth at 27" on the on-demand player card (private). Built Dec 26 2026.
**Model Reviewer, Dec 26 2026: skaters pass with conditions, which this version meets. Goalies are blocked, so they get no dollar figure.**

## What it answers

What is one season of this player's play worth, in this season's cap dollars? Eric asked for this next to what he will be paid
(Dec 25 2026). The re-sign model ([nhl-resign-cost.md](nhl-resign-cost.md)) prices his next contract. This one never looks at his
contract, his age discount or an offer he refused.

**Definition.** Worth is the league minimum ($0.85M) plus his share of the cap if pay followed wins: his expected wins above replacement over an 82-game season, times the
price of a win when every team's cap money is spread over every win in the league. The games he is expected to miss are taken out. No figure, and no end of a range, goes above 20% of the cap, the most a
contract may pay ($20.8M; Eric, Dec 26 2026). Players at the limit still differ in wins (McDavid 6.5, Kucherov 4.1). Print it to the nearest $0.1M (Eric, Dec 26 2026; it was $1M), the limit as $20.8M and the league minimum as $0.85M. The extra digit says what the model computed and does not make it more accurate: the range is still several million dollars wide. It describes this season's play and says nothing about a young player's future.

| Skater | Worth 2026-27 | Likely range | Wins above replacement | Rank at position |
|---|---|---|---|---|
| Nikita Kucherov | $20.8M (at the limit) | $14M to $20.8M | 4.1 | 5 of 551 forwards |
| Cale Makar | $20.8M (at the limit) | $12M to $20.8M | 3.9 | 2 of 282 defensemen |
| Evan Bouchard | $20M | $11M to $20.8M | 3.7 | 4 of 282 |
| Jake Guentzel | $15M | $8M to $20.8M | 2.7 | 17 of 551 |
| Drake Batherson | $7M | $2M to $12M | 1.2 | 94 of 551 |
| Pavel Buchnevich | $6M | $1M to $10M | 1.0 | 118 of 551 |

Games through Dec 22 2026.

## Data

Play by play, lineups, penalties and box scores since 2021-22 (`nhl/game/data`), and shifts for the same six seasons (7,103 games; 57 games of
2024-25 have none). This season's shifts come from the official time-on-ice reports. Expected goals (xG) are FP-xG v1, cross-fitted so no shot is
scored by a model that saw it, then scaled so a season's xG equals its goals. A season's xG model may have trained on later seasons; it learns about shot
locations, not players. Contracts are the 501 deals in `nhl/contracts/signings.csv`. Data: NHL.

746 players who left the league before this season have no birth date on file. Leaving it blank would tell the model who was about to
retire, so they get the typical birth date of players with nearby NHL ids, which follow draft order (within a year for 82% of the players we can check).

## Method

**1. Goals added against an average player at his position.** Zero is the average minute at forward or defense.

- *5v5 offense and defense.* Every stretch with the same ten skaters on the ice gives two rows, one per attacking team. The target is xG an hour. The
  columns are the five attackers, the five defenders, home ice, the score, the zone the stretch began in and the season. With $w$ the seconds played,

$$\min_\beta \sum_i w_i\,(y_i - x_i\beta)^2 + \lambda_{o}\lVert\beta^{o}-m^{o}\rVert^2 + \lambda_{d}\lVert\beta^{d}-m^{d}\rVert^2 .$$

  The prior $m$ is what his box score, ice time and age say about him: a line whose weights are learned by regressing the *next* period's 5v5 results on
  this period's box scores. A player with little ice time stays near $m$; one with thousands of minutes moves to what happened on the ice.
- *Power play and penalty kill.* The same regression on special-teams stretches.
- *Finishing and passing.* Goals beyond xG while he is on the ice, from his own goals above xG (pulled toward zero as if he had 40 more xG of average shooting,
  80 for defensemen) and his assist rate. The weights are learned. Passing was not in the plan: adding the assist rate raised the score on unseen
  periods from 197 to 235 at 5v5 and from 63 to 174 on special teams, because good passers create chances better than a shot's location shows.
- *Penalties.* Drawn minus taken, times 0.163 goals: power-play goals minus shorthanded goals per two-minute penalty since 2021-22.
- *Goaltending.* Goals saved above expected per xG faced, with 400 xG of average goaltending mixed in (about three seasons of a starter's work), plus a small term for his share of the starts.

Every strength of pull, memory and weight is the one that best predicted the periods after it. The optimum is flat: the best 5v5 memory (a year-old game counts 70%)
beats 55% and 85% by under 0.2%.

**2. Wins.** Each goal is worth 0.163 wins (+/- 0.004), the slope of wins on goal difference over six seasons of teams. A win costs about 6.1 goals.

**3. Replacement level.** The players any team could have used: 23 or older, and outside the 384 forwards, 192 defensemen and 64 goalies expected to play
the most before the season, who then played anyway. Their results over five test periods are pooled as if they were one player.
Players on deals of $1M or less would be the cleaner group, but the file has 30 of them with 250 hours of ice time, too few to say anything.

| Against the average player | 5v5 offense, goals an hour | 5v5 defense | Penalties an hour |
|---|---|---|---|
| Replacement forward (2,562 hours) | -0.24 | +0.05 | -0.12 |
| Replacement defenseman (2,335 hours) | -0.10 | -0.08 | -0.09 |

A replacement goalie allows 0.019 (+/- 0.033) more goals per xG. A freely available player does not take a star's power-play shifts; the next man up does. So power-play and
penalty-kill time is measured against teammates left out of those units (-0.52 for forwards and -0.76 for defensemen on the power play, -0.46 and -0.09 on the penalty kill).

**4. Dollars.** The 32 teams have $2.70 billion of cap room left after 23 minimum salaries each. The league's players are on pace for 528 wins above replacement. That is **4.9% of the cap a win, or
$5.1M on this season's $104M cap**. The price is refigured each time the ratings refresh, so worth above the minimum adds up to the league's cap money before the 20% limit. The limit trims $24M of $2.70 billion, and we leave it out of the total rather than hand it to other players.

What free agents were actually paid per win, from 302 deals signed from 2024 to 2026, is close to that on average and falls for stars:

| Way to price a win | Per win |
|---|---|
| **Cap money over league wins (used)** | $5.1M |
| All free-agent deals, total dollars over total wins | $5.4M [4.9, 5.9] |
| The same, first-year wins only | $4.8M |
| Free agents at 1.5 wins or more a season (18 deals) | $3.8M [3.1, 4.4] |

A straight line through the free-agent deals ($2.1M plus $2.9M a win) predicts *pay* better than one price a win (root mean squared miss $1.8M against $2.2M on unseen deals). Teams pay ordinary players more per win than stars, and
the maximum contract is part of why. That is a finding about pay. Worth counts every win the same, by definition, and the spread between the four prices is part of the range.

**5. A later season.** `worth(player, 2027)` ages him first. His wins change by -1.4% a year, less another 8.1% for every five years past 27 [5.8, 11.0], plus growth
under 25. This comes from 2,832 comparisons one to three years apart, with everyone who left the league counted as replacement level (22% of players over 33 were gone within two years).
It cuts the error on unseen seasons by 16% against no aging. A later season's range also widens by how far players have strayed from the curve, more for stars (0.6 wins a year at four wins, 0.35 at one). Kucherov in 2027-28 is $21M ($12M to $22.7M, that season's limit) on a $113.5M cap.

**The range** covers what we do not know about his skill, the price of a win (the four ways above) and the zero line (half the gap to the other zero line under Known limits, taken as one standard error). It leaves out injuries and luck.
It is built as an 80% interval and called a "likely range", because the 80% has not been shown to hold for stars. Players landed further from their rating than the regression's own error said, so the skill variance is multiplied by 2.9. With that multiplier set on earlier
seasons only, 77% (offense) and 84% (defense) of skaters' next-season results fell inside their 80% range. For the 60 highest-rated skaters it was 72% on offense and 86% on defense.

**Real signings against the range** (Eric's check, Dec 26 2026). Each skater deal on file, against the worth range he would have had that day, on the cap of the deal's first season. His rating uses only games before the month he signed. The width of the range, the price of a win and the zero line use later data:

| Skater deals | Count | Below the range | Bottom quarter | Middle half | Top quarter | Above | Median pay over worth |
|---|---|---|---|---|---|---|---|
| All | 443 | 1% | 34% | 51% | 9% | 5% | 1.13 |
| Worth $8M or more | 37 | 5% | 24% | 62% | 5% | 3% | 0.85 |
| Paid $8M or more | 52 | 2% | 10% | 50% | 19% | 19% | 1.12 |

Among players the model valued highly, 29% signed in the bottom quarter or below. Among the biggest contracts it was 12%, and 19% landed above the range, mostly young players paid for years to come. Picking deals by size picks high pay, so the second row is the fairer look. A well-centered 80% range would put about 26% there. Spreading a deal over its years, with aging and the average cap, gives 26% too.
Marner, Slavin, Ekholm and Reinhart are among those who signed low.
This shows how teams pay against worth. It cannot show that a worth figure is right, because worth is about play and a signing is about price.

Why the range is wide: for Kucherov, one standard error is $4.7M for his skill, $2.9M for the price of a win and $3.1M for the zero line. The last two move every player together. A range that claims only the middle half of outcomes is about half as wide, and it held for 47% (offense) and 57% (defense) of results.

**On the card** (Model Reviewer, Dec 26 2026): one number and no range, with this fine print: "Worth is our estimate from his play and could be off by several million dollars." At the limit: "Worth is our estimate from his play, held to the most a contract can pay, and could be off by several million dollars."

## Tests

Walk-forward: each season is predicted from ratings made before it, with weights learned from earlier periods only. The 2022-23 weights come from the two halves of 2021-22.
"Pay" is the re-sign model's market price for every player. It stands in for salary, because actual deals on file cover 19% to 44% of skater ice time in the last three seasons and under 1% before that. It learned from 2024 to 2026 deals, which helps it in the earlier seasons.

**Primary test, fixed before any result was seen:** log loss of the home win, one input (the dollars of the players who dressed, home minus away). 5,848 games.
Intervals resample team-seasons, because a team's surprises last all season.

| Known before the season | Log loss | Gain of worth over it [95% interval] |
|---|---|---|
| **Worth** | .6697 | |
| **Pay (pay model's price)** | .6739 | **+0.0042 [-0.0042, +0.0125]** |
| Worth at 27 (the old card figure) | .6738 | +0.0041 [-0.0039, +0.0117] |
| Points a game | .6730 | +0.0033 [-0.0031, +0.0096] |
| Ice time | .6803 | +0.0106 [+0.0000, +0.0213] |
| Last season's goal difference | .6793 | +0.0096 [+0.0020, +0.0170] |
| Home ice only | .6908 | +0.0211 [+0.0084, +0.0343] |

**Worth is ahead of pay on game results and the lead is not proven.** Season by season the gain is +.000, +.005, -.000, +.006 and +.019 (this season, 600 games). The interval includes a small loss, so
it does not pass the house acceptance rule on this test, and nobody should claim worth beats pay at predicting games. With both in one regression, worth carries the weight (0.55 goals per standard deviation [0.34, 0.77]) and pay adds little (0.14 [-0.06, 0.31]).

Secondary tests:

| | Worth | Pay | Worth minus pay |
|---|---|---|---|
| Team seasons: correlation of roster dollars with goal difference (160) | .75 | .62 | +.13 [+.05, +.21] |
| Teams: share of the change in goal difference explained by who came and went | .32 | .24 | +.08 [-.01, +.16] |
| Skaters: correlation with his own 5v5 xG results that season (4,558) | .37 | .28 | +.09 [+.07, +.12] |
| The same on actual goals | .26 | .21 | +.05 [+.02, +.07] |
| Skaters who changed teams, xG (806) | .27 | .14 | +.13 [+.07, +.19] |
| Skaters who changed teams, goals | .21 | .17 | +.04 [-.01, +.09] |
| Skaters whose real salary is on file, xG (687) | .33 | .17 (salary) | +.16 [+.08, +.22] |
| The same on actual goals | .25 | .17 (salary) | +.08 [-.00, +.14] |

A skater's own results come from a separate light regression on that season alone. Worth is built partly from the same kind of measurement, so the goals rows are the fairer ones. Points a game does nearly as well there (.23 on goals).
Actual salary was tested on players only. Too few lineups have every salary on file to test games. The lead over salary on actual goals is not proven: its interval touches zero.

**Do projected goals show up on the scoreboard?** Yes: 1.12 goals per projected goal [0.90, 1.36], and the interval contains 1 in each of the five seasons (1.07, 1.31, 0.95, 0.93, 1.46).
Every part therefore counts once. Letting the data set six separate weights did worse on unseen games (squared error 6.388 against 6.368).
Special teams has a slope of -0.8 [-2.2, 0.7] once 5v5 offense is in the regression, because the same players drive both. Against special-teams goals alone the Model Reviewer measured 1.05 [0.71, 1.39], so it stays.
Goaltending is 0.8 [-0.2, 1.9], so we have not shown that the goalie part predicts results.

**How repeatable is each part?** One season's results against the next.

| | Forwards | Defensemen |
|---|---|---|
| 5v5 offense | .50 [.43, .57] | .43 [.34, .51] |
| 5v5 defense | .34 [.28, .40] | .32 [.24, .38] |
| Finishing | .22 [.17, .27] | .01 [-.11, .13] |
| Penalties | .48 [.41, .54] | .48 [.40, .56] |

Goalies: .10 [-.02, .21]. Defense is real with six seasons on hand. The preseason defense rating predicted the next season at close to face value for both positions, and rating defense from box scores alone cost 15% of the
model's 5v5 score. It is still the noisier half: about two thirds as repeatable as offense for forwards.

## Goalies, second try (Dec 27, 2026): still blocked

A version that read the whole record back to 2005-06 (saves above the league's average rate before shot data starts) and learned its pull from every season before the one rated did better, not well enough:

| Next-period goals saved above expected, five test periods | In use | Second try |
|---|---|---|
| Real effect per projected goal (1 is right) | .63 [.16, .94] | .80 [.43, 1.07] |
| Squared error removed against calling everyone average | 1.7% [-3.8, 7.0] | 3.2% [-0.7, 7.4] |
| Log loss gained by adding goalies to skaters | -.0004 [-.0033, .0026] | +.0003 [-.0022, .0029] |

The Model Reviewer blocked dollars again. Two of the five periods miss a slope of 1, the settings that would run now were never tested forward, and for a goalie above $3M the likely range is about $5.6M either way. The skater aging curve also runs too kind to goalies: they kept .89 [.75, 1.01] of what it expects.
The game test cannot settle it soon. The gain a good goalie rating should give is about .0008 in log loss against an interval of .0025 either way, so it needs around ten times the games.

What happens next: a simpler version (a season losing 30% a year, 400 expected goals of average play mixed in, no term for his share of the starts) was frozen on Dec 27 in `goalie_candidate.py`. It scored 1.14 [.64, 1.49] and 3.9% [0.7, 7.3] on the same periods, but it was picked after seeing them, so only games from Dec 27 on count, graded once after the regular season. Half a season may not settle it: replayed on five earlier half seasons it failed once and fell short once more. If so, the same rule is frozen again before 2027-28 and the two are pooled. It also needs an aging curve of its own. The ratings in use have not changed.

## Sense check

Top 25 skaters by worth: McDavid, Jack Hughes, Draisaitl, Quinn Hughes, MacKinnon, Kucherov, Celebrini, Matthews, Makar, Hutson, Marner, Robertson, Eichel, Bouchard, Pastrnak, Fox, Hagel, Kaprizov, Werenski, Heiskanen, Boldy, Matthew Tkachuk, Dahlin, Aho, Guentzel.
The first nine are at the $20.8M limit. Bottom among regulars: Chiarot, Goodrow, Dellandrea, Elias Pettersson (the defenseman), Benoit, Sillinger, Buium, Levshunov, Dvorsky, Josh Anderson.

What a sharp fan would question:

- *MacKinnon and Kucherov rate below average on defense* (-3.9 and -3.2 goals). Their teams give up more chances than usual with them on the ice. They create far more.
- *McDavid and Kucherov carry the same dollars* because of the limit. McDavid adds 6.5 wins and Kucherov 4.1.
- *Bedard at about $6M* comes from a rating of nearly seven goals below average on defense.
- *Hagel at $18M* (3.4 wins) comes mostly from on-ice results beside strong linemates. The regression separates them only as well as six seasons of shifts allow.
- *Buium and Levshunov are near the bottom.* They are young defensemen whose teams were outchanced with them on. It says nothing about their future.

917 players have played this season and teams carry 736, so the minimum salaries counted for all of them add up to more than the 32 rosters would. Above the minimum, worth equals cap money. The projected games add up to 12.0 forwards, 6.0 defensemen and 0.98 goalies a team a night.

## Known limits

- **Who counts as a replacement player matters most.** `python3 nhl/worth/worth.py --replacements` prints the choices side by side:

| Replacement players are | Per win | A full team of them wins | Kucherov | Makar | Bouchard | Guentzel | Batherson | Buchnevich |
|---|---|---|---|---|---|---|---|---|
| **23 or older, outside the top 12F/6D/2G a team before the season (used)** | $5.1M | 25 of 82 | $20.8M | $20.8M | $19.9M | $14.7M | $7.0M | $5.7M |
| The same at any age | $4.9M | 24 | $20.8M | $20.4M | $19.7M | $14.2M | $6.8M | $5.6M |
| Outside the top 12F/6D/2G after the season, by ice time | $3.2M | 14 | $15.7M | $15.0M | $14.6M | $11.3M | $6.2M | $5.4M |

  The after-the-season line picks players partly because they played badly or got hurt, which a team can't know when it needs a fill-in. The first line has a weakness of its own: some of its fill-ins won a regular job, which lifts it. Real teams with regulars have finished near 25 wins, and the worst since 2021-22 won 19 (San Jose, 2023-24). The true line probably sits between the first and the third, which would lower the prices of stars. We keep the first, because it uses only what a team knows when it needs a fill-in. Each range reaches the third line's figure.
- **Goalies are not ready.** One season's results barely repeat in the next. The Model Reviewer measured .58 goals of real effect per projected goal [.06, .92], so the ratings are overconfident, and adding goalies to skaters made game forecasts no better (-0.0004 [-0.0036, +0.0028] log loss).
  Goalies stay in the league total and in the tests, and `worth()` returns no dollars for them. Next step: a stronger pull toward average, then a slope that passes and a gain on games.
- **Price of a win.** Free-agent deals ran $4.3M on one and two-year terms and $6.0M on longer ones. The file leaves out most deals under $1M.
- Teammates who always play together are hard to tell apart. Empty-net goals, 3-on-3 and 4-on-4 are not credited. Faceoffs, leadership and playoffs are not in it.
- Teammates of a missing star take some of his 5v5 minutes too; the model, like others of its kind, hands them all to a replacement.
- A few minor settings are ours: 23 as the age floor, box scores losing half their weight a year, five games of a small role mixed into short records, and the light penalties on the ice-time and goalie lines. Memories of .3 and .7 for the box score, and other values for the short-record settings, moved the score by under 0.3%.
- Wins are counted over 82 games and this season has 84, so they read about 2% low. The dollars do not change, because the price is set on the same games.
- The range was checked on 5v5 results. There is no way to check it on dollars.
- Makar's rating leans on his box score more than on his on-ice results. All signing-day ratings use a zero line learned from later seasons.

## What was tried

Settings picked inside the walk-forward loop: 144 combinations for 5v5, 108 for special teams, 24 for finishing, 24 for goalies and 11 pulls for each box-score rate. Compared by hand, always on how well they predicted later periods and never on
worth against pay: 10 versions of the 5v5 and special-teams design, 6 short-record settings, 5 versions of finishing and passing, 4 ways of grouping part weights at 8 strengths, 3 goalie feature sets, 6 replacement groups plus 2 for special teams, 3 aging curves, 5 price shapes and 3 ways of counting a deal's wins.
Losers: free part weights, goalie age, a bent price curve, score and age columns on special teams (no gain, kept for symmetry). The primary test was run seven times as the code was rewritten and two faults were fixed, the last with the 20% limit in place, which moved the gain from +0.0036 to +0.0042 (a later season's zero line in the first test season; zero lines that moved between seasons in the aging sample). Before the limit the gain moved between +0.0029 and +0.0036
and the interval included zero every time.

## Keeping it current

`python3 nhl/worth/worth.py --build` rereads this season's games from committed files (the shift reports in `nhl/holiday/data` and the daily ones in `nhl/shadow/data/shifts`) and rewrites `data/players.csv` in under a minute. It gives the same numbers as the full
learning run to within 0.003 goals. Finished seasons are stored as regression sums in `data/past.npz` (4 MB), so raw shifts are not needed. Each summer, relearn the weights: `python3 nhl/worth/backtest.py --learn DIR`, where DIR holds `shifts_<season>.csv.gz` from the NHL shift-chart
feed. That takes about five minutes. The raw shifts are kept out of the repo.
`python3 nhl/worth/worth.py --backtest` reruns every test above from the committed test files.
