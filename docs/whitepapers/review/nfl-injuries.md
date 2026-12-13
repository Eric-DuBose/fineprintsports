# NFL player availability: injuries, missing players and the season simulation

Statistician, December 12, 2026. Model: registry entry 27, NFL season simulation (`nfl/sim.py`), which feeds the
Tuesday standings, the Wednesday preview and the season pick record. Eric's question (Dec 12): how much do our
prediction models count current injuries and what each missing player is worth, and if we do it poorly, fix it.

**Status after the Model Reviewer's verdict (Dec 12, evening).** The quarterback value does not ship. Fit the way
production computes it and replayed with the starters games.csv listed on Wednesday morning, its gain over the flat rule
is −3.6e-3 with a 95% interval of −7.4 to +0.2, which includes a loss. The flat 3.3-point rule stays on every posted
number; the new code runs behind `sim.AVAIL` (off) and logs its lines in each posted preview's JSON (shadow). Details
and every reviewer finding: "Response to the reviewer (Dec 12)" at the end. The sections up to it are the original
write-up, kept as submitted except where marked "Corrected".

## Short answer

Before this work the only injury input was a flat 3.3 points off a team whose listed starting quarterback is not its
usual starter, for the coming week only. Every quarterback change cost the same, no other position counted, and the
ratings already contained the games a quarterback missed.

What ships (pending Eric's OK, because posted numbers change): each quarterback change is priced by the two
quarterbacks' play this season, and the ratings are refit on margins with past quarterback losses added back. On 1,803
games of 2020 to 2026 that no setting was tuned on, log loss improves from 0.6365 to 0.6333 (paired difference
−0.0032, 95% interval −0.0065 to −0.0002) and margin RMSE from 13.01 to 12.95.

What does not ship: values for the other positions (offensive line, receivers and tight ends, running backs, front
seven, secondary, kicker) built from the official injury report and snap counts, and carrying known absences past the
next week. Both were built and tested; neither passed with the information a Tuesday or Wednesday post has.

## What was there before

* `sim.py`: `QB_PTS = 3.3`, applied in `run()` to every remaining game with a listed starter in nflverse `games.csv`
  who is not the team's most frequent starter (at least three starts). In practice that was the coming week.
* `pick_record.py`: its own copy of the same rule.
* Ratings: ridge regression on raw margins, so a team that lost its quarterback for four games carries those four
  results in its rating and, if he is still out, loses another 3.3 points on top.

## Data

All from nflverse (CC-BY-4.0, already our NFL source; `docs/data/SOURCES.md` lists these files as unused pieces to
test). Nothing restricted is committed: the raw files live in `nfl/raw/avail/` (git-ignored) and are downloaded by
`availability.ensure` (called from `sim.run` and `refresh.py`). The only committed data file is
`nfl/data/availability_params.json` (fitted numbers).

| File | Used for | Seasons | Notes found while building |
|---|---|---|---|
| `injuries/injuries_<year>.csv` | game status and practice participation before each game | 2012 to 2026 | One row per player and week. Regulars listed Out played 0.0% of the time, Doubtful 1.1%, Questionable 25% to 55% by practice status. Players on injured reserve are not on the report. |
| `snap_counts/snap_counts_<year>.csv` | who played and how much | 2013 to 2026 (2012 file empty) | Matched to player ids through the weekly rosters: 0 unmatched rows. |
| `weekly_rosters/roster_weekly_<year>.csv` | reserve lists, released or traded players | 2016 to 2026 usable | Before 2016 the statuses are not week by week: regulars marked as on a reserve list played 80% of their games. From 2016, 99.9%. The `INA` status is set after the game (on Saturday only the two Thursday teams had it), so it is read as active. A team on a bye can be missing from that week's snapshot (a bug this caused was fixed before any test was scored). |
| `stats_player/stats_player_week_<year>.csv` | quarterback EPA and plays by game | 2012 to 2026 | Passing plus rushing EPA over attempts, sacks and carries. |

## Method

**Regulars.** Before week $w$, a team's regulars are the players who took part in at least half of its games so far
(offense or defense snaps; any kick for kickers) and averaged at least half of the unit's snaps when they played.
With fewer than four games, the team's last eight games of last season are added for players still on its roster.
Each regular's weight is his average snap share when he plays. Quarterbacks are handled apart.

**Quarterback value.** $v_q = (E_q + n_0\,\mu_0)/(N_q + n_0)$ with $E_q$, $N_q$ his EPA and plays this season before
week $w$, $\mu_0 = -0.10$, $n_0 = 300$. Loss when listed starter $s$ replaces usual starter $u$:
$L = \beta_0 + \beta_1 (v_u - v_s)$.

**Position groups.** Loss $= \sum_{\text{regulars}} \beta_{\text{group}} \times \text{weight} \times P(\text{misses})$.

**Fitting $\beta$.** Least squares on every decided game of the fitting seasons with one rating per team-season, so
only changes within a season identify the values; absences are measured from snap counts (took no snaps), quarterback
values before each game. Fit on 2013 to 2025 (for test season $T$: 2013 to $T-1$):

| Term | Points | Standard error |
|---|---|---|
| Any change of starting quarterback, $\beta_0$ | 2.12 | 0.54 |
| Per EPA per play of quarterback gap, $\beta_1$ | 29.4 | 7.2 |
| Offensive line, per full-time regular missing | 1.15 | 0.27 |
| Receivers and tight ends | 0.43 | 0.37 |
| Running backs | 2.04 | 0.81 |
| Front seven | 0.38 | 0.32 |
| Secondary | 1.32 | 0.28 |
| Kicker | 0.70 | 0.70 |

In a first trial on 2016 the gap alone, without the fixed term, scored worse than the flat rule. Fit together, the
fixed term stays between 2.1 and 2.4 points for replacement levels from −0.15 to 0.0: a change of starter costs about
2 points beyond the measured quality gap.

**Chance of missing a game.** From the latest final report and roster before the game, fit on 2016 to $T-1$
regular-weeks: reserve list or gone 1.00, Out 1.00, Doubtful 0.99, Questionable with no practice 0.52, limited 0.25,
full 0.13, on the report without a status 0.02, not on the report 0.03. A report counts once it carries game
designations or the team's game that week is over.

**Later weeks.** Share of regulars still missing $k$ weeks after a report, by state then: missed the last game while
Out 0.64, 0.43, 0.34, 0.30 for $k = 1$ to 4; on a reserve list and missed 0.93, 0.88, 0.84, 0.79; missed while not on
the report 0.61, 0.56, 0.55, 0.52; played 0.07, 0.10, 0.12, 0.14 (new injuries).

**No double counting.** Ratings are fit on $y_g + L_{H,g} - L_{A,g}$ with each past game's measured loss (the starter
who played, the regulars who took no snaps), so a rating describes the team with its regulars and tonight's loss is
relative to that.

**One function.** `sim.expected_margins` builds every expected margin; `sim.run`, `pick_record.picks` (and through it
`weekly.season_record`) and the backtest in `nfl/review/injuries.py` all call it.

## How it was tested

* Walk-forward: every game of week $w$ from games of earlier weeks, report and roster information as it stood before
  the game.
* Development seasons 2017 to 2019 (roster statuses are usable from 2016, so 2016 is the first fitting season for the
  report rates). Every setting and every keep-or-drop choice was made there first. Test seasons 2020 to 2025 and 2026
  through the Thursday game of Week 14, each scored separately and pooled.
* Two information levels. Wednesday information: the previous week's reports and rosters plus the listed starters,
  what the Tuesday standings and Wednesday preview know (game designations come out Friday). Friday information: that
  week's final report.
* Baselines: the merged model (flat 3.3 points, which was fit on 2013 to 2025 and so is partly in-sample on the test
  seasons), no availability at all, and the closing spread (benchmark only).
* Acceptance (Eric, Dec 9): a component ships only if it beats what it replaces on the test games with a 95% paired
  interval that excludes a loss. Intervals: 2,000 bootstrap draws over games. Log-loss differences are in thousandths,
  new minus old (negative is better).

## Results

### Development seasons: settings

Quarterback value, 27-setting grid (earlier-season weight 0.4, 0.7, 1.0; $n_0$ 150, 300, 600; $\mu_0$ −0.15, −0.10,
−0.05) scored 0.6188 to 0.6208, best at the grid's edge (weight 0.4, 150 plays). Nine more settings: weight 0.2 or 0.4
gave 0.6164 to 0.6170 and this season alone 0.6157 to 0.6160 (75 to 300 plays, −0.15 to −0.05). Chosen: this season
alone, 300 plays, −0.10 (0.6157). Group shrinkage: ridge penalty 0, 20, 50 on the group values; 50 was best and still worse
than the quarterback alone.

| Development 2017 to 2019 (765 games) | Log loss | vs flat rule |
|---|---|---|
| Flat rule (merged) | 0.6217 | |
| No availability | 0.6280 | +6.3 (+0.4 to +12.5) |
| Quarterback value, raw ratings | 0.6168 | −4.9 (−10.2 to +0.5) |
| Quarterback value, refit ratings (shipped form) | 0.6156 | −6.0 (−11.8 to −0.5) |
| Plus position groups, Wednesday information | 0.6173 | −4.4 (−11.5 to +2.0) |
| Plus position groups, Friday information | 0.6209 | −0.7 (−8.7 to +7.0) |

Groups against the quarterback-only form on development: +1.7 (−2.6 to +5.9) Wednesday, +5.3 (−1.0 to +11.7) Friday.
Decision before the test seasons: groups off.

### Test seasons: the shipped form

| Test season | Games | Flat rule | New | Paired difference (95% interval) | Margin RMSE flat to new | Calibration slope (95%), new | Intercept, new (flat) |
|---|---|---|---|---|---|---|---|
| 2020 | 255 | 0.6259 | 0.6261 | +0.2 (−9.1 to +9.7) | 12.96 to 12.96 | 1.11 (0.70 to 1.51) | −0.11 (−0.12) |
| 2021 | 271 | 0.6437 | 0.6420 | −1.7 (−9.4 to +5.0) | 14.07 to 14.07 | 0.93 (0.55 to 1.30) | +0.02 (+0.03) |
| 2022 | 269 | 0.6419 | 0.6372 | −4.7 (−12.9 to +3.6) | 11.98 to 11.89 | 1.10 (0.65 to 1.56) | +0.04 (+0.04) |
| 2023 | 272 | 0.6489 | 0.6427 | −6.1 (−14.0 to +1.7) | 13.55 to 13.43 | 0.96 (0.55 to 1.37) | +0.03 (+0.06) |
| 2024 | 272 | 0.6198 | 0.6162 | −3.6 (−13.0 to +4.9) | 12.94 to 12.89 | 1.31 (0.87 to 1.76) | −0.02 (0.00) |
| 2025 | 271 | 0.6469 | 0.6421 | −4.8 (−12.8 to +2.7) | 12.98 to 12.88 | 0.93 (0.55 to 1.31) | −0.11 (−0.08) |
| 2026 to Week 14 Thursday | 193 | 0.6247 | 0.6235 | −1.2 (−10.0 to +7.6) | 12.22 to 12.21 | 1.20 (0.70 to 1.70) | 0.00 (+0.01) |
| Pooled | 1,803 | 0.6365 | 0.6333 | −3.2 (−6.5 to −0.2) | 13.01 to 12.95 | | |

* Flat-rule calibration slopes for comparison: 1.13, 0.90, 1.01, 0.84, 1.14, 0.85, 1.19.
* Pooled Brier 0.2227 to 0.2214 (−0.0013, −0.0026 to +0.0000). Squared margin error −1.42 (−2.77 to −0.02). Picks
  right 63.8% to 64.1%.
* No availability at all scores 0.6412; the flat rule beat it by −4.7 (−9.0 to −0.3) and the new form by −7.9 (−12.7
  to −2.9).
* Games where either rule adjusted a quarterback (538): −13.4 (−23.5 to −3.3).
* Closing spread on the same games: 0.6095, margin RMSE 12.57. The market still beats us clearly.
* Reliability, pooled, new model (flat rule in brackets): 10 to 20%, 30 games, mean 16.8%, won 26.7%; 20 to 30%, 99,
  25.4%, 32.3%; 30 to 40%, 222, 35.5%, 30.2% (219, 35.5%, 28.3%); 40 to 50%, 381, 45.2%, 42.3%; 50 to 60%, 442, 54.8%,
  52.5%; 60 to 70%, 333, 64.8%, 67.9%; 70 to 80%, 209, 74.2%, 75.6%; 80 to 90%, 81, 84.0%, 87.7%. The 30 to 40% bin
  misses by 5.3 points (flat rule 7.2).

### Components

| Component | Test | Development | Verdict |
|---|---|---|---|
| Quarterback value on raw ratings vs flat rule | −3.5 (−6.5 to −0.5) | −4.9 (−10.2 to +0.5) | ships |
| Refit ratings on quarterback-adjusted margins vs raw | +0.2 (−0.9 to +1.3) | −1.2 (−3.2 to +0.6) | ships with the value: chosen on development, no measurable cost on test, and needed for the "counted once" rule |
| Position groups, Wednesday information, vs quarterback only | −0.3 (−3.8 to +3.3) | +1.7 (−2.6 to +5.9) | dropped |
| Position groups, Friday information, vs quarterback only | −5.3 (−10.2 to −0.5) | +5.3 (−1.0 to +11.7) | dropped (failed development; no post uses Friday information). Candidate for a retest |
| Carry 1 week ahead, no listed starters, vs nothing | −4.1 (−7.4 to −0.8); carry vs refit ratings alone −5.2 (−8.9 to −1.3) | −2.8 (−7.8 to +2.4) | used only when a coming game has no listed starter |
| Carry 2 weeks ahead | −1.0 (−4.1 to +2.1) | −5.0 (−9.6 to −0.4) | dropped |
| Carry 3 weeks ahead | +1.2 (−1.9 to +4.4) | −3.9 (−8.3 to +1.0) | dropped |
| Carry 4 weeks ahead | +1.4 (−1.3 to +4.0) | −5.2 (−10.0 to −0.6) | dropped |
| Refit ratings without the loss, 1 week ahead | +1.2 (+0.0 to +2.4) | | shows the refit must travel with the loss; later weeks use raw ratings |

Carry rule chosen on development, carry vs no carry at 1 to 4 weeks: only known absences −2.4, −4.2, −1.8, −3.5;
every player's chance of a new injury included −1.7, −2.7, +0.4, −0.9; reserve lists only after the next week −2.0,
−1.7, −0.4, −1.7. "Ahead" rows predict week $w$ from games through week $w-k$ without listed starters; with groups
off, only the quarterback is carried.

### Input size (definition of done item 3)

Effect on an even game, 1st and 99th percentile over 2026 games:

| Input | Points | Win chance, points |
|---|---|---|
| Quarterback loss, coming week | −6.3 to +5.4 (largest 6.7) | −18.1 to +15.7 |
| Ratings refit on quarterback-adjusted margins | −1.1 to +0.9 | −3.3 to +2.7 |
| New total vs flat rule | −4.7 to +3.2 | −13.7 to +9.4 |
| Flat rule (before) | ±3.3 | ±9.8 |
| Position groups if they had shipped | −2.8 to +2.9 | −8.4 to +8.5 |

The quarterback input is above the 10-point cap. Evidence it is the right size, from the 1,809 test games: the residual
of the result around everything else regressed on the quarterback loss has slope 0.97 (standard error 0.16); the flat
rule's slope was 0.77. By size of the predicted effect on the home margin:

| Predicted effect | Games | Mean predicted | Mean residual (standard error) |
|---|---|---|---|
| −4.5 or less | 58 | −5.55 | −5.34 (1.75) |
| −4.5 to −2.5 | 97 | −3.47 | −3.47 (1.43) |
| −2.5 to 0 | 119 | −1.36 | −0.29 (1.17) |
| 0 | 1,269 | 0 | +0.31 (0.37) |
| 0 to 2.5 | 115 | +1.39 | +1.66 (1.27) |
| 2.5 to 4.5 | 89 | +3.39 | +3.77 (1.17) |
| 4.5 or more | 62 | +5.78 | +5.83 (1.51) |

### Pick record

| Seasons | Straight up: none, flat, new | Against the spread: none, flat, new | Margin RMSE: flat, new |
|---|---|---|---|
| 2026 through Week 14 Thursday | 118-75, 123-70, 124-69 | 94-83-7, 97-80-7, 87-83-7 | 12.22, 12.21 |
| 2021 to 2025 | 852-503, 863-492, 861-494 | 613-625-32, 601-638-31, 588-630-33 | 13.12, 13.05 |

The new line agrees with the market more often on quarterback changes, which the market already prices, so its record
against the spread is worse this season. `weekly.season_record` recomputes the posted record with the current model,
so the Wednesday preview's record line would change from 123-70 and 97-80-7 to 124-69 and 87-83-7.

### Production matches the test (definition of done item 6)

* The backtest calls `sim.expected_margins` with the same `availability.losses` the posted run uses. Rerun with the
  shipped parameters, 2025 and 2026 margins match the tested ones within 0.21 points (the difference is the shipped
  carry rule in games with no listed starter).
* Same sources and rules for quarterback values (nflverse player stats) in both. The production run loads last season's
  snaps, reports and rosters and this season's four files; values use this season's plays only, so the shorter history
  changes nothing.
* pandas 2.2.3 (the version in the workflow) and 3.0.5 give identical margins, odds and pick record.
* Listed starters: the backtest uses the starter stored after the game; a posted run uses the name listed before it.
  On Dec 9 and Dec 12, one of 15 Week 14 listings differed (Atlanta: Michael Penix Jr., then Andy Dalton). Not
  measurable on past seasons. With the new values a wrong listing costs more than before. *Corrected: it is
  measurable from the nfldata git history; see Response, finding 3.*
* A pull from scratch (`availability.ensure`) takes about 4 seconds for 7 files (37 MB). If it fails, `sim.run` uses
  the flat rule, prints a warning and reports `availability: download failed ...` in its output. *Corrected: `ensure`
  deleted the old files before downloading and weekly.py never read the field; see Response, finding 1.*

## Effects today (Saturday, Dec 12, data through Thursday of Week 14)

Today's playoff, division, #1 seed and Super Bowl odds move by at most 1.0 point (10,000 seasons, same seed): Carolina
playoffs and division 80.8% to 81.8%, Tampa Bay 15.5% to 14.7%, Cleveland playoffs 46.1% to 46.5%, Green Bay 19.4% to
19.9%, Pittsburgh division 42.1% to 42.6%, San Francisco #1 seed 79.3% to 79.7%. Only the coming week's games change.

Week 15 as the Wednesday preview would see it with today's reports and listed starters, before the Week 14 results
(home win chance from the expected margin, flat rule to new; the simulated share the preview prints differs by noise of
about 1 point; the missing usual starter and his cost):

| Game | Listed starters | Home win chance | Why |
|---|---|---|---|
| Detroit at Minnesota | Jared Goff at Kirk Cousins | 43% to 55% | Usual starter Kyler Murray; Cousins has been better this season, so Minnesota gains 0.7 instead of losing 3.3 |
| New England at Kansas City | Tommy DeVito at Patrick Mahomes | 68% to 74% | Drake Maye out: New England loses 6.2 |
| Indianapolis at Tennessee | Anthony Richardson at Cam Ward | 53% to 48% | Daniel Jones replaced: Indianapolis loses 1.4, not 3.3 |
| Seattle at Philadelphia | Sam Darnold at Joe Milton III | 19% to 23% | Jalen Hurts out: Philadelphia loses 2.8 |
| New Orleans at Tampa Bay | Spencer Rattler at Baker Mayfield | 73% to 77% | Tyler Shough out: New Orleans loses 4.4 |
| Chicago at Buffalo | Caleb Williams at Josh Allen | 57% to 54% | No change of starter; ratings refit |
| New York Jets at Arizona | Geno Smith at Kedon Slovis | 41% to 44% | Jacoby Brissett replaced: Arizona loses 3.6 |
| Denver at Las Vegas | Bo Nix at Fernando Mendoza | 25% to 23% | Kirk Cousins gone: Las Vegas loses 5.4 |
| Cleveland at New York Giants | Shedeur Sanders at J.J. McCarthy | 67% to 68% | Deshaun Watson replaced: Cleveland loses 2.9 |
| Baltimore at Pittsburgh | Jacoby Brissett at Mason Rudolph | 65% to 65% | Lamar Jackson out (−3.6) and Aaron Rodgers out (−1.8) |

The other Week 15 games move 1 point or less. Remaining Week 14 games today: Las Vegas (Kirk Cousins gone, 5.7) 52% to
48% against the Chargers; Jacksonville 76% to 73% against Pittsburgh (Rodgers out costs 1.8, not 3.3); Baltimore 37% to
40% against Tampa Bay (Jackson out costs 3.6, but the refit rating adds 1.5 back for the games he missed); Seattle 70%
to 67% against the Giants (ratings refit); Carolina 70% to 72% against New Orleans (Shough out, 4.4).

## Definition of done: evidence by item (the Model Reviewer grades)

1. Beats what it replaces: pooled test −3.2 (−6.5 to −0.2).
2. Calibrated in every test season: every slope interval contains 1; intercepts −0.11 in 2020 and 2025 (limit ±0.10;
   the flat rule had −0.12 and −0.08); the 30 to 40% bin (222 games) misses by 5.3 points (flat rule 7.2).
3. Input size: quarterback loss above the cap, with the slope and bucket evidence above.
4. Sharpness vs market: not measured here (the daily model watch grades NHL; no NFL trailing 30-day ledger yet).
5. Real slate: the Week 14 and 15 tables above give every input's contribution.
6. Production vs test: see above; the listed-starter gap is disclosed, not measured. *Corrected: measured, Response
   finding 3.*
7. Leakage: inputs before each game only; values from earlier weeks; `INA` statuses ignored; settings on 2017 to 2019.
8. Precision: the preview prints whole percents and half-point lines, unchanged. *Corrected: the preview printed win
   chances to 0.1% (weekly.py line 695) and the standings printed Super Bowl odds to 0.1%; both now print whole
   percents (Response, finding 5).*
9. Caveats: below and in the whitepaper.

## Open caveats

* Injuries at positions other than quarterback do not move any posted number. Friday's final report did carry
  signal on 2020 to 2026 (−5.3 beyond the quarterback) but hurt on 2017 to 2019; a Saturday update would be needed to
  use it.
* The posted number trusts the listed starter. A late change (one of 15 this week) makes the Wednesday number stale,
  and the new values make that error larger than under the flat rule.
* The fixed 2.1 points applies to any change, including a planned one (a rookie taking over keeps the flag until he
  has more starts than the man he replaced, as before).
* A quarterback's value uses only this season's plays. A veteran backup with a long record counts as a typical backup
  until he plays; last season's plays did not help on the development seasons.
* Weeks after the coming one, and the playoffs, use raw ratings and the flat rule. A team that lost its starter for the
  season is simulated from the week after next with the rating its results gave it, not with an explicit loss.
* The flat rule's 3.3 points was fit on 2013 to 2025, so the comparison favors the old model on the test seasons.
* Calibration intercepts in 2020 and 2025 sit just outside ±0.10 for both models; this is the home edge, not
  availability.
* Our numbers stay well behind the closing spread (0.6333 vs 0.6095).

## Decisions for Eric

1. Ship the quarterback part? Options: ship (posted Week 15 win chances move up to 12 points on games with a change of
   starter, playoff odds by 1 point or less, the posted pick record changes), or keep the flat rule. Recommendation:
   ship, on the test evidence above.
2. The posted season record. Options: recompute with the new model (124-69, 87-83-7 this season, as the code does
   today), or freeze weeks already posted with the line that was posted. Recommendation: freeze posted weeks, so the
   record shows what we actually said; it needs a small ledger like the NHL one.
3. Position groups with Friday's report. Options: drop for now, or test a Saturday refresh of win chances at the Jan 2
   run with more seasons. Recommendation: retest Jan 2; nothing posts on Fridays or Saturdays today.

## Proposed CHANGELOG entry

Updated after the Model Reviewer's re-review (Dec 12, night; condition R2). The quarterback value is not shipped, so no
posted number changes from the model; the entry covers what does change. `docs/models/CHANGELOG.md` is outside this
change's files, so the entry goes in with the merge.

    ## 2026-12-12 · NFL season simulation v1.4 -> v1.5 (whole percents; frozen, write-once pick record; download checks; QB value in shadow) · PR #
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

## Files

Original list (Dec 12, afternoon); the response adds to it (see "Files changed in the response").

* `nfl/availability.py` (new): data pull, regulars, report categories, quarterback values, losses.
* `nfl/sim.py`: `expected_margins`, `load_availability`, `AVAIL`; `margin_ratings` takes adjusted margins; `run()`
  output adds `availability`, `ratings_full_strength` and per-game `m_exp`, `loss_home`, `loss_away`, `avail`.
* `nfl/pick_record.py`: uses `sim.expected_margins` with Wednesday information; `--flat-qb` gives the old line.
* `nfl/refresh.py`: pulls the availability files.
* `nfl/data/availability_params.json` (new): fitted parameters (2013 to 2025).
* `nfl/review/injuries.py` (new): every test above.
* `docs/whitepapers/nfl-season-simulation.md`, `site/src/content/methods/nfl-season-simulation.md`: method and results.

No workflow change is needed: `sim.run` downloads what it needs from the same GitHub release host as the other nflverse
files. `.github/workflows/daily-graphics.yml` could pre-pull with `python -c "import sys; sys.path.insert(0,'nfl');
import availability; availability.ensure(2026)"` to fail earlier, but that file is outside this change.

## Response to the reviewer (Dec 12)

Statistician, December 12, evening. Every number below is a rerun from `nfl/review/injuries.py` (parts `faithful`,
`grid`, `response`, `fit`) and `nfl/test_availability.py`, outputs in /tmp/nfl-inj. The Wednesday listings are the
reviewer's snapshots (games.csv at 15:00 UTC on the Wednesday of each game week, from the nfldata git history), saved
as `nfl/review/wed_listings.csv` by `nfl/review/wed_listings.py` (0 differences from the reviewer's table). The
refactored code reproduces the reviewer's shipped-model margins exactly (largest difference 0.0 points, 2026, both
listings), and the reviewer's headline: shipped model, Wednesday listing, −3.02 [−5.94, −0.11] (reviewer −3.02
[−5.96, −0.06]; bootstrap draws differ).

Log-loss differences are new minus flat rule, ×1e-3, 95% intervals from 2,000 bootstrap draws resampling games, then
resampling weeks.

### Decision

The quarterback value stays in shadow. No version that production can compute passes the production-like test:

| Version (all fit on 2013 to T−1, settings from 2017 to 2019) | Wednesday listing (headline) | Starters who played |
|---|---|---|
| Flat rule (posted) | 0.6391 | 0.6365 |
| Dec 12 fit: usual starter over the whole season (not computable in production) | 0.6361; −3.02 [−5.94, −0.11], weeks [−6.09, −0.16] | 0.6334; −3.18 [−6.25, −0.11], weeks [−7.02, +0.40] |
| Same rule and settings, refit production-faithfully | 0.6360; −3.08 [−6.63, +0.49], weeks [−6.58, +0.27] | 0.6333; −3.25 [−7.14, +0.28], weeks [−7.53, +0.62] |
| **Chosen on development (refit, 600 plays, −0.15, quarterback-only fit)** | **0.6355; −3.60 [−7.40, +0.19], weeks [−7.46, +0.35]** | 0.6321; −4.43 [−8.69, −0.25], weeks [−9.60, +0.25] |
| Fixed cost split by the replacement's starts (secondary, finding 2) | 0.6361; −2.99 [−6.68, +0.75] | 0.6324; −4.10 [−8.49, +0.13] |

The chosen version has the largest average gain and improves on the Dec 12 fit with Wednesday listings by 0.6e-3, but
its interval includes a loss, and on 2021 to 2026 alone (the seasons with listings) it is −3.67 [−7.48, +0.16]. Margin
RMSE 13.06 to 13.02, Brier 0.2239 to 0.2224 (Wednesday listing). So `sim.AVAIL = False`: every posted number uses the
flat 3.3-point rule, exactly as the merged v1.4 code (same seed, 0.0 difference in every win chance and every playoff
odd). With AVAIL off, `sim.run` also prices the coming week with the chosen version and returns it under `shadow`;
`weekly.py` writes it into the preview's JSON next to the posted lines, so the monthly scorecard can grade shadow
against posted on exactly the games and information we posted. The shadow parameters are in
`nfl/data/availability_params.json` (`"version": "1.5-shadow"`); the Dec 12 file is superseded.

### Finding 1: download fallback (C1)

* `availability.fetch` downloads to `<file>.part` and moves it into place with `os.replace` only after a complete
  download (at least 1,000 bytes, curl exit 0); the old file is never deleted. `ensure` no longer unlinks anything and
  returns `{"failed", "missing", "age_h"}`.
* `sim.load_availability` uses the earlier copy after a failed pull, labeled `on (stale: download failed for ...;
  using the copy from N hours ago)`, unless a file is missing or the copy is more than 8 days old; then it returns the
  reason and `sim.run` uses the flat rule, prints `WARNING player availability ...` and reports it in `availability`.
* `weekly.py` prints which quarterback rule priced every run. When `sim.AVAIL` is on and the run fell back, it prints
  a WARNING, writes `"model": {"qb_rule": "flat", "availability": <reason>, "fallback": true}` into the post's JSON and
  adds a footer line on the graphic ("This week's quarterback changes use the simpler flat rule: the player data did
  not refresh."). I chose to label rather than stop the post: the flat rule is the approved v1.4 method, so a labeled
  post is accurate. With AVAIL off (now), the flat rule is the method, not a fallback; a failed shadow pull is recorded
  only in the shadow's `status`.
* `refresh.py` reports failed files and the age of the copies it kept.
* Failure path tested (`python -m pytest nfl/test_availability.py`, 8 passed): with files 48 hours old and an
  unreachable host, all four files are byte-identical afterwards and no `.part` file is left (the reviewer's
  /tmp/review/ens replay); a good download from a file:// host replaces only the stale files; no copy at all gives
  `missing` and a flat-rule status; a 30-hour-old copy is used and labeled, a 20-day-old one is refused; `sim_for` with
  a forced failure prints the WARNING and `weekly.fallback` is true; the fallback render was checked by eye.

### Findings 2 and 4: production-faithful fit, settled replacements

* New `injuries.fe_panel(walk=True)` builds the fitting panel the way `availability.losses` sees a game: regulars, the
  usual starter, the replacement's earlier starts and every quarterback value from games of earlier weeks only.
  Refit on 2013 to 2025 with the shipped settings: fixed cost 0.83 points (standard error 0.60), slope 40.1 per EPA per
  play (7.0), in line with the reviewer's 0.85 to 0.92 and 35 to 43.
* Rules tried on the development seasons only (starters who played; no listings exist before 2021), refit each time,
  development log loss (flat rule 0.6217): shipped rule refit 0.6166; fixed cost split by the replacement's earlier
  starts (0, 1-2, 3+) 0.6165; usual starter from starts decayed 0.7 or 0.5 per game 0.6186 and 0.6219; replacement's
  own sample as the baseline once he has 150 or 300 plays 0.6181 and 0.6169; no loss after 3 starts for the team
  0.6169; decay 0.7 with the split 0.6188. Then a 36-setting grid on development (the two best rules × 150, 300, 600
  plays × −0.15, −0.10, −0.05 × fit with or without the group terms): 0.6163 to 0.6172. Chosen by the lowest
  development log loss: shipped rule, 600 plays, −0.15, quarterback-only fit (0.61628; −5.4 [−10.6, +0.0] against the
  flat rule on development). It sits at the edge of the grid; I did not extend it, because the whole grid spans 0.9e-3.
* Its 2013 to 2025 fit: fixed cost 0.13 (0.64), slope 64.4 (9.5). The fixed "change of starter" cost of the Dec 12 fit
  (2.1) was an artifact of the whole-season usual starter. The split fit shows the mechanism behind finding 2: the
  fixed cost is 2.08 (0.93) on a replacement's first start, 0.91 (0.79) after one or two, −0.06 (0.82) after three.
* Settled replacements (reviewer's definition: listed starter is not the usual one but started at least 3 of the
  team's last 4), mean of result minus our margin on that side, Wednesday listing, 156 side-games: flat rule +2.26
  [+0.19, +4.38], Dec 12 fit +1.09 [−0.98, +3.04], refit +0.67 [−1.29, +2.69], chosen +0.40 [−1.58, +2.58], split
  −0.06 [−1.92, +1.91]. With the starters who played (151): flat +2.68 [+0.64, +4.93], Dec 12 fit +1.42 [−0.68,
  +3.51], chosen +0.66 [−1.34, +2.77]. The reviewer's test (interval contains 0, log loss not worse than the Dec 12
  fit) passes for the chosen version. I get +1.09 for the Dec 12 fit where the reviewer got +2.01 (151 games); my
  residual is taken against the margin the model would have posted for that game, which may differ from the
  reviewer's.
* Input size, chosen version, 2026 games, Wednesday listing: 1st and 99th percentile −5.2 / +5.0 points (−15.1 /
  +14.7 points of win chance), largest 12.1. The closing spread moves 0.63 [0.54, 0.72] per point of our quarterback
  loss (0.82 [0.75, 0.88] with the starters who played); results move 0.83 [0.47, 1.19] (0.97 [0.68, 1.27]). The market
  prices our quarterback loss at about two thirds to four fifths of our size; this would need review before any ship.

### Finding 3: the listed-starter gap (C2)

Wednesday 10 AM listing against the starter who played (team-games of decided games; "changes" are games where the
starter who played was not the usual one):

| Season | Listed team-games | Not listed | Wrong | Real changes | Missed by the listing | False flags |
|---|---|---|---|---|---|---|
| 2021 | 544 | 0 | 53 (9.7%) | 68 | 33 | 10 |
| 2022 | 542 | 0 | 43 (7.9%) | 109 | 28 | 6 |
| 2023 | 514 | 30 | 47 (9.1%) | 108 | 32 | 7 |
| 2024 | 512 | 32 | 40 (7.8%) | 96 | 29 | 8 |
| 2025 | 544 | 0 | 44 (8.1%) | 102 | 24 | 6 |
| 2026 | 388 | 0 | 27 (7.0%) | 55 | 12 | 4 |
| All | 3,044 | 62 | 254 (8.3%) | 538 | 158 (29%) | 41 |

2022 to 2026 match the reviewer's table. 2025 and 2026 miss 22% to 24% of real changes; all six seasons, 29%. The gap
costs every model about the same: log loss from the starters who played to the Wednesday listing rises 0.0026 for the
flat rule (0.6365 to 0.6391), 0.0027 for the Dec 12 fit (0.6334 to 0.6361) and 0.0034 for the chosen version. The
Wednesday listing is now the headline backtest input (`walk(..., listing="wed")`), and the gap is disclosed in the
whitepaper and on the methods page. 2020 has no listing (the columns did not exist), so 2020 is scored with no listed
starter, as a 2020 run would have been.

### Finding 5: precision (C3)

`weekly.py` now prints the preview's win chance and the standings' Super Bowl column with `pc()` (whole percents,
"<1%" below half a percent). Captions already used whole percents. Both graphics rendered and checked (Week 15
preview, standings through Week 14, to /tmp; no tracked graphic was written).

### Finding 6: frozen pick record (C4)

* `pick_record.ledger` reads `nfl/data/pick_ledger_2026.csv` and then every posted preview's own `posted_picks`. A
  preview's lines count only when `graphics/posted/<date>-nfl-schedule.json` exists (the workflow writes it, and
  commits `graphics/nfl/weekly`, only after a live post).
* Weeks 1 to 13 are marked `backtest`: the walk-forward picks of the model as it stood at launch (ratings only, no
  quarterback adjustment). They reproduce what the Dec 9 graphic printed: 118-74 and 93-83-7, Week 13 7-7 and 5-8-0.
* Week 14 is marked `posted`: its JSON predates `posted_picks`, so its 15 rows (picked team, win chance, our line, the
  market line printed beside it) were read off the Dec 9 graphic. They agree with the launch model's expected margins
  within half a point.
* Straight up grades the team we named; against the spread grades our printed half-point line against the printed
  market line. Before, the record graded the expected margin (not the printed median) against today's market line,
  which had moved since posting (Seattle 7 to 9.5, Chicago −16.5 to −15.5).
* From Week 15 on, `weekly.schedule` writes each game's posted line into `posted_picks`. The graphic's record cell and
  alt text read the ledger; the footer reads "Record: Weeks 1-13 replay the model as it stood at launch, each week
  from earlier games only; later weeks are our picks as posted." and the facts carry `weeks_replayed_before_launch`.
* Today: 118-75 and 94-83-7 (Minnesota 10, New England 9: our pick New England lost, New England covered +4.5).
  A model change cannot move it: the test sets the flat rule to 30 points and the ledger is unchanged.
* For reference, recomputed (not posted) 2026 records with the Wednesday listing: flat rule 124-69, 96-82-7; chosen
  shadow version 121-72, 92-84-7. On 2021 to 2025: 861-494, 605-636-31 and 867-488, 604-632-31.

### Item 2 calibration, both versions (C5 is Eric's)

Per test season, Wednesday listing; "as written" is slope interval contains 1 and |intercept| ≤ 0.10; "noise-aware"
is slope interval contains 1 and intercept interval contains 0.

| Season | Flat rule: slope (95%), intercept (95%) | As written / noise-aware | Chosen: slope (95%), intercept (95%) | As written / noise-aware |
|---|---|---|---|---|
| 2020 | 1.22 (0.76, 1.67), −0.125 (−0.39, +0.14) | fail / pass | 1.18 (0.75, 1.62), −0.128 (−0.39, +0.14) | fail / pass |
| 2021 | 0.88 (0.51, 1.25), +0.035 (−0.22, +0.28) | pass / pass | 0.91 (0.53, 1.29), +0.035 (−0.21, +0.28) | pass / pass |
| 2022 | 0.96 (0.52, 1.40), +0.041 (−0.22, +0.31) | pass / pass | 1.06 (0.60, 1.52), +0.033 (−0.23, +0.30) | pass / pass |
| 2023 | 0.82 (0.45, 1.20), +0.051 (−0.21, +0.31) | pass / pass | 0.95 (0.53, 1.36), +0.029 (−0.23, +0.29) | pass / pass |
| 2024 | 1.16 (0.75, 1.56), +0.001 (−0.26, +0.26) | pass / pass | 1.32 (0.87, 1.78), −0.007 (−0.27, +0.25) | pass / pass |
| 2025 | 0.87 (0.51, 1.23), −0.087 (−0.35, +0.18) | pass / pass | 0.98 (0.60, 1.37), −0.127 (−0.40, +0.15) | fail / pass |
| 2026 | 1.17 (0.67, 1.67), +0.003 (−0.30, +0.31) | pass / pass | 1.19 (0.70, 1.69), +0.006 (−0.30, +0.31) | pass / pass |

The Dec 12 fit: as written fails 2020 (−0.130) and 2025 (−0.114), noise-aware passes every season. Reliability bins of
100 or more games, with the reviewer's proposed limit of 2 standard errors: the 30 to 40% bin misses by 6.3 points for
the flat rule (limit 6.5, pass), 6.8 for the Dec 12 fit (6.4, fail) and 7.0 for the chosen version (6.5, fail); every
other bin is inside its limit for all three.

### Findings 7 to 9

* 7 (thresholds): reported both ways above; I did not change them.
* 8 (simpler is within noise): confirmed for the chosen version. Quarterback value on raw ratings scores 0.6353 against
  0.6355 with the ratings refit (refit minus raw +0.23 [−0.83, +1.24]; starters who played +0.33 [−0.65, +1.40]). The
  refit stays in the shadow for coherence (a missing starter counted once); if the value is proposed again, the raw
  form is the simpler candidate and will be tested first.
* 9 (low risk): noted in the whitepaper's limitations: the quarterback EPA comes from nflfastR's expected points model,
  trained on past seasons, and last season's quarterback losses are not added back in the carryover prior.

### Definition of done after the response (shadow version)

1. Beats the flat rule: no, with production-like inputs (−3.60 [−7.40, +0.19]). Not shipped.
2. Calibration: as written fails 2020 and 2025 (flat rule fails 2020); noise-aware passes every season.
3. Input size: above the 10-point cap (−15.1 / +14.7); market slope 0.63, results 0.83 (Wednesday listing).
4. Sharpness against the market: not re-measured for the shadow version.
5. Real slate: nothing posts from it; the shadow log will show it on each Week from 15.
6. Production matches the test: the test now uses the Wednesday listing and the production-faithful fit; the fallback
   is labeled.
7. Leakage: every fitting input from earlier games; settings from 2017 to 2019.
8. Precision: whole percents.
9. Caveats: listing gap, fallback, settled replacements, fit definition and precision are in the whitepaper.

### Files changed in the response

* `nfl/availability.py`: atomic download (`fetch`), `ensure` keeps files and reports ages; `usual_qbs(decay)`,
  `team_starts`, `qb_flag_cost`, `qb_settled` (rules tested; the shipped shadow rule uses none of them); the value
  cache key includes the settings.
* `nfl/sim.py`: `AVAIL = False`, `SHADOW`, `STALE_DAYS`, `avail_used`, `shadow_margins`; `load_availability` uses and
  labels stale copies.
* `nfl/weekly.py`: whole percents; rule printed each run; `model`, `posted_picks` and `shadow` in the JSON; fallback
  footer line; record from the ledger with the backtest label.
* `nfl/pick_record.py`: `ledger`, `grade`, `ledger_record`, `posted_record`, `seed_backtest`, `--ledger`.
* `nfl/data/pick_ledger_2026.csv` (new): Weeks 1-13 backtest, Week 14 as posted.
* `nfl/data/availability_params.json`: shadow parameters (production-faithful refit, 2013-2025).
* `nfl/refresh.py`: reports failed downloads and kept copies.
* `nfl/review/injuries.py`: `fe_panel(walk=True)`, `fe_walk`, rule-aware `params_for`, `walk(listing="wed")`, parts
  `faithful`, `grid`, `response`; `fit` writes the shadow parameters.
* `nfl/review/wed_listings.py`, `nfl/review/wed_listings.csv` (new): Wednesday 10 AM listings, 2020-2026.
* `nfl/test_availability.py` (new): failure path, labels, frozen ledger.
* `docs/whitepapers/nfl-season-simulation.md`, `site/src/content/methods/nfl-season-simulation.md`.
* Not edited (outside my files): `docs/whitepapers/README.md` registry row 27 (should say "player availability in
  shadow, validated Dec 12"), `.github/workflows/daily-graphics.yml` (it commits `graphics/nfl/weekly` after a live
  post, which is where `posted_picks` and `shadow` live; the re-review response adds `nfl-ledger.yml` to lock them).

## Response to the re-review (Dec 12, night)

Statistician. The re-review (`docs/whitepapers/review/nfl-injuries-rereview.md`) passed the shadow version with
conditions R1 to R4. R1, R3 and R4 are closed below; R2 is the CHANGELOG entry above (updated), which goes into
`docs/models/CHANGELOG.md` with the merge, and Eric's OK on the posted-format changes is still pending. Nothing was
posted; every render went to a scratch copy of the tree.

### R1: posted picks are write-once

* `pick_record.ledger` now reads `nfl/data/pick_ledger_2026.csv` and nothing else. No JSON is read when the record is
  graded, so a re-render cannot reach it.
* A week is locked the first time a preview of it goes out live. Live is told apart from a dry run by the marker:
  `social/post.py` writes `graphics/posted/<date>-nfl-schedule.json` only with `--mode live`, and only once a platform
  returned a post URL; the posting workflow's "Record what went out" step runs only in live mode and commits the
  marker together with the JSON that was posted. A dry run or a local render writes the JSON but no marker, so it
  locks nothing. A marker without a URL (for example `{}`) does not count.
* `pick_record.lock_posted` reads each posted preview's JSON as of the first commit in which its marker holds a URL,
  so a later re-render in the working tree, or a later commit of one, is never read. A marker not yet committed reads
  the working tree. A shallow clone (the posting job checks out two commits) reads the working tree, because its
  oldest commit would look like the first post of everything. `lock_week` appends the week's rows and never touches a
  week already in the file; it checks that the earlier bytes are unchanged before the swap.
* Who writes: the new workflow `.github/workflows/nfl-ledger.yml` (full history) runs `python nfl/pick_record.py
  --lock` after every run of "Post NFL weekly graphics", with a Wednesday 6 PM ET backstop, and commits the file. On a
  pull request it runs the tests and a dry lock. `weekly.py` does not write the file: it would leave a tracked file
  changed and break the posting job's `git pull --rebase`. Instead `posted_record` counts a posted week the workflow
  has not locked yet from the same first-posted JSON, in memory.
* A deliberate repost does not change the ledger either. Correcting a locked week means editing the CSV by hand with
  Eric's OK.
* Tests (`nfl/test_availability.py`, a throwaway git repository per test): the reviewer's case C (re-render of a posted
  date, Week 14 and a later week, committed or not), case A (repost after Thursday's game with the marker deleted and
  re-added, 15 games instead of 16: the week keeps 16 rows) and case B (re-render with the model on, before and after
  the lock, committed or not: the lock reads the first-posted lines). Each asserts the file is byte-identical. Also: a
  render that never posts and an empty marker lock nothing; a dry lock writes nothing; the record counts a pending
  week without writing.
* End to end on a scratch copy of the tree with the reviewer's games files and `render.py`: rendering Dec 16 without
  a marker locked nothing; after a live marker, `--lock` added Week 15 (16 rows). Re-rendering Dec 9 today, reposting
  Dec 16 after Thursday's game and re-rendering Dec 16 with `sim.AVAIL = True` each left the file's hash unchanged, and
  Week 15 matched the first-posted JSON while the latest JSON differed. Weeks 1-14 are unchanged: `--ledger` prints
  118-75 and 94-83-7 today.

### R3: a time limit on the shadow's downloads

* `availability.ensure` and `fetch` take a total budget and a number of tries. Each curl call gets the time left
  (`--max-time`, `--connect-timeout`, a process timeout as a hard stop); once the budget is spent the remaining files
  count as failed with "time limit reached" and keep their earlier copies.
* The shadow uses 45 seconds and one try in all (`sim.SHADOW_BUDGET_S`); the posted line, if the model is ever switched
  on, uses 180 seconds and 3 tries (`FETCH_BUDGET_S`). The status names the limit, for example "download failed and
  no earlier copy of ...; time limit of 45 s reached", or "on (stale: ...; time limit of 45 s reached; using the copy
  from N hours ago)".
* Tests: against a local server that accepts and never answers, a 3-second pull of four stale files returned in about
  2 seconds with every good file byte-identical and no `.part` file; `shadow_margins` passes its own budget and one
  try, and comes back labeled.

### R4: check a download before it replaces a good file

* `availability.check_download` must pass before `os.replace`: the header holds the columns `Avail` reads, the file
  ends with a complete line and parses, every row is from the season asked for, and it keeps at least 90% of the rows
  of the copy it replaces. The 1,000-byte rule is gone (a real header-only file, 2012 snap counts, is 154 bytes).
* Tests: a 200 response with an HTML page, a file with fewer rows than the copy on disk, a file cut off mid-line and
  last season's file are each rejected with the reason, and the good files stay byte-identical. All 60 real nflverse
  files on disk (2012 to 2026) pass the check.

### Tests run

`OMP_NUM_THREADS=1 python -m pytest -q nfl/test_availability.py`: 22 passed (8 before the re-review response, the ledger
test rewritten for the file-only ledger, and 14 new ones covering the cases above).

### Files changed for the re-review

* `nfl/pick_record.py`: `ledger` reads only the file; `lock_week`, `posted_previews`, `lock_posted`, `--lock [--dry]`;
  `posted_record(pending=True)`.
* `nfl/availability.py`: `REQUIRED`, `MIN_KEEP`, `check_download`; `fetch` and `ensure` take a budget and tries and
  report the reason for each failure.
* `nfl/sim.py`: `FETCH_BUDGET_S`, `SHADOW_BUDGET_S`; `load_availability(budget_s, tries)` labels a time limit;
  `shadow_margins` uses the shadow budget with one try.
* `nfl/weekly.py`: comments only (the record reads the write-once ledger).
* `nfl/test_availability.py`: write-once ledger, time limit and download-check tests.
* `.github/workflows/nfl-ledger.yml` (new): locks and commits posted weeks.
* `docs/whitepapers/nfl-season-simulation.md`, `site/src/content/methods/nfl-season-simulation.md`, this file.
