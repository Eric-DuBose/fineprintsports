# NHL re-sign cost (v2.1)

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
4. **Length** is a ridge regression on the same inputs.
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
| Top skaters (top rank, or priced at $8M+) | 17 | $2.04M | +$0.23M | 1.8 years |
| Other skaters | 119 | $1.08M | -$0.09M | 1.4 years |
| Goalies at $5M+ (forward test, both summers) | 7 | $1.48M | +$0.47M | 1.3 years |
| Goalies under $5M (forward test, both summers) | 32 | $1.04M | -$0.49M | 0.6 years |

Refused offers, checked on two known cases with only earlier deals. Kirill Kaprizov refused $16M: $17.2M with the rule,
paid $17.0M. Mikko Rantanen was reportedly offered $12.5M: $14.1M with the rule, $11.6M without it, paid $12.0M. One better, one worse.

## Known limits

- **Nikita Kucherov** is $13.2M before his refused $15M and $16.7M after it. The spread moves that between $16.0M and $17.6M.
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

## Worth at 27 (added Dec 25, 2026, v2.2)

Eric asked for two numbers: what a player is worth and what he is likely to be paid. Likely pay is the model above. Worth at 27 is the same market model's price for the same play from a 27-year-old unrestricted free agent. Age 27 is the CBA's free-agency age, and among free-agent ages the fitted curve is highest there. It adds no fitted parameters.

Limits, from the Model Reviewer (pass with conditions, Dec 25):

- It is a market price with age removed. Nothing here measures wins or goals, and no deal can test it, because nobody signs at a hypothetical age. The typical miss printed on the card covers likely pay only.
- It is printed to the nearest $1M. The age bends (25, 27, 32) are a choice that other bends do not beat or lose to; bends of 25/30/33 or 24/30/33 put Kucherov's figure at $16.4M to $17.5M, and resampling the deals gives roughly $16M to $19M.
- It is left off for goalies (58 deals show no age effect we can measure) and for skaters under 27 at the start of the deal (teams already pay extra for youth, so the figure would equal or trail likely pay).
- A refused offer raises likely pay and never worth, so likely pay can pass worth.
- The "Now" column prices the same play for a deal starting this season. For a deal that starts after the last known cap, the card says the cap is projected and that it assumes he still plays like this.

Age for elite players: 5 of the 443 skater deals were signed by top-40-equivalent players aged 31 or older (Stamkos, Hedman, Tavares, Panarin, Carlson). They were paid $0.1M below the fit on average, with an interval of about 32% below to 33% above. Letting the age discount vary by rank changed the forward test by -0.001 [-0.005, +0.003] over 287 deals. The data cannot say whether elite players age differently, so the pay model is unchanged.

Top of the curve (tested Dec 25, 2026, no change): steeper curves (FLAT of 25, 50, 100, 150, 400, and added terms for the top 20 and top 40) were scored on deals the model had not seen. None lowered the miss on top-20 deals (flat 100: +0.02 [-0.63, +0.62] on 8 forward deals) and all made the full set slightly worse on dollar miss (flat 100: -0.025 [-0.048, -0.002] forward, -0.034 [-0.053, -0.016] in 10-fold CV on all 443); on squared error it is a tie. The top-20 underpricing is +1.52 [+0.13, +3.08] on the two forward summers and +0.28 to +0.77 (not significant) once 2024 is pooled in. Three deals carry it (Kaprizov +4.8, Makar +3.2, Draisaitl +3.1) while McDavid, Rantanen and Hedman were priced slightly high. There are too few star deals to tell, and the test has low power; this is a disclosed caveat, to be retested after the next summer's star deals and not by trying more curves on the same 8 to 14 deals. Changing the curve shape moves Kucherov's pre-offer price between $13.2M and $14.2M. Reviewed by the Model Reviewer (pass with conditions, applied). Also open: Celebrini is priced at the 20% limit ($22.7M against $18.8M signed) under every variant.
