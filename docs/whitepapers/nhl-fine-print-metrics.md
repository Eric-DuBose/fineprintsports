# Fine Print metrics: six team numbers of our own

Code: `site/scripts/export/nhl_deep.py` (the "Fine Print team metrics" block), which writes `metrics.json` for the
/nhl/metrics/ page, the team pages and head to head. Added December 23, 2026. Site only.

## Summary
Six team numbers built from house models: two from the live win probability (comebacks against the odds and leads
closed out) and four from FP-xG (the push after conceding, danger allowed while short-handed, danger allowed in the
shift after an icing, and who drives a close third period). Each is shown for all 32 teams with its league rank, the
value over the last 10 games and a trend arrow, plus a 10-game rolling line. The two built on win probability check the
model's calibration as a by-product: this season teams won 18.8% of games after falling to a 25% win chance or lower,
against 18.6% expected, and 85.7% of games they led after two periods, against 85.3% expected.

How much of each number carries from one half of a season to the other (the correlation across teams between odd and
even games, the split-half check printed on the page):

| Metric | 2025-26, full season | 2026-27 through Dec 22 |
|---|---|---|
| Escapes | 0.11 | -0.36 |
| Lead Holds | 0.10 | -0.14 |
| Answer Back | 0.27 | 0.05 |
| Short-Handed Danger | 0.42 | 0.22 |
| After the Icing | 0.24 | 0.33 |
| Third-Period Push | 0.37 | 0.08 |

Escapes and Lead Holds describe what happened and carry almost nothing forward: they are mostly the bounces of a few
games. The four xG metrics carry some signal over a full season and little after 37 games. The page says so; none of
the six feeds a prediction.

## Data
NHL play-by-play for 2026-27 (`nhl/game/data/events_*.csv.gz` and `live/`), unblocked shots with FP-xG from the
production fit (`pregame_v3.build()`), finals from `games_20262027.csv`. The live win probability is the house model
v2 ([live win probability](nhl-live-win-probability.md), `gamedata.fit_wp`), refit for this export on every earlier
season's events, with the pregame v3 walk-forward chance as its pregame prior; so every 2026-27 game is out of sample
for it.

## Escapes
For team $t$ in game $g$, let $w_{t}(e)$ be its live win chance after event $e$ (starting from the pregame chance at
puck drop). Let $\tau_g$ be the first event with $w_t \le 0.25$, if there is one, and $W_g$ = 1 if $t$ won. Then

$$\mathrm{Escapes}_t = \sum_{g:\ \tau_g\ \mathrm{exists}} \big(W_g - w_t(\tau_g)\big).$$

If the win chance is calibrated it behaves like a fair bet from any moment on, so the wins a team should take from
those spots add up to $\sum w_t(\tau_g)$. Above zero: more comebacks than the spots were worth. The first crossing is
used, not the lowest point, because the lowest point is only known after the fact and a team at its lowest point
recovers less often than the chance at that moment says. A team whose pregame chance is already 25% or lower counts
from puck drop. The page also lists the wins from the lowest win chances this
season and the counts behind each team's number.

## Lead Holds
For every game a team leads after 40 minutes, $\ell_g$ is the live model's chance to win from that score with 20
minutes left at even strength (the pregame prior included):

$$\mathrm{Holds}_t = \sum_{g:\ \mathrm{led\ after\ two}} \big(W_g - \ell_g\big).$$

Above zero: it closes out more leads than a typical team with the same leads. The page lists the leads after two
periods with the highest chance that were lost.

## Answer Back
For each goal team $t$ concedes in regulation (empty-net goals left out), the window runs 120 seconds of game clock,
ending early at the next goal or the end of the period. With $X^{f}$ and $X^{a}$ the FP-xG of the unblocked,
non-empty-net shots for and against $t$ inside all of its windows:

$$\mathrm{Answer}_t = 100\,\frac{X^{f}}{X^{f} + X^{a}}.$$

Fifty means the game stayed even after conceding; higher means the team pushed back. The counts beside it are the goals
conceded and the goals the team scored inside the window.

## Short-Handed Danger
Time short-handed comes from the gaps between recorded events: each event's situation code holds until the next event
in the same period (capped at 10 minutes, which never binds in practice), and a team is short-handed when it has fewer
skaters on the ice than its opponent with both goalies in. With $X^{a}_{\mathrm{SH}}$ the FP-xG of the opponent's
unblocked shots in those states (the shooting team with more skaters, its goalie in) and $T_{\mathrm{SH}}$ the
seconds:

$$\mathrm{SHD}_t = 3600\,X^{a}_{\mathrm{SH}} / T_{\mathrm{SH}}.$$

Lower is better. Shown once a team has 10 or more minutes short-handed. The event-gap clock is the same estimate the
house uses for offensive-zone time ([zone time](nhl-zone-time.md)); it runs a little long when play goes on without a
recorded event.

## After the Icing
An icing is the stoppage before a faceoff whose recorded reason is "icing". The team that iced it is the one taking
the faceoff in its own end (the faceoff's zone is recorded from the winner's side: "D" means the winner iced it, "O"
means the loser did). After an icing that team cannot change skaters. The window starts at that faceoff and runs 40
seconds or to the next stoppage, goal, penalty or period end. Per 100 icings:

$$\mathrm{Icing}_t = 100\,\frac{\sum_{\mathrm{icings}} X^{a}_{\mathrm{window}}}{n_{\mathrm{icings}}}.$$

Lower is better. Shown once a team has 10 icings.

## Third-Period Push
The team's share of 5-on-5 FP-xG in third periods while the score is within one goal (score at the moment of each
shot, no pulled goalie):

$$\mathrm{Push}_t = 100\,\frac{X^{f}_{3,\le 1}}{X^{f}_{3,\le 1} + X^{a}_{3,\le 1}}.$$

## Rank, last 10 and trend
Rank 1 is the best of the 32 (highest, or lowest for the two danger numbers). "Last 10" is the same formula over the
team's last 10 games. The arrow compares it with the season: for Escapes and Lead Holds the season total is first put
on a per-10-games scale and a change under 0.25 wins reads as flat; for the other four, a change under 5% of the season
value reads as flat. The rolling line is the last-10 value after every game from the 10th on.

## Split-half check
For each metric, the value on a team's odd-numbered games against its value on its even-numbered games, correlated
across the 32 teams (`split_half` in `metrics.json`, recomputed every morning). The 2025-26 column above came from
running the same export as of June 1, 2026 (`nhl_deep.py OUT 2026-06-01 --skip-history`), with the live model refit on
the seasons before 2025-26.

## Limits
- **Event-gap time.** Short-handed time is estimated, not read from shift charts, which this page does not use.
- **Strength at 40:00.** Lead Holds evaluates the win chance at even strength at the start of the third; a team on a
  power play at that moment is slightly understated.
- **Sample size.** At 37 games a team has a few dozen windows for Answer Back and fewer than 20 qualifying games for
  Escapes and Lead Holds. Read the counts next to each number.
