# NHL re-sign cost (v2.4)

Code: `nhl/contracts/resign.py`. Feeds: the contract table on the on-demand player card (`nhl/players/card.py`). Not posted.

## What it answers

If a player signed a new deal starting July 1 of a given year, what would it pay per year and how long would it run? One
price and one length. Eric asked for this on Dec 25 2026 in place of v1's range: a number built on the player's relative
rank and what the market pays for that rank. It does not know his agent, his team's cap room or a trade request.

## Data

- `nhl/contracts/signings.csv`: 501 deals (443 skaters, 58 goalies) from the 2024, 2025 and 2026 summers, typed in from news
  stories. Mostly $1M a year or more. In-season signings with a known date use play up to that day; the rest use July 1.
- `nhl/contracts/contracts.csv`: current deals signed before 2024, added by hand with a link when a card is asked for.
- `nhl/contracts/offers.csv`: offers a player is reported to have refused, with the date it was reported and a link.
- `nhl/contracts/seasons.csv.gz`: every player's NHL season totals and birth date since 2005-06 (`fetch_seasons.py`), for aging and leaving the league.
- Play: our game files since 2021-22. Ages and NHL service: `nhl/players/data/`. Sources: docs/data/SOURCES.md.

## Method

1. **Rank.** On the day of the deal, every active player gets a score from goals, assists, expected goals, ice time and
   share of games played (goalies: goals saved above expected, save percentage, share of starts). Games count half as much
   every 365 days, with 40 games of average play mixed in. The weights are learned from pay with age and free agency held
   equal. Players are ranked among forwards, defensemen or goalies.
2. **Market, skaters.** A Poisson curve gives pay as a share of the average cap over the deal's first three seasons, from
   log(rank + 200) (defensemen's ranks count double, since half as many play), age, free agency and a term for the latest
   summer's prices. A better rank never prices lower. An earlier curve priced the No. 1 forward below the No. 5 and was dropped.
3. **Market, goalies.** Priced on the play behind the rank. Pricing on the rank alone missed by $1.29M against $1.12M.
4. **Length.** Skaters: a Poisson curve on years past the first, same inputs, so length shrinks by a share for each year of age. Goalies: a ridge line on the same inputs.
   **Aging.** Before pricing, his play is moved from today to the July 1 the deal starts. See "Aging and leaving the league".
5. **Refused offers.** If he is reported to have refused an offer for that deal, the price becomes the middle of the
   outcomes above that offer, using how far top players' real prices have landed from the model (0.213 on the log scale).
   The length is at least what the team offered. This step is a rule and has not been tested on enough cases.
6. The cap path is the one known on the signing date. Now: $104.0M (2026-27), $113.5M (2027-28, projection), $127.5M
   (2028-29, first estimate), then 4.6% a year: the cap's own compound growth from the first cap ($39.0M, 2005-06) to 2025-26 ($95.5M).
   Eric asked for the long-run rate in place of the recent jumps. Ending the window a year earlier or later gives 4.4% or 4.8%, and rates from 3% to 6% move a price by under $0.05M. Limits: 20% of the cap; seven years with his own team (eight
   before Sept 16 2026). The model never learns from his own deals or from deals signed later.

## Comparables

`comparables()` returns the four players most like him (Eric, Dec 25 2026: "player comps that the player is most like"), each as he was on the day he
signed: nearest in goals, assists, expected goals, ice time and games played (goalies: goals saved above expected, save percentage, starts), each
counted as much as teams pay for it. Same position group, signed earlier, never himself, one deal per player. Age is shown but is not part of the match.
The card prints each deal as signed and as its share of the cap in the season his own next deal starts. They do not feed the price.

## Inputs tested and left out (Dec 26 2026)

Shots, power-play goals, hits, blocks, takeaways and giveaways, and faceoffs did not lower the miss. Plus-minus did (+$0.044M [+0.012, +0.077]), but the
Model Reviewer showed the gain is his team's results: the team average alone gains +$0.048M and his own number against his team's gains +$0.003M [-0.017, +0.024].
It moved defensemen on good teams by up to $3.5M, so it is out. On-ice shot share from shift reports is the next thing to test once more than one season is on file.

## Evidence

Forward test, earlier summers only, v1 against v2 on the same deals:

| | Deals | v1 average miss | v2 average miss | Gain [95% interval] |
|---|---|---|---|---|
| All skaters | 287 | $1.15M | $1.16M | -$0.01M [-0.08, +0.07] |
| Top-ranked skaters (60 forwards, 30 defensemen) | 25 | $2.12M | $1.73M | +$0.39M [-0.13, +0.93] |
| Goalies | 39 | $1.05M | $1.12M | -$0.06M [-0.13, 0.00] |

**v2 has not been shown to be more accurate than v1.** It ships because Eric asked for this design. It is level with v1
overall and leans less low on stars (-$0.93M against -$1.88M). Pricing everyone at the median misses by $2.31M (2025) and $2.80M (2026).

The card prints the error from a test that works the way the card does: 2026 deals held out, the rest of 2026 known.

| Price | Deals | Average miss | Lean | Length miss |
|---|---|---|---|---|
| Top skaters (top rank, or priced at $8M+) | 17 | $2.05M | +$0.23M | 1.9 years |
| Other skaters | 119 | $1.08M | -$0.09M | 1.4 years |
| Goalies at $5M+ (forward test, both summers) | 7 | $1.48M | +$0.47M | 1.3 years |
| Goalies under $5M (forward test, both summers) | 32 | $1.04M | -$0.49M | 0.6 years |

Refused offers, checked on two known cases with only earlier deals. Kirill Kaprizov refused $16M: $17.2M with the rule,
paid $17.0M. Mikko Rantanen was reportedly offered $12.5M: $14.1M with the rule, $11.6M without it, paid $12.0M. One better, one worse.

## Known limits

- **Nikita Kucherov** was $13.2M before his refused $15M and $16.7M after it; with his play aged to July 2027 (v2.4) he is $16.4M. The spread moves that between $16.0M and $17.6M.
  Before the offer, the flat-top setting moves him from $14.9M (at 70) to $12.5M (at 400), and resampling the deals from $12.0M to $14.3M.
- The 200 and the 365 days were picked by cross-validation on the same three summers, so the tests flatter the model a little.
- The latest-summer term adds about $1.6M to a star. Its gain is unproven: +$0.10M [-0.01, +0.21] overall, -$0.23M [-1.14, +0.68] for stars.
- The top of the market is thin. Young stars can hit the 20% limit (the card says so), and it puts 30 skaters at $15M or
  more for 2027 when the file has five such deals.
- Goalies: no tested price was above $7.4M, so prices past that are a stretch. The card says so.
- It can't see prospect value: Tristan Luneau got $7.2M a year after 14 NHL games.
- Reviewed by the Model Reviewer on Dec 26 2026: skaters passed with conditions, goalies blocked until the card printed the
  $5M+ miss and the highest tested price. All conditions were then made. The reviewer would have printed $13.2M for
  Kucherov with the offer as a note; the card prints $16.7M and the $13.2M in the fine print, because Eric wants the refused offer to count.

## Goalies (v3, Dec 27, 2026)

Eric asked how other models price goalies and what ours lacked. It read three years of play and nothing else, from 58 deals, so one bad or hurt season sank a proven starter: Demko $3.6M against $8.5M paid, Bobrovsky $2.1M against $7.0M, Markstrom $2.7M against $6.0M.

**Data.** `nhl/contracts/goalie_deals.csv`, 474 more goalie deals back to 2003, from the public-domain dataset github.com/ehlersio/nhl-contracts (see SOURCES.md). 274 deals since 2010 train the model: not entry-level, 10 or more NHL starts in the three seasons before. Deals before July 2024 come from archived pages that list only goalies still under contract or on a list in July 2024, so older summers hold survivors only. The Model Reviewer looked for an upward bias from that and found none.
Our own file was checked against it and six rows were corrected from club or NHL.com stories: Kochetkov is $3.95M, not $2.7M; Dobes's deal starts in 2027-28; McMichael $6.75M, Haula $3.6M, Stenlund $2.75M, Duhaime three years. Merilainen's 2025-26 deal had the wrong start year.

**What it reads** (`nhl/contracts/goalies.py`): share of the schedule he started and saves above a league-average goalie, each season counting half the one after it; his best two workloads of the last four seasons; career starts; his last deal's share of the cap (separate flags when he is coming off an entry-level deal or no earlier deal is on file); age; free agency. Ridge on the square root of the share of the cap. The same inputs give the length.

**Evidence.** Each summer priced from earlier summers only. Intervals resample goalies.

| | Deals | Old | New | Gain [95% interval] |
|---|---|---|---|---|
| 2025 and 2026, average miss | 39 | $1.14M | $0.94M | $0.19M [-0.01, 0.40] |
| The same, root mean squared miss | 39 | $1.64M | $1.31M | $0.33M [0.08, 0.55] |
| Those paid $5M or more, average miss | 10 | $2.25M | $1.95M | |
| Length, average miss | 39 | 0.74 years | 0.66 years | |
| 2018 to 2024 (the old model has no data there) | 172 | | $0.74M | |

69% of the 39 landed within $1M. **On the average miss the gain is not proven on 39 deals.** Big misses did shrink. Half-life and ridge strength were picked on 2018 to 2024 only, out of four half-lives and three strengths; one year is the clear pick and strengths of 1 and 3 tie. We had looked at 2025 and 2026 for other versions before that, so those 39 are not a clean first look. The next clean test is the summer of 2027.
Past pay helps a little: $0.01M on 2018 to 2024 and $0.05M on 2025 and 2026. More deals and a longer record do most of the work.
Goalies paid $5M or more still come out $1.4M low on average (Demko $4.6M, Bobrovsky $3.4M, Markstrom $4.2M). Part of that is the choice of group: deals picked because the pay was high will always look underpriced.
**Goalies with fewer than 10 starts in three seasons** get the median of what such goalies signed for before, never the model. Learning from starters, it priced them too high: over 76 such deals since 2018 the median pay was $0.775M.

| Average miss, deals of goalies with fewer than 10 recent starts | 2018 to 2024 (60) | 2025 and 2026 (16) |
|---|---|---|
| The model | $0.25M | $0.56M |
| The model, trained on these goalies too | $0.21M | $0.58M |
| Median pay of such goalies (in use) | $0.16M | $0.17M |

The gain is $0.09M [0.03, 0.15] and $0.39M [0.19, 0.61]. This rule cannot see a prospect coming: Fedotov ($3.3M), Wallstedt ($2.2M), Askarov, Cossa and Kochetkov ($2.0M each) all signed far above the median.
Goalies just past the line still look dear. With 10 to 19 recent starts the model runs $0.14M high on 25 deals from 2018 to 2024 and $0.75M high on 4 since. DiPietro has exactly 10 and comes out at three years at $2.8M. The line stays at 10, because moving it now would be fitting to results already seen.

A hot half season moves a price a lot. Joel Hofer comes out at $10.8M a year for 2027, 9.5% of the cap; tests since 2018 reached 10.5%.

**Model Reviewer, Dec 27 2026: pass with conditions, all made.** A season under way before we have game logs no longer counts as missed time, one contract filed under two start years counts once, and unknown past pay has its own flag. The card prints a goalie's price to $0.1M with the typical miss in the bottom line; at $5M or more that miss rests on five deals.
Prices for all 29 goalies whose deals end in 2027, from this version and the one before, are logged in `nhl/contracts/predictions/` and get graded when they sign.

## Aging and leaving the league (v2.4, Dec 26, 2026)

Eric, on a card that gave John Carlson 4 x $7.55M starting at age 38: "Not sure we're accurately assessing aging and likelyhood of when players retire." He was right three ways: length was a straight line that missed badly at the end of careers (all eight skater deals on file at 38 or older ran one year), play was held at today's level however far off the deal was, and nothing asked whether he would still be in the league. Code: `nhl/contracts/later.py`.

**Length.** On deals left out in turn, the skater miss falls from 1.43 to 1.31 years (gain 0.12 [0.07, 0.18], 443 deals). On later summers only, the gain is 0.05 [-0.03, 0.13] over 287 deals, the squared miss is a little worse (3.45 to 3.59) and players under 30 are clearly worse by that measure. It ships as part of the redesign Eric asked for, not as a proven gain. Goalies showed none and keep the old line.

**Aging.** Learned from each player's form after a season against his form one to eight years later, for players still in the league. Checked on 2016 onward after learning only from earlier seasons, it cuts the squared miss in a skater's rank (log scale) from 0.064 to 0.045, and for those 34 or older from 0.074 to 0.037. On real deals, priced from play measured years before the signing, with aging learned only through 2023:

| Skaters, measured | Miss, play held | Miss, play aged | Gain [95% interval] |
|---|---|---|---|
| 1 year early (437 deals) | $1.41M | $1.35M | [0.01, 0.10] |
| 2 years early (403) | $1.67M | $1.54M | [0.05, 0.22] |
| 3 years early (221) | $1.98M | $1.69M | [0.16, 0.43] |

Deals of $8M or more and goalies show no proven gain. Nothing beyond three years is tested on price. The card's typical miss grows by the same test (1.2, 1.37 and 1.5 times at one, two and three years) and says "or more" past three.

**Leaving the league.** The chance he plays 10 or more NHL games in the season the deal starts, or a later one, from age, rank, position and years ahead. Season totals alone were too gloomy partway through a season (they count late call-ups, and the league has grown), so two numbers per group correct the odds on replays of the card's own view on four dates a season since 2021-22. Checked on seasons outside the correction:

| Skaters given | Cases | Said | Happened [95% interval] |
|---|---|---|---|
| Under 20% | 542 | 13% | 20% [13, 30] |
| 20 to 35% | 851 | 28% | 32% [26, 39] |
| 35 to 50% | 1,341 | 43% | 44% [39, 50] |
| 50 to 65% | 2,513 | 58% | 57% [53, 61] |
| 80% or more | 8,271 | 93% | 95% [94, 96] |

Under 35% the card prints "Likely out of the NHL" and the chance in place of a price. From 35% to 65% it prints the price with the chance beside it. Above that, the price alone.

Limits: the chance does not count his contract, and a player signed that long is probably likelier to last. It cannot tell retirement from the AHL or Europe. The later replay seasons hold few cases (155 under 50%; said 36%, happened 58% [44, 71]; 20 to 35%: said 29%, happened 49% [27, 71], 21 players), so the printed chance may run low. The two-number correction did not lower the Brier score on three of four unseen checks; ranking players among those who have played this season did most of the work. A player near 35% can change zones from one day to the next (J.J. Moser: 37% with the correction, 35% without). Goalie odds rest on far fewer players. The price assumes he signs the day the deal starts, as 83% of deals on file did; 54% of deals at $8M or more were signed 60 or more days earlier, which would age a star less (Vasilevskiy: $7.25M aged to the start, $8.81M if he signs a year before).

## When the card prints a price (Dec 26, 2026)

Only when his contract ends next summer and nothing is signed. Eric rejected 2 x $6.86M for Jake Guentzel, who is paid $9.0M through 2031 and would be 36: "There's no way he gets a 3m decline in salary." The model had moved him from 9th among forwards to 93rd over four and a half years, further out than any price was tested. The four players on file who still ranked in the top 20 at their position when they signed at 34 or older got $8.0M to $11.0M a year (Hedman, Carlson, Panarin, Stamkos).

Everyone else gets his worth and his pay as shares of the cap for each year left on his deal, from the worth model (`nhl-player-worth.md`, "A later season"). Checked on past players one, two and three years ahead, each outcome season left out:

| Years ahead | All: projected / happened (wins) | Players worth 2.5+ wins | 31 and older |
|---|---|---|---|
| 1 | 1.29 / 1.29 | 3.23 / 3.19 | 1.05 / 1.05 |
| 2 | 1.23 / 1.22 | 3.11 / 3.02 | 0.91 / 0.89 |
| 3 | 1.16 / 1.14 | 2.99 / 2.85 | 0.76 / 0.72 |

At three years aging beats holding play flat for everyone (squared miss, [0.07, 0.18]) and at 31 and older ([0.16, 0.43]); for the top group it leans the right way and is not proven. "Happened" is the model's own later rating, so the misses are understated. Under 25 runs low. A longer check on points since 2007 has the curve about right for top players through five years and too high after that (31 to 34, eight years on: 10% kept, 24% projected). So the average covers this season and the next three, the card says worth is roughest after those four seasons, and nothing is colored as a good or bad deal: on 85% of 222 current deals pay sits inside worth's own 80% range. Goalies show pay only.

## Worth is a separate model (Dec 26, 2026)

The card's "What he is worth" comes from [nhl-player-worth.md](nhl-player-worth.md). It replaced "Worth at 27", which was this model's price for the same play from a 27-year-old free agent and could not be tested. The card prints one number with no range, never above 20% of the cap (Eric, Dec 26). Goalies have no worth figure yet.

## Age and the top of the curve (tested Dec 25, 2026, no change)

Age for elite players: 5 of the 443 skater deals were signed by top-40-equivalent players aged 31 or older (Stamkos, Hedman, Tavares, Panarin, Carlson). They were paid $0.1M below the fit on average, with an interval of about 32% below to 33% above. Letting the age discount vary by rank changed the forward test by -0.001 [-0.005, +0.003] over 287 deals. The data cannot say whether elite players age differently, so the pay model is unchanged.

Top of the curve (tested Dec 25, 2026, no change): steeper curves (FLAT of 25, 50, 100, 150, 400, and added terms for the top 20 and top 40) were scored on deals the model had not seen. None lowered the miss on top-20 deals (flat 100: +0.02 [-0.63, +0.62] on 8 forward deals) and all made the full set slightly worse on dollar miss (flat 100: -0.025 [-0.048, -0.002] forward, -0.034 [-0.053, -0.016] in 10-fold CV on all 443); on squared error it is a tie. The top-20 underpricing is +1.52 [+0.13, +3.08] on the two forward summers and +0.28 to +0.77 (not significant) once 2024 is pooled in. Three deals carry it (Kaprizov +4.8, Makar +3.2, Draisaitl +3.1) while McDavid, Rantanen and Hedman were priced slightly high. There are too few star deals to tell, and the test has low power; this is a disclosed caveat, to be retested after the next summer's star deals and not by trying more curves on the same 8 to 14 deals. Changing the curve shape moves Kucherov's pre-offer price between $13.2M and $14.2M. Reviewed by the Model Reviewer (pass with conditions, applied). Also open: Celebrini is priced at the 20% limit ($22.7M against $18.8M signed) under every variant.
