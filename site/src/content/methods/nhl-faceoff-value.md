---
title: "What a faceoff is worth"
dek: "Expected goals in the 20 seconds after a draw, and why it takes about 66 wins to make a goal."
sport: nhl
version: "1.1"
updated: 2026-12-09
order: 14
---

## Summary
Winning a faceoff gives your team the puck, but only for a moment. We measure what that moment is worth by adding up
the expected goals each team creates in the 20 seconds after every draw. Across the 2026-27 season so far, winning a
draw instead of losing it is worth about 0.015 goals on average, or one goal per 66 extra wins. In a team's own
offensive zone it is worth more (one goal per 56 wins); at center ice, much less (one per 115). Earlier seasons put
the figure between 54 and 66, so treat it as a range rather than a constant.

## Definitions
For draw $f$ at time $t_f$, let $W_f$ be the team that won it and $t_{f+1}$ the time of the next draw. The window is

$$
\mathcal{W}_f = \big(t_f,\ \min(t_f + 20\text{ s},\ t_{f+1})\big].
$$

The window opens just after the draw: a shot logged in the same second as the draw is almost always the shot that
caused the stoppage, so it is left out.

The winner's net expected goals are

$$
N_f = \sum_{i:\,t_i \in \mathcal{W}_f,\ \text{team}_i = W_f} \hat p_i \;-\; \sum_{i:\,t_i \in \mathcal{W}_f,\ \text{team}_i \ne W_f} \hat p_i ,
$$

with $\hat p_i$ the FP-xG of each unblocked shot. Draws are grouped by zone $z \in \{O, N, D\}$ from the winner's point
of view, and $\bar N_z$ is the mean.

## The value of a win
The useful number is not $\bar N_z$ but the *swing*: what a team nets when it wins a draw at a dot minus what it nets
when it loses one there. Losing an offensive-zone draw means the other team won a defensive-zone draw, so

$$
V_O = V_D = \bar N_O + \bar N_D, \qquad V_N = 2\,\bar N_N, \qquad
\bar V = \frac{\sum_z n_z V_z}{\sum_z n_z}, \qquad \text{wins per goal} = 1/\bar V .
$$

## Results (2026-27 to Dec 8, 28,302 draws)

| Zone (winner's view) | Draws | xG for | xG against | Winner's net $\bar N_z$ | Swing $V_z$ | Wins per goal |
|---|---|---|---|---|---|---|
| Offensive | 9,773 | 0.0305 | 0.0070 | +0.0236 | 0.0180 | 56 |
| Neutral | 8,847 | 0.0097 | 0.0053 | +0.0043 | 0.0087 | 115 |
| Defensive | 9,682 | 0.0076 | 0.0131 | −0.0056 | 0.0180 | 56 |
| All draws | 28,302 | | | | 0.0151 | **66** |

A team that wins 55% of its draws instead of 50% over a season of about 4,500 draws gains about 225 wins, or roughly
3.4 goals, which is about half a standings win. Faceoffs matter a little, and most of that little is in the offensive
zone.

## On our recaps
The faceoff rink shows each of the nine dots with a split circle for draws won by each team, sized by the number of
draws, and labels dots where a team created real xG off its wins. The side panel gives total draws won and each team's
xG within 20 seconds of a won draw, as a share of its total.

## Limitations
- The 20-second window is a convention. Most of a draw's effect is gone by then, but a long offensive-zone shift can
  start with a draw and outlast it.
- This measures the average value. A set play off a key late draw with the goalie pulled is worth more.
- We do not adjust for score state or for which players took the draw.

## Reproduce
`nhl/game/validate.py` (section "Faceoff value"), `nhl/game/gamedata.py` (per-game dots).

## Changelog
- **1.1 (Dec 9, 2026):** shots in the draw's own second left out (they came before it). With the retrained FP-xG
  this moves the figure from 73 to 66 wins per goal; most of the change is at center ice, where a goal and the draw
  after it share a second. The per-game faceoff impact on recaps is now exact instead of simulated.
- **1.0 (Dec 7, 2026):** first version.

## References
- Berkery, T., Seibold, C., Stevens, M., Nam, J. and Dahbura, A. How much do faceoffs matter? Translating faceoffs to goals, wins and championships in hockey. MIT Sloan Sports Analytics Conference research paper.
- Czuzoj-Shulman, N., Yu, D., Boucher, C., Bornn, L. and Javan, M. (2019). Winning is not everything: a contextual analysis of hockey face-offs. MIT Sloan Sports Analytics Conference; arXiv:1902.02397.
- See also our FP-xG paper for $\hat p_i$.
