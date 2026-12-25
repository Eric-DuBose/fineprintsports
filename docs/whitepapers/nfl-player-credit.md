# NFL player credit, impact and Player of the Game

Version 2.2 (December 9, 2026: credit now sits on the retrained EP and FP-WP). Registry entry 25. Code: `nfl/credit.py`, assembled in `nfl/recap.py`
(lines 373 to 402 and 790 to 794). Review scripts: `nfl/review/credit_review.py`, `nfl/review/credit_extra.py`
(both read the caches that `nfl/review/qc_sweep.py` builds).

## Summary

Each scrimmage play's house EPA and FP-WP win probability added (WPA) is handed to the players named in the
play-by-play; special-teams plays are credited to kickers, punters and returners; and a points-scale impact score picks
the Player of the Game from the winning side. The review rebuilt every decided 2026 game's player table and matched the
published Player of the Game in 192 of 192 games. It found one bookkeeping error that changes printed numbers: on
punts, the WPA given to the punter and returner ignores the sign of the play, so in 222 of the 920 punts that moved
win probability by more than a point, the net credit runs the opposite way from what happened. The exchange rate $b$
that converts WPA to points is fit on the whole season to date, including games played after the one being recapped;
re-rendering every 2026 recap with only earlier games would change one pick. The file `nfl/data/clutch_coef.json`
that the docs point to is no longer read by any code. There is no ground truth for "Player of the Game", so the
validation here is about consistency and stability, and the split-half test shows the credited EPA per play has about
the same week-to-week signal as yards per play for quarterbacks and less than yards per target for receivers.

Update, December 9: C1, C2 and C3 are fixed. Punt WPA now adds up to the play on every punt (222 reversals to 0), $b$
and the percentiles use only games through the recapped one, and safeties are credited to the team that scored. Against
a rebuild of all 192 decided 2026 recaps, three Player of the Game picks change: Week 1 New England at Seattle (Josh
Jobe to Drew Lock), Week 6 Carolina at Philadelphia (Tetairoa McMillan to Bobby Okereke), Week 12 Jets at Miami
(Isaiah Davis to David Bailey).

## What it feeds

The recap's Player of the Game card and "best in a loss" line (`recap.py` 790 to 794), the player table and the
"Who won it" scatter (`recap.py` 529 onward), the top-player list in the facts file (`facts["top_players"]`), and QC
check 2 (`nfl/qc.py` 22 to 26).

## Data

nflverse play-by-play for 2026 (decided games through Week 13), scored by the house EP model (`models.py`) and FP-WP
(`wp_model.py`) in `refresh.py`, merged with player ids by `recap.py` into the git-ignored cache
`nfl/data/pbp_2026_merged.pkl`. Scrimmage plays are passes and runs with a house EPA, less kneels and spikes:
23,561 plays, 11,993 of them dropbacks with a targeted receiver. Positions come from the nflverse 2026 roster file.

## The model

### Scrimmage credit (`credit.py` 55 to 89)

For a play $k$ with house EPA $e_k$ and offense WPA $w_k$:

* The quarterback gets $(e_k, w_k)$ on every dropback, sacks and scrambles included (lines 72 to 74).
* The targeted receiver gets $(e_k, w_k)$, except on an interception, where he gets the EPA an incompletion from the
  same spot would have produced, $e^{\mathrm{inc}}_k$, and the WPA scaled by the same share (lines 75 to 79):
  $$\tilde e_k = e^{\mathrm{inc}}_k, \qquad \tilde w_k = w_k \cdot \min\!\big(\max(e^{\mathrm{inc}}_k / e_k, 0), 1\big).$$
  $e^{\mathrm{inc}}_k$ is the house EP of the next down at the same spot minus the pre-snap EP; on fourth down it is
  minus the opponent's EP for first and ten at that spot (lines 32 to 47).
* The ball carrier gets $(e_k, w_k)$ on designed runs (line 81).
* When $e_k < 0$, the defenders who ended the play share $(-e_k, -w_k)$ evenly: the interceptor, else the sacker or
  half-sackers, else the tacklers on the defense and the first pass defender; if that leaves nobody, whoever forced or
  recovered the fumble for the defense (`defenders()`, Dec 22, 2026). Defenders get nothing on plays the
  offense won.

Each play also gets a competitive-time weight $c_k = 1$ when the offense's pre-snap FP-WP is between 0.05 and 0.95
and $c_k = 0.25$ otherwise (lines 50 to 52).

### Special teams (`credit.py` 98 to 154)

With $\hat p$ the field-goal make model and $\bar x = 0.945$ the assumed extra-point rate, a kicker gets
$3(\mathbf 1_{\text{made}} - \hat p)$ per field goal and $\mathbf 1_{\text{good}} - \bar x$ per extra point. A kickoff
returner gets the receiving team's EP after the return minus the league kickoff value. On a returned punt, with
$\mathrm{EP}_{\text{catch}}$ the receiving team's EP at the catch spot and $\mathrm{EP}_0$ the punting team's EP
before the snap, the punter gets $-\mathrm{EP}_{\text{catch}} - \mathrm{EP}_0$ and the returner gets
$\mathrm{EP}_{\text{after}} - \mathrm{EP}_{\text{catch}}$. Each role is then centered on its league mean per play
(`st_credit`). Punt WPA $w_k$ (the punting team's view) is split by the size of each man's EPA, so that punter minus
returner equals the play (since December 9):
$$w^{P} = w_k\,\frac{|e^{P}|}{|e^{P}| + |e^{R}|}, \qquad w^{R} = -w_k\,\frac{|e^{R}|}{|e^{P}| + |e^{R}|}.$$
Before, each share was $|w_k|\,\operatorname{sgn}(e)$ times the same fraction, which ignored which way the play went (C1).

### Impact and the pick (`credit.py` 156 to 172)

For player $j$ in a game,
$$I_j = \sum_k c_k\, e_{jk} + \frac{W_j}{b}, \qquad b = \frac{\sum_i E_i W_i}{\sum_i E_i^2},$$
where $W_j$ is his total WPA and $b$ is the least-squares slope of WPA on EPA through the origin across every 2026
player-game that kicked off no later than the recapped game (`recap.py`; every player-game in the cache before December 9). The Player of the Game is the highest $I_j$ on the winning team among
players with positive EPA and positive WPA; if no one qualifies, the highest $I_j$ on the winning team.

Why this form: splitting each play among the players the play-by-play names is the approach of Yurko, Ventura and
Horowitz (2019, nflWAR), and the interception counterfactual follows the same idea of charging a player only for what
was his. Converting WPA to points with a league slope puts a game-deciding play and a steady day on one scale.

## Assumptions

* The named players own the play. Linemen and uncredited coverage players get nothing.
* The quarterback and the targeted receiver each own all of a completed or incomplete pass, so a pass is counted
  twice on the offense's side. Credited offense EPA does not add to team EPA and is not meant to.
* A defender owns the whole of a failed play he ended, interception returns included, and owns nothing of a play the
  offense won.
* One exchange rate holds for every position and game state.

## Validation

There is no observed "right" Player of the Game, so there is no out-of-sample error to report. The checks below are
the ones the model can fail.

### Replication

| Check | Result |
|---|---|
| Player of the Game rebuilt by the review vs the facts file each recap wrote | 192 of 192 identical (EPA and WPA to 1e-6) |
| Picks with EPA or WPA at or below zero | 0 |
| Pick equals the winner's top WPA player | 82.3% |
| Pick equals the winner's top EPA player | 67.2% |
| Highest impact in the whole game belongs to someone other than the pick | 17.2% (33 games) |

### Who wins it

| Position | QB | LB | WR | DB | RB | TE | DL | K | P |
|---|---|---|---|---|---|---|---|---|---|
| Players of the Game, 192 games | 84 | 29 | 28 | 21 | 12 | 6 | 6 | 3 | 3 |

Defenders take 56 of 192 (29%). The asymmetry in the credit rule (defenders gain on failed plays and never lose on
successful ones) is part of the reason; their median EPA as Player of the Game is 7.7 against 10.8 for offensive
picks.

### Stability

| Change | Picks that change (of 192) |
|---|---|
| $b$ fit only on games before the recapped game | 1 |
| $b$ from the old `clutch_coef.json` (0.01879 instead of 0.02027) | 1 |
| $b \times 0.8$ | 4 |
| $b \times 1.2$ | 5 |
| No garbage-time discount ($c_k = 1$) | 18 |
| EPA only ($b \to \infty$) | 50 |
| WPA only ($b \to 0$) | 34 |

The pick is not sensitive to the exact $b$. It is sensitive to the garbage-time weight and to the choice of mixing EPA
and WPA at all, which are design choices the methods page states. $b$ fit on earlier games only ranged from 0.0199 to
0.0232 over the season.

### Split-half reliability

Players with enough plays in both odd and even weeks of 2026; correlation of their per-play average between the
halves (`credit_extra.py`, part 4). Small samples: treat differences under about 0.1 as noise.

| Measure | Players | Odd vs even weeks $r$ |
|---|---|---|
| QB house EPA per dropback | 26 | 0.54 |
| QB nflverse EPA per dropback | 26 | 0.57 |
| QB yards per dropback | 26 | 0.51 |
| Receiver EPA per target, credit v1 (full interception) | 68 | 0.22 |
| Receiver EPA per target, credit v2 (incompletion counterfactual) | 68 | 0.26 |
| Receiver yards per target | 68 | 0.38 |

The v2 interception rule makes receiver credit a little more repeatable than v1. Receiver EPA per target is still
less repeatable than plain yards per target, which is a reason to keep receiver credit as a description of one game
and not to rank receivers by it over a season.

## Sanity checks

* Season sums (`credit_review.py`, part 1): total house EPA on the 23,561 plays is +35.9; credited offense EPA is
  +3,338.6 and credited defense EPA +9,108.0. The offense number is large because each targeted pass is counted for
  both the passer and the receiver; the defense number is large because defenders are credited only on failed
  plays. Both follow from the stated rules.
* The interception split: a receiver's charge on an interception is never worse than the incompletion's
  (line 76 checks $e_k < e^{\mathrm{inc}}_k$ before swapping) and the WPA share is clipped to $[0, 1]$.
* Special-teams role means are centered per role, so a league-average punt or return scores 0.

## Errors found in this review

| # | Severity | Where | What | Status |
|---|---|---|---|---|
| C1 | could publish wrong | `credit.py` 140 to 141 | Punt WPA is $|w_k|$ split by the sign of each man's EPA, so it ignores which way the play moved win probability. Of 1,462 punts in 2026, 920 moved WPA by more than a point; on 276 of them the punter's WPA has the opposite sign to the play, and on 222 the net credit to the punting team (punter minus returner) does. Season total: the plays gave the punting teams +0.11 WPA; the credit gave them −0.97. Mean gap per punt 1.0 point. | fixed Dec 9: net credit equals the play on all 1,462 punts (differences only at rounding level); punts with the net credit reversed 222 to 0; season total to punting teams −0.97 to +0.11 |
| C2 | could publish wrong | `recap.py` 374 to 377; 529 onward | $b$ and the scatter percentiles use every 2026 player-game in the cache, including games after the recapped one, so a re-rendered recap can change. Today this moves 1 pick of 192. | fixed Dec 9: games that kicked off no later than the recapped one. With C1 and C3, 3 of 192 picks change against the review's rebuild (listed in the summary) |
| C3 | could publish wrong (rare) | `credit.py` 114 | `ep_after` treats every safety as scored against the offense of the play. On a punt the safety can go to the punting team (muffed punt downed in the end zone); the punter and returner are then credited the wrong way. Same root cause as E2 in the EP paper. | fixed Dec 9 with E2 (reads `posteam_score_post`); no 2026 punt has had a safety, so no 2026 number changes |
| C4 | cosmetic | `credit.py` 98 | Extra-point rate 0.945; observed 0.955 to 0.959 each season since 2023. Kicker role is centered, so only the split between extra points and field goals moves. Same as E4 in the EP paper. | held for Eric (a setting) |
| C5 | cosmetic | `nfl/data/clutch_coef.json`; methods page `nfl-win-probability-clutch.md` | No code reads `clutch_coef.json` (b = 0.01879). The methods page says $b \approx 0.019$; today's fit is 0.0203. | page fixed Dec 9 ("about 0.02, refit for each recap"); the file stays because `nfl/review/credit_extra.py` reads it as the old value; nothing in the pipeline reads it |

## Limitations

* Credit is only as good as the house EP and FP-WP under it. The EP spikes in the EP paper (E1) reached credit
  directly; both 2026 QC holds were quarterbacks on such snaps. Since the December 9 retrain (EP candidate B, FP-WP
  refit on it, field-goal curve held flat past 79 yards) one hold remains. Rebuilt with the new models, 37 of the 192
  decided 2026 games name a different Player of the Game than the review's sweep, which ran before the C1 to C3
  fixes (those account for 3); the rest come from the retrain. Many picks are near ties between two or three
  players, so small EPA and WPA changes reorder them. Recaps already posted are not rebuilt.
* Offensive linemen, most coverage players and kick-coverage units are invisible.
* The quarterback and receiver both receive the full pass, and defenders receive only failures. The Player of the
  Game is a choice among players scored on different footings.
* With no outcome to predict, the pick cannot be validated against truth; stability and replication are what this
  paper can show.

## Improvements

| Idea | Measured | Verdict |
|---|---|---|
| Interception counterfactual for receivers (v2, shipped Dec 8) | receiver split-half $r$ 0.22 to 0.26 | keep |
| Freeze $b$ to games before the recapped one | 1 pick of 192 changes | shipped Dec 9 (C2) |
| Conserve punt WPA: punter $w_k \cdot s^P$, returner $-w_k \cdot s^R$ with $s$ the EPA shares | net credit then equals the play's WPA on every punt by construction (C1 measures today's gap) | shipped Dec 9 (C1) |
| Garbage-time weight | moving 0.25 to 1 changes 18 picks | keep 0.25; it is the stated design |
| Split pass credit between QB and receiver by completion probability (not tested) | | proposed; would make offense credit add to team EPA |

## Reproduce

From the repo root:

```
python nfl/review/qc_sweep.py          # rescoring + 192 recaps with NO_RENDER=1; writes git-ignored caches
python nfl/review/credit_review.py     # /tmp/nfl-review/credit_review.json, credit_potg.pkl
python nfl/review/credit_extra.py      # /tmp/nfl-review/credit_extra.json
```

## Version history

* 2.3 (Dec 22, 2026): only tacklers on the defense get defensive credit. The play-by-play also lists the offensive player who
  tackles a returner, so a Patriots lineman was credited as a Chiefs defender in Week 15; 30 plays in 28 games of 2026 had
  this. The recap now prints half of a player's win probability added, since a passer and his receiver were each given the whole
  play and the numbers on one side could pass 100. The credit behind the Player of the Game pick is unchanged.
* 2.2 (Dec 9, 2026): EP retrained with candidate B and FP-WP refit on it (EP and FP-WP papers); Player of the Game
  changes on rebuild counted above. No change to the credit formulas.
* 2.1 (Dec 9, 2026): C1, C2, C3 fixed; C4 held for Eric; methods page corrected for C5.
* 2.0 (Dec 8, 2026, PR 70): interception split, special teams, garbage-time weight, impact-based Player of the Game
  from the winning side.
* 1.0 (Dec 7, 2026): full credit to QB and receiver, nflverse WP, Player of the Game by WPA from either side.

## References

* Yurko, R., Ventura, S. and Horowitz, M. (2019). nflWAR: a reproducible method for offensive player evaluation in
  football. *Journal of Quantitative Analysis in Sports* 15(3), 163 to 183.
* Baldwin, B. (2021). nflfastR EP, WP, CP, xYAC and xPass models. *Open Source Football.*
