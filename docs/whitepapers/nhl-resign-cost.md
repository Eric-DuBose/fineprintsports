# NHL re-sign cost (v1)

Code: `nhl/contracts/resign.py`. Feeds: the contract table on the on-demand player card (`nhl/players/card.py`). Not posted.

## What it answers

If a player signed a new deal starting July 1 of a given year, what would it pay per year and how long would it run? It
prices what teams have paid for similar play. It does not say what he is worth on the ice, and it knows nothing about
his agent, his team's cap room, a trade request or a reported offer.

## Data

- `nhl/contracts/signings.csv`: 467 deals from the 2024, 2025 and 2026 summers (extensions signed during a season sit
  with the summer before them), typed in from news trackers and stories. Mostly deals of $1M a year or more, so it leans
  toward players teams wanted to keep. Sources in docs/data/SOURCES.md.
- `nhl/contracts/contracts.csv`: current deals for players who signed before 2024, added by hand with a link when a card
  is asked for.
- Play: our game files since 2021-22. Ages and NHL service: `nhl/players/data/`.

## Method

1. Each game counts less the older it is (half as much every 180 days for skaters, 365 for goalies), and 40 games of
   average play are mixed in so a short run doesn't decide the price.
2. Skaters: goals, assists, expected goals and ice time per game, separately for defensemen, plus share of games played, age
   when the deal starts (with extra slope after 27, 32 and 36), NHL games played, and whether he could be a UFA (27 or
   seven seasons). Goalies: goals saved above expected per game, save percentage, share of starts, and the same age terms.
3. The price is a share of the average cap over the deal's first three seasons, using the cap path known when each deal was
   signed. That is how future cap growth gets in. Today's path: $104.0M (2026-27), $113.5M (2027-28, league projection),
   $127.5M (2028-29, first league estimate, reported September 2026), then 5% a year, which is our assumption. The league and
   players have talked about smoothing the next two increases; nothing is decided.
4. The average of ridge regression and boosted trees (goalies: ridge only, 52 deals). Length is estimated first and used in the price.
5. If the latest summer ran above the pooled prices, the estimate moves up by a share of the gap, set by how much summers
   differ (skaters now: +9%).
6. CBA limits: 20% of the cap, seven years with his own team. The model never learns from the player's own deals.

## Evidence

Forward test, `python3 nhl/contracts/resign.py --backtest`: learn from earlier summers, price the next one.

| | Deals | Typical miss | Average miss | Everyone at the median price |
|---|---|---|---|---|
| Skaters 2025 | 143 | $0.68M | $1.04M | $2.22M |
| Skaters 2026 | 131 | $0.86M | $1.28M | $2.71M |
| Goalies 2025 | 18 | $0.78M | $1.17M | $2.06M |
| Goalies 2026 | 16 | $0.74M | $1.07M | $1.54M |

It explains about 70% of the spread in skater prices (log scale) and about half for goalies. Length is off by 1.4 years
for skaters. The range on the card is the 10% to 90% spread of real price over estimate in these tests, measured separately for
skaters under $5M, skaters at $5M or more, and goalies.

Using the future cap path in place of the starting cap gains $0.004M per deal [-0.010, +0.018] for skaters and $0.019M
[-0.008, +0.046] for goalies. That is not evidence it helps. It is in because Eric asked for it and because it makes sense; three summers
can't settle it.

## Known limits

- Stars come in high. Skater deals we priced at $5M or more landed 16% above the estimate in the middle case. The +9% step covers about half.
- The 2026 market jumped. A range built on 2025 alone would have held 69% of 2026 deals, not 80%. Expect the real coverage
  of the next summer to be below 80% if the market jumps again.
- Three settings (half-life, games mixed in, penalty) were picked by cross-validation on all three summers, so the
  forward test is slightly flattering.
- Goalies past 37 are priced too high (Cam Talbot, 40, came out near $9M). Too few such deals to learn from.
- One-year estimates years ahead assume he keeps playing as he does now.
- A stretch that spreads star prices back out was tested and did not beat the plain model (-$0.006M [-0.044, +0.033]), so it was left out.
