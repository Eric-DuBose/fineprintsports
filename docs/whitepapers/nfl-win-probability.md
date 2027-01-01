# FP-WP: house NFL win probability

Version 3.2 (December 29, 2026: the late model is fit a second time for a team in the lead; the other fitted models are unchanged from 3.0). Registry entry 23. Code: `nfl/wp_model.py` (`feats`, `fit`, `apply`,
`train`), swing-play selection in `nfl/recap.py` (under "Key swings") and `stalled_before_try`. Review scripts: `nfl/review/wp_review.py`,
`nfl/review/wp_improve.py`, `nfl/review/upgrades.py wp`.

## Summary

FP-WP gives the offense's chance of winning before every snap and kickoff, from the score, the clock, the house
expected points of the snap and the closing point spread. It draws the swing chart on every recap and sets each play's
win probability added (WPA), which picks the swing plays and half of the Player of the Game score. Refit without each
test season, it beats nflverse's model without the market and a score-and-clock model by a wide margin (Brier 0.1579
vs 0.1713 and 0.1729 on 2026). It loses narrowly to nflverse's market-informed `vegas_wp` in every season tested,
by 0.002 to 0.003 in Brier. Until December 9, 2026 a game with no spread in the data was treated as a pick'em, which could
move its chances by up to 40 points; now that game's recap is held. WPA adds up to the result exactly.
On December 9 the house EP model was retrained (EP paper, candidate B) and FP-WP was refit on it; on seasons neither
model saw, the refit scores the same as before within 0.0002 Brier.

## What it feeds

* Recap swing chart ("How it swung"), the numbered swing plays and their before and after percentages, the hero
  callouts "SWING ON ONE SNAP" and "LOW POINT", the upset rank, the turning-point caption, the garbage-time weight and
  WPA in player credit (see the player-credit paper).

## Data

nflverse play-by-play 2016 to 2026 with the closing spread from the nflverse schedule; 30,005 test states in 2026
through Week 13 with a nflverse benchmark. Labels: the offense won; ties are dropped.

## The model

For each snap or kickoff $k$, with offense score difference $s_k$, share of regulation elapsed
$e_k = 1 - t_k/3600$ ($e_k = 1$ in overtime), house expected points $\mathrm{EP}_k$ (kickoffs use the league-average
value of a kickoff for the receiving team, 1.117 points with either EP model), and pregame spread for the offense $v$,

$$W_k = \Pr(\text{offense wins} \mid x_k),\quad x_k = \big(s_k,\ s_k + \mathrm{EP}_k,\ s_k e^{4 e_k},\ v e^{-4 e_k},\ v,\ e_k,\ t_k,\ h_k,\ \text{half},\ \text{OT},\ \text{down},\ \text{distance},\ \ell_k,\ \tau^o_k,\ \tau^d_k,\ r_k,\ \kappa_k\big).$$

$s_k + \mathrm{EP}_k$ is the expected score difference, $s_k e^{4e_k}$ is the diff-time ratio, $v e^{-4e_k}$ a spread
term that fades with the clock, $t_k$ and $h_k$ game and half seconds left, $\ell_k$ yards to the end zone, $\tau$ the
timeouts, $r_k$ whether the offense receives the second-half kickoff and $\kappa_k$ a kickoff flag. The estimator is a
histogram gradient-boosted classifier (300 trees, 15 leaves, at least 2,000 states per leaf, L2 penalty 1) with
monotone constraints: $W$ cannot fall when $s$, $s + \mathrm{EP}$, the diff-time ratio or either spread term rises.

The home team's chance is $W^H_k = W_k$ when the home team has the ball and $1 - W_k$ otherwise, and

$$\mathrm{WPA}_k = W^H_{k+1} - W^H_k, \qquad W^H_{K+1} = \mathbf{1}\{\text{home won}\} + \tfrac12\mathbf{1}\{\text{tie}\},$$

so $\sum_k \mathrm{WPA}_k = W^H_{K+1} - W^H_0$ exactly. Extra points and two-point tries fold into the scoring play.

Why: Lock and Nettleton (2014) showed tree ensembles on score, time, field position and the spread predict NFL win
probability well; Baldwin's nflfastR model introduced the diff-time ratio and the decaying spread term, and uses
gradient boosting with monotone constraints so a team never loses win chance by scoring. Brier (1950) scoring and
log loss are the standard proper scores for such forecasts.

## Assumptions

* The closing spread is the only team-strength information. It is known before kickoff, so using it is not leakage,
  but FP-WP inherits the market's view.
* One model for all overtime rules. The regular season moved to the playoff rule (both teams possess) in 2025; the
  training data is mostly the older rule.
* States are exchangeable across seasons 2016 to 2025.

### The last 10 minutes (v3)

A second classifier of the same kind (150 trees, 15 leaves, at least 1,000 states per leaf, L2 1) is trained only on states
with 12:00 or less left in regulation, from 2006 on. It has all the inputs above plus four:

* $a_k$, the chance the next score of the half puts the offense ahead, counting a tie as half ($W$ cannot fall when it rises);
* the chance the next score ties the game;
* the seconds left after the offense kneels on every down before fourth (3 per kneel, plus 40 for each kneel the defense has
  no timeout to stop);
* the seconds left, signed by who leads.

The full-game model stands alone to 12:00, the late model alone from 10:00, and between them the two are blended in a straight
line. Overtime uses the full-game model.

**Kneel-out rule.** Inside 2:00, a leader who can run out the clock by kneeling before fourth down gets at least 99.9%. The
rule needs one yard of room behind the line for each kneel. From 2006 to 2026, leaders by 8 or fewer in that spot won all
1,553 games.

**Why.** Before every snap FP-WP reads the score plus the expected points of the drive. Down 7 with 1st and goal at the 7 that
comes to about down 1, but a touchdown and extra point there only tie the game. On December 26 the recap gave Minnesota 54% in
that spot with 1:52 left (nflverse 38%). v3 gives 46%.

### Field goal tries (v3.1)

Before a field goal try the win chance is not read off the trees. It is

$$W_k = \pi(d)\,W^{\text{make}} + (1 - \pi(d))\,W^{\text{miss}},$$

where $\pi(d)$ is the house make chance at distance $d$ (yards to the end zone plus 18). Each $W$ is this same model's value 4
seconds later: a kickoff to the other team after a make, or their ball at the spot of the kick (their 20 at worst) after a miss.
A try that ends the first half is valued at the second-half kickoff. One that ends the game is a win or a loss, and a tie is an
even split of who gets the ball first in overtime. In overtime, a make that breaks a tie wins if the other team has already had
the ball. From 60 yards, $\pi$ is the lower of the house curve and a curve that only falls with distance, because the house
curve flattens near 50% and kickers made 13 of 41 from 63 or more (2019 to 2026).

**Why.** The Giants at Lions recap on December 28 printed the Lions' own made 37-yard field goal as 92% to 85%. The value after
the kick matched history; the value before it was too high. From 2019 to 2026 the trees lowered the kicking team's chance by
more than a point on 1,851 of 7,139 made field goals. v3.1 does so on 17. v2.3 has the same fault.

**Posted games.** 2026 games played before December 28 keep v2.3. The December 28 game (Giants at Lions) was first posted on v3.0;
its recap was replaced on December 29 with one on v3.1. Games from December 29 to 31 use v3.2, and games from January 1, 2027 on use v3.3.

### A second late fit for the leader (v3.2)

A win chance that is right does not move on average over all third downs, good and bad together. In v3.1, late third downs inside
the 35 with the offense up 1 to 5 moved it −1.9 points on average (2019 to 2026, 518 snaps), so the chance before the snap was
too high. Every other late group of third downs we checked balanced to within its interval.

The late model is fit again (`fit_late2`) on what followed each snap as well as on who won. For snap $k$ of a game with $n$ late
snaps, from the home team's side,

$$T_k = (1-\lambda)\,W_{k+1} + \lambda\,T_{k+1}, \qquad T_n = \mathbb{1}[\text{home team won}], \qquad \lambda = 0.9,$$

where $W$ is v3.1's value, with field goal tries priced as above. $T_k$ is a chance, so each snap enters the classifier twice, as a win with weight
$T_k$ and a loss with weight $1 - T_k$. The result is the average of three fits (300 trees, 31 leaves, at least 600 weighted rows
per leaf, 40% of the inputs at each split). It is used only when the offense leads. Tied and trailing teams keep the first fit.

### Run down and kick (v3.3)

In the last 2:00 of regulation, an offense that is tied or down 1 or 2 always has a plain plan: kneel on every down before fourth,
then try the field goal. Its win chance is never set below what that plan is worth,

$$W = \max\left(W^{\text{trees}},\ W_k(d + n,\ t)\right),$$

where $W_k$ is the field goal value above, $n$ is the number of kneels left (one yard lost on each) and $t$ is the seconds left after
them (3 per kneel, plus 40 for each one the defense has no timeout to stop, and never less than 3). On fourth down the kick comes at once. In this plan a
try past 70 yards never goes in: the longest make since 2006 is 68 yards, and the house curve still gives 29% at 70. Nothing here is fitted. Down 3 is left out because a make only ties the game.

**Why.** Ravens at Bengals on December 31: tied, 1:00 left, Ravens ball at the Bengals 28, no Bengals timeouts. v3.2 gave the Bengals 37%
and the recap printed it. Kneeling and kicking from about 49 yards left them about 20%.

## Validation

### v3.3 against v3.2, paired

Log loss on the snaps the rule covers, v3.3 minus v3.2, 2010 to 2018, each season left out of every fit, 95% intervals from whole games.

| Snaps | Snaps, games | Won | v3.2 said | v3.3 said | v3.3 minus v3.2 |
|---|---|---|---|---|---|
| First three downs: pre-registered, committed before the only run | 2,184, 393 | 58.3% | 59.0% | 60.0% | −.0046 (−.0085 to −.0004) |
| All covered snaps, after two edge-case fixes | 2,366, 394 | 56.8% | 57.7% | 58.7% | −.0043 (−.0080 to −.0004) |
| Only the snaps the rule raised, after the fixes | 344, 163 | 79.7% | 73.5% | 80.1% | −.0293 (−.0536 to −.0017) |

The pass is thin. Leaving out any one of 2016, 2017 or 2018 makes the first interval include zero, and tied teams alone are not proven (−.0030,
−.0074 to +.0020). The idea came after looking at 2019 to 2026, where the gain was larger (−.0113, −.0187 to −.0030, Model Reviewer).
On these snaps nflverse's model is still better than ours. Covered snaps still miss the calibration check in 2011, 2022 and 2025.

**The pregame line late in games.** We also tested whether the line counts too much there. On one-score snaps in the last 12:00 of 2010 to
2018, adding the line to our own number gave a coefficient of +0.002 (−0.024 to +0.026), so no effect was found. That does not rule out a
small one: with a favorite of 7 or more down 4 to 8 in the last 7:00 there are 79 games, and we said 36.5% against 34.4% won
(error −8.6 to +12.7 points).
Scripts: `nfl/review/wp_rundown.py`, `nfl/review/wp_late_line.py`.

### v3.2 against v3.1, paired

Log loss in the last 10:00, ×10⁻⁴, v3.2 minus v3.1, 95% intervals from 2,000 draws of whole games.

| Seasons | What they were used for | v3.2 minus v3.1 | nflverse minus v3.1 |
|---|---|---|---|
| 2019 to 2022 | picking the settings, among 14 | −6.7 (−13.1 to −0.8) | |
| 2023 to 2026 | checking them, then picking leaders-only | −5.5 (−10.7 to −0.7) | |
| 2010 to 2018 | nothing; test and pass mark committed before the only run | −5.2 (−8.9 to −1.5) | −55.4 (−79.4 to −31.5) |

Late third downs inside the 35, up 1 to 5, average move in points: 2010 to 2018, v3.1 −2.4 (−2.8 to −1.6), v3.2 −1.1 (−1.6 to −0.4),
nflverse +0.3 (−0.2 to +0.7).

The 2010 to 2018 test leaves each season out of every fit but trains on later seasons. Trained only on earlier ones, the
gain is −4.2 (−8.3 to +0.15), which does not rule out a small loss. Most of the gain is in 2010 to 2014. Using the second fit
for every team was even on 2023 to 2026 (−7.1, −20.9 to +6.6), so it was not used.
Scripts: `nfl/review/wp_step.py`, `nfl/review/wp_step_fresh.py`.

### v3.1 against v3.0, paired

`python nfl/review/wp_kicks.py`, walk-forward, 2019 to 2026. Only snaps with a field goal try differ. Log loss; differences are
v3.1 minus v3.0 with 95% intervals from 2,000 draws of whole games.

| Tries | Snaps | Won | v3.0 said | v3.1 said | v3.0 | v3.1 | nflverse | v3.1 minus v3.0 |
|---|---|---|---|---|---|---|---|---|
| All | 8,580 | 55.9% | 56.4% | 56.1% | 0.4852 | 0.4798 | 0.4721 | −0.0054 (−0.0080 to −0.0029) |
| Q1 to Q3 | 6,211 | 52.3% | 53.2% | 52.7% | 0.5378 | 0.5351 | 0.5250 | −0.0028 (−0.0053 to −0.0005) |
| Last 10:00 | 1,684 | 66.3% | 65.9% | 66.1% | 0.3237 | 0.3113 | 0.3118 | −0.0124 (−0.0191 to −0.0053) |
| Last 5 seconds, tied or down 1 or 2 | 141 | 85.1% | 73.7% | 84.4% | 0.3654 | 0.2969 | 0.2969 | −0.0686 (−0.1121 to −0.0204) |
| Overtime | 90 | 83.3% | 75.7% | 82.6% | 0.4438 | 0.3870 | 0.3731 | −0.0568 (−0.1162 to +0.0120) |

It is better in all eight seasons, though only 2023 clears zero alone. Applying it to every quarter and to overtime was settled
after seeing these results, and the 60-yard threshold was picked on the same seasons. From 58 yards no gain is shown (+0.0085,
−0.0066 to +0.0235). The model also knows a kick is coming, which nflverse does not. The tables below and
`wp_validation.json` score the trees without this step.

### v3 against v2.3, paired

`python nfl/review/wp_late.py`. Each season is scored by pieces fit only on earlier seasons. Log loss; differences are v3 minus
v2.3 with 95% intervals from 2,000 draws of whole games.

| 2023 to 2026 | States | v2.3 | v3 | nflverse `vegas_wp` | v3 minus v2.3 | v3 minus nflverse |
|---|---|---|---|---|---|---|
| Whole game | 169,246 | 0.4593 | 0.4582 | 0.4516 | −0.0010 (−0.0017 to −0.0003) | +0.0067 (+0.0028 to +0.0106) |
| Last 10:00 | 32,112 | 0.2868 | 0.2817 | 0.2754 | −0.0051 (−0.0087 to −0.0016) | +0.0063 (+0.0029 to +0.0096) |
| Last 5:00, one score | 10,461 | 0.4539 | 0.4423 | 0.4303 | −0.0115 (−0.0195 to −0.0038) | +0.0121 (+0.0067 to +0.0177) |
| Same, without 2023 | 7,660 | 0.4544 | 0.4474 | 0.4374 | −0.0070 (−0.0155 to +0.0013) | +0.0100 (+0.0037 to +0.0159) |

**How it was chosen.** The inputs, settings and 2006 start were picked from about 40 variants on 2019 to 2022. The scope (late
snaps only), the kneel rule and the blend were settled after 2023 to 2026 had been scored, so the gain above is probably
somewhat flattering. The tuning seasons lean the same way without settling it (last 5:00, one score:
−0.0079, −0.0187 to +0.0028). The clean test is games from December 28, 2026 on.

**Calibration (December 27).** In the last 5:00 of one-score games the slope interval contains 1 and the
intercept interval contains 0 in every season. Over the whole game 2024 misses on the intercept (−0.043, −0.080 to −0.018), and
bins in 2025 and 2026 are off by 5.3 and 6.5 points against a limit of 5. v2.3 misses in the same places.

The tables below are the December 9 review of v2.3, whose full-game model v3 still uses.

Every test season is scored by models that never saw it (`python nfl/review/wp_review.py`, rerun December 9 with the
shipped EP setting): for 2023 to 2025 the EP model is refit on the four seasons before and FP-WP on 2016 through the
season before; 2026 uses the deployed pickles (EP fit 2022 to 2025, FP-WP fit 2016 to 2025). The same states are
scored by every model. Only the two FP-WP columns depend on EP, so only they changed.

| Season | States | FP-WP | nflverse `vegas_wp` (market) | nflverse `wp` (no market) | FP-WP without spread | Score and clock only |
|---|---|---|---|---|---|---|
| Brier | | | | | | |
| 2023 | 44,763 | 0.1530 | 0.1499 | 0.1593 | 0.1607 | 0.1638 |
| 2024 | 44,432 | 0.1385 | 0.1364 | 0.1570 | 0.1577 | 0.1601 |
| 2025 | 43,514 | 0.1600 | 0.1581 | 0.1721 | 0.1720 | 0.1742 |
| 2026 | 30,005 | 0.1579 | 0.1552 | 0.1713 | 0.1695 | 0.1729 |
| Log loss | | | | | | |
| 2023 | | 0.4619 | 0.4514 | 0.4750 | 0.4788 | 0.4863 |
| 2024 | | 0.4210 | 0.4155 | 0.4635 | 0.4647 | 0.4705 |
| 2025 | | 0.4789 | 0.4728 | 0.5070 | 0.5084 | 0.5152 |
| 2026 | | 0.4761 | 0.4690 | 0.5047 | 0.5018 | 0.5096 |
| AUC | | | | | | |
| 2023 | | 0.860 | 0.865 | 0.848 | 0.845 | 0.838 |
| 2024 | | 0.885 | 0.890 | 0.851 | 0.849 | 0.844 |
| 2025 | | 0.848 | 0.850 | 0.821 | 0.821 | 0.817 |
| 2026 | | 0.851 | 0.856 | 0.823 | 0.828 | 0.821 |

A coin flip scores 0.25 and 0.693. Before the refit FP-WP scored 0.1529, 0.1387, 0.1600 and 0.1579 Brier in 2023 to
2026. The 2025 number in `wp_validation.json` (0.1597) uses an EP model that had seen 2025; the clean refit gives
0.1600, so the leak still does not matter.

### The refit, paired

`python nfl/review/upgrades.py wp` refits both EP settings on the four seasons before each test season and FP-WP on
each from 2016 through the season before, then scores the same states. Differences are new minus old per state, with
95% intervals from 2,000 bootstrap draws resampling games.

| Test season | States | Brier, old EP | Brier, new EP | Brier difference (95% interval) | Log loss difference (95% interval) |
|---|---|---|---|---|---|
| 2024 | 44,432 | 0.13845 | 0.13846 | +0.00001 (−0.00014 to +0.00017) | +0.00004 (−0.00037 to +0.00049) |
| 2025 | 43,514 | 0.16009 | 0.15994 | −0.00015 (−0.00042 to +0.00010) | −0.00037 (−0.00100 to +0.00027) |
| 2026 | 30,005 | 0.15790 | 0.15793 | +0.00002 (−0.00019 to +0.00024) | +0.00027 (−0.00034 to +0.00087) |
| Pooled | 117,951 | | | −0.00004 (−0.00017 to +0.00008) | −0.00005 (−0.00037 to +0.00026) |

A tie. The interval does not exclude a loss, but the worst end (0.0002 Brier) is a tenth of the gap to nflverse and a
twenty-fifth of the gate's allowance. FP-WP reads the EP model, so it was refit together with the EP change that did
pass its own test.

By part of the game, 2026 Brier (FP-WP vs `vegas_wp`): first three quarters 0.1791 vs 0.1762; fourth quarter 0.1007
vs 0.0981; last five minutes 0.0837 vs 0.0823; overtime (207 states, 12 games) 0.1341 vs 0.1339. In the fourth quarter
FP-WP without the spread does slightly better than FP-WP in 2023 and 2026 (2026: 0.0987 vs 0.1007).

Overtime by season (Brier, FP-WP vs `vegas_wp`): 2023, 0.334 vs 0.262 (236 states); 2024, 0.141 vs 0.150;
2025, the first season under the new regular-season rule, 0.166 vs 0.181 (261 states, 15 games); 2026, 0.134 vs 0.134.

Calibration, 2026:

| Predicted (bin mean) | States | Observed |
|---|---|---|
| 0.038 | 4,408 | 0.052 |
| 0.149 | 2,829 | 0.189 |
| 0.251 | 2,898 | 0.254 |
| 0.349 | 2,345 | 0.350 |
| 0.450 | 2,347 | 0.435 |
| 0.551 | 2,299 | 0.537 |
| 0.649 | 2,676 | 0.669 |
| 0.750 | 2,842 | 0.757 |
| 0.850 | 2,959 | 0.794 |
| 0.962 | 4,402 | 0.930 |

The model is too sure of itself at both ends: states it puts at 85% won 79% of the time. The opening kickoff differs
from `vegas_wp` by 2.6 to 3.0 points on average in each season.

## Sanity checks

* Telescoping: on all 193 games of 2026, the opening home chance plus the sum of WPA equals the result to within
  $2.2 \times 10^{-16}$; every game ends at 1, 0 or ½.
* Range: every 2026 value is between 0.00002 and 0.99999.
* The two teams' chances add to 1 by construction (the home chance is defined from the offense's).
* Missing spread: setting the spread to missing on 2026 moves the opening chance by 16.8 points on average and up to
  39.9, and every state by 8.7 points on average.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| W1 | could publish wrong | `wp_model.py` 49 and 89 to 91 | A missing spread becomes 0 (pick'em) with no warning. `apply` tries `raw/games.csv` first, but a live game whose line is missing there too gets a chart that ignores the market, up to 40 points off at kickoff. | fixed Dec 9: `apply` never fills a missing spread with 0. With `missing="raise"` (the default) it raises `NoSpread`; season scoring (`refresh.py`) uses `missing="skip"`, which leaves only that game without win probability and prints a warning, `recap.py` then stops with "HOLD: ... no pregame spread", `run.py` prints "<game>: HELD, ..." and exits 1, and `live.py` logs the hold and drafts nothing, so the other games of the window still go out. No 2026 game is affected today |
| W2 | validation reporting | `wp_model.py` 124 to 134 | The 2025 validation uses an EP model trained on 2022 to 2025. Measured effect: 0.0002 Brier. | documented |
| W3 | inherited | `models.py` | The EP faults in the EP paper (E1) enter FP-WP through $s + \mathrm{EP}$. | fixed Dec 9 with E1: EP retrained, FP-WP refit on it (`validate.py --retrain`: all FP-WP gates pass) |
| W4 | cosmetic | `nfl/validate.py` 37 to 46 | The FP-WP gate reads the saved JSON and does not recompute unless `--retrain` is passed, so a weekly run checks last month's numbers. | fixed Dec 9: every run adds "2026 to date, saved model", scored from the rescored season file with the same gates (today 192 games, Brier 0.1579 vs 0.1552, AUC 0.851, gap 0.058, pass) |

## Limitations

* FP-WP loses to the market-informed public model by 0.002 to 0.003 Brier every season.
* Overconfident above 80% and below 20%.
* Third downs in field goal range late are still about 1 point too high on average for a leader by 1 to 5 (2.4 in v3.1, 2010 to
  2018). A failed play there before a try costs 5.2 points on average, against 2.2 by nflverse. The recap does not
  list a play that cost the offense when its own field goal try came next (`stalled_before_try`). In the
  236 games of 2026 that takes out 24 listed swings in 23 games and most of them are more than 5 points bigger than nflverse's
  spread-based number (18 of 25, all 239 finals). v3.0 would have listed 7 such plays. Sacks in the same spot stay listed,
  with one exception: in the last 12:00 with the offense ahead by 1 to 5. From 2019 to 2026 only 15 sacks fit that, overstated by 6.2 points
  on average against nflverse (95% interval 3.5 to 8.6). The range was chosen after seeing the Lions game, and it will sometimes hide a
  real swing: 3 of the 8 biggest were also over 8 points by nflverse. The dip still shows on the chart and in player credit. When it is bigger than every listed play, the
  recap calls its top play "a key play", never the biggest. The rule can also hide a real one: Cowboys against
  the Ravens, third down with 0:14 left, −13 points by nflverse.
* 306 of 9,706 touchdowns worth 7 or 8 points still lower the scoring team's chance by more than a point, 32 of them by more than
  5. Usually the snap before, close to the goal line, was rated too high.
* Fourth downs outside the 35 with the offense up 1 to 5 late: the chance now drifts up 0.5 to 0.9 points on average.
* Fourth-down snaps wiped out by a penalty before a try still use the trees.
* The make chance drops from 60% to 53% between 59 and 60 yards. A kick that forces overtime can still dip (worst 8 points),
  because the coin toss is settled by the next snap.
* Tied with the ball in the last 2:00, v3 scored worse than v2.3 over eight seasons (+0.0216, +0.0021 to +0.0401). Teams won
  71.3% and v3 said 66.8%.
* Leaders by 6 with the ball in the last 12:00 won 93.4%; v3 says 89.2%.
* On late fourth downs the next-score inputs ignore the score, so a team down 4 near the goal line can rate below the same team
  farther out. The clock also moves the number in small steps, including a drop of up to 16 points at 2:00 in one tested state.
* Resampling the training games moves a late one-score number by a median of 2.6 points. Show whole percents only.
* The rarity table's 2022 to 2025 rows use v3 and 2026 games before December 28 use v2.3; percentiles move by 2 points at most.
* Overtime estimates rest on a few hundred states a season; 2023 was poor.
* No injuries, weather or in-game team strength beyond the spread.

## Improvements

| Idea | Held-out result | Verdict |
|---|---|---|
| Isotonic recalibration fit on the season before (model trained through two seasons before) | Brier worse in all four seasons (2026: 0.1583 vs 0.1579; 2025: 0.1615 vs 0.1600) | reject |
| Isotonic recalibration for the fourth quarter and overtime only | worse or equal (2026: 0.1580 vs 0.1579) | reject |
| Drop the spread terms | much worse overall (2026: 0.1694 vs 0.1579), slightly better in the fourth quarter | keep the spread |
| Rebuild the expected-score feature from the regularized EP model (EP candidate B) and refit on 2016 to 2025 | 2026 Brier 0.15793 vs 0.15794, log loss 0.4761 vs 0.4760; paired 2024 to 2026 above, a tie | shipped Dec 9 with the EP change |

## Reproduce

```
python nfl/review/common.py
python nfl/review/wp_review.py
python nfl/review/wp_improve.py
python nfl/review/upgrades.py wp     # old vs new EP under FP-WP, 2024 to 2026 (needs the ep step's saved models)
python nfl/validate.py --retrain     # refits FP-WP on data/house_models.pkl and writes data/house_wp.pkl
```

## Version history

* 1.0 (December 7, 2026): nflverse win probability.
* 2.0 (December 8, 2026): FP-WP.
* 2.1 (December 9, 2026): full review; W1 to W4 logged.
* 2.2 (December 9, 2026): W1 and W4 fixed. FP-WP now also drives the rarity meter (game table rebuilt, R3 in the rarity paper).
* 2.3 (December 9, 2026): refit on the retrained EP model (W3); validation tables rerun; paired test added; game
  table rebuilt on the refit.

* 3.0 (December 27, 2026): late-game model, kneel-out rule, 12:00 to 10:00 blend; 2022 to 2025 rows of the game table rebuilt.
  Model Reviewer: pass with conditions, all met.
* 3.1 (December 29, 2026): field goal tries priced from make and miss; 2022 to 2025 rows of the game table rebuilt.
* 3.2 (December 29, 2026): second late fit for a team in the lead; 2022 to 2025 rows of the game table rebuilt.
* 3.3 (January 1, 2027): a floor for a tied or barely trailing team that can run the clock down and kick; 2022 to 2025 rows of the
  game table rebuilt. Model Reviewer: pass with conditions.

## References

* Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. Open Source Football.
* Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. Monthly Weather Review 78(1), 1 to 3.
* Lock, D. and Nettleton, D. (2014). Using random forests to estimate win probability before each play of an NFL game.
  Journal of Quantitative Analysis in Sports 10(2), 197 to 205.
* Carl, S. and Baldwin, B. nflfastR, nflverse.
