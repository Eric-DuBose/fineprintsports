# NHL goalie skill: how good is he, and how sure are we?

*Dec 27, 2026. Code: `nhl/worth/goalie_skill.py`; the comparison of methods is in `nhl/worth/goalie_lab/`. Model Reviewer: the rating passes; dollars pass for private cards, provisionally (see the end).*

**Why.** Eric, Dec 27: judge goalies on goals saved above expected instead of game results, use more than one kind of evidence, and push the statistics ("principal component analyses, GLM models").

## What it says

One number for each goalie on any date: goals saved above expected per expected goal faced, against an average goalie (the league average is taken out before anything prints), with a range. +.05 means he stops 5 more goals than average for every 100 expected.

## How it works

His skill is a hidden number that moves a little each season (a state-space model, fitted with a Kalman filter).

- **Record.** Each season moves the estimate, and a busy season moves it more. Before 2021-22 there is no shot data, so saves above the league's average rate stand in, on the same scale (28 shots and 2.9 expected goals a start).
- **Memory.** His distance from the average for his age shrinks 6% a year.
- **Age.** A curve that peaks near 28. Per 100 expected goals it costs a goalie 1 by age 32, 2 by 34, 4 by 36 and 6 by 38.
- **Short records** stay near the average for his age.

Seven settings, all learned from 1,443 goalie seasons from 2005-06 to 2020-21 (314 goalies, everyone who played). They have not seen a game since. Two things were set by hand: chance in the shot era is that of a Poisson count, and half a season moves skill half as far as a season.
Expected goals are a separate model, and it scores each season after training on the nearest three others, later ones included. It never sees who the goalie is. A test on save percentage alone, with no expected goals in it, passes too: slope 1.29 [.85, 1.67], error removed 7.1% [2.8, 11.2] for 2021 to 2025.

## Does it work?

Each half season since January 2022 forecast from the games before it: 10 halves, 171 goalies. Intervals resample goalies.

| | Slope (1 is right) | Squared error removed against calling everyone average |
|---|---|---|
| Skill model | 1.12 [.75, 1.42] | 4.0% [1.3, 7.2] |
| Skill model, since September 2023 | 1.05 [.68, 1.45] | 3.8% [1.1, 6.5] |

**4% is less small than it sounds.** Chance alone explains about 90% of how goalies' half seasons differ, so no rating could remove more than about 10%. Its 80% ranges held 80% of the time.

Three things to know before leaning on it:

- **2023-24 failed on its own:** slope .24 [-.43, .91], error removed -1.9%. The other five had slopes consistent with 1; two of the five cleared both tests on their own.
- **Goalies who changed teams are not proven:** slope .61 [-.26, 1.64], error removed 0.5% [-3.9, 4.5] on 189 halves. Some of what we call skill may belong to the team in front of him.
- **A much simpler rating is level with it.** The one frozen earlier the same day (a season losing 30% a year, 400 expected goals of average play mixed in) removes 3.8% [1.4, 6.4]. The skill model earns its place with the age curve and honest ranges.

**Aging**, tested on save percentage from 2021-22 to 2025-26, goalies still playing only:

| Years ahead | Error removed, aged | Skill left flat |
|---|---|---|
| 1 | 6.0% [1.7, 10.2] | 6.0% |
| 2 | 4.5% [-0.3, 8.8] | 4.8% |
| 3 | 3.5% [-1.2, 8.0] | 2.4% |
| 4 | 2.6% [-1.8, 7.1] | 0.2% |

Aging only pays from the third year on, and only the first year is proven. So cards show a goalie's worth for this season and next.

## What else we tried

Each method below was trained on earlier half seasons and scored on the next, with settings picked on earlier halves only. The skill model is the exception: its settings stop at 2020-21. Seven halves from September 2023 on, Poisson deviance gained over calling everyone average (more is better).

| Method | Gain | Against his own record |
|---|---|---|
| Skill model with aging | 24.7 [6.5, 43.7] | +3.8 [-4.2, 11.9] |
| Own record on clean shots only (no rebound, no rush) | 24.6 [4.3, 46.6] | +4.5 [-3.3, 12.2] |
| Average of all the methods below and the two records | 21.6 [2.0, 42.7] | +1.5 [-4.7, 7.7] |
| Own record, average play mixed in | 20.1 [3.1, 37.9] | |
| Gaussian process on shot types | 19.7 [-0.1, 41.0] | -0.4 [-8.5, 7.6] |
| Principal components, then a Poisson GLM | 19.2 [-0.3, 40.0] | -0.9 [-6.6, 4.5] |
| Mixed logit on every shot: goalie, shooter, team, rink | 18.3 [-0.2, 37.9] | -1.8 [-5.5, 2.0] |
| Poisson GLM on 15 shot types | 17.4 [-3.3, 40.3] | -2.7 [-15.0, 8.6] |
| Poisson GLM on everything (types, rebounds given up, misses drawn, age, workload) | 16.0 [-4.0, 38.5] | -4.2 [-15.0, 6.3] |
| Poisson GLM on five shot types, old record, age, workload | 16.7 [-1.4, 35.7] | -3.4 [-10.7, 3.2] |
| Partial least squares | 12.6 [-18.4, 45.2] | -7.5 [-25.9, 11.6] |
| Boosted trees | 9.5 [-7.0, 26.4] | -10.6 [-19.5, -2.2] |

- **No method is proven better than another**, except that boosted trees are worse. There are about 60 goalies a half season, too few for flexible models.
- **Shot types add nothing on top.** Given the skill model, a GLM or principal components on shot types, rebounds, workload and the rest lost ground in all 18 versions tried. The first principal component carries 39% of the spread and is close to his overall record.
- **What repeats:** results on clean shots, wrist shots and medium-danger chances. **What does not:** results on rebounds and on the rush, and rebounds given up.
- **The clean-shot version of the skill model scored 2.5 better [-3.0, 8.1].** We noticed it on the test halves, so it is not in use. It is the first thing to test on 2027 games.
- Taking out shooters, teams and rinks did not help the forecast.
- Workload in the skill model (how many starts he got) improved the fit to 2005-2020 by too little to keep (2.1 log-likelihood for two settings, against 10.6 for the age curve). It would not have passed the tests: 3.2% [-0.3, 7.0].

## Limits

- Expected goals do not know about screens, passes before the shot or goalie depth.
- The skill model beat his own record in the point estimate only.
- 2005 to 2020 uses save percentage, so a goalie behind a strong defense starts 2021-22 a bit too high.
- We had looked at these halves before with other ratings. The settings come from earlier seasons, but the choice to build this model came after those looks.

## Dollars

Wins = 82 games x his share of the starts x 2.9 expected goals x (his skill - the average goalie's + .022) x .163 wins a goal. Then the same price of a win as skaters (`nhl-player-worth.md`), never above 20% of the cap.

- **.022 +/- .011** is how far below average a spare goalie is: 23 or older and outside the 64 expected busiest before the season, 2008-09 to 2020-21. The five seasons since say .031 +/- .014.
- **Next season** he is a year older on the age curve, and his starts follow the goalie curve from the contract model. Goalies who drop out were not modeled one by one; total wins three years out still came to .98 [.38, 1.53] of the forecast with them at zero.
- **Range.** For goalies worth more than $3M the 80% range is usually about $4M either way, and the bottom line of the card says so. Worth prints to $0.1M, as it does for skaters (Eric, Dec 27: "8.1 is different than 8, or 9"). The Model Reviewer had asked for whole millions.
- **What it did to skaters.** All goalies together went from 30 to 35 wins above replacement, so the price of a win fell half a percent. Skater numbers also moved with four more days of games.

## The clean test

The ratings were frozen on Dec 27, 2026 (`data/goalie_skill_frozen.csv`), next to the simple rating. After the regular season, once: `python3 nhl/worth/goalie_skill.py --frozen`.

- Goalie dollars come off the cards if error removed is below 0 on the new games and the interval over every half since 2022 includes 0.
- They stop being provisional when the new games alone give an interval above 0 and a slope interval that holds 1. If half a season cannot say, the ratings are frozen again before 2027-28 and the two are pooled.
