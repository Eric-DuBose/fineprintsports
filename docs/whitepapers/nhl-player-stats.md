# Player pages: what each number is

Code: `nhl/players/card_facts.py` works out every number on the player card. `site/scripts/export/nhl_players.py`
copies those numbers for the website, for everyone who has played this season, and adds the layers under them. The pages
are `site/public/app/nhl-player.js` (a player's page) and `site/public/app/nhl-deep.js` (the list of players, team
leaders and rosters). The card image and the website read the same facts, so a number that appears in both is the same
number. Written December 23, 2026, and rewritten December 27, 2026, when the pages moved to the card's numbers.

## Data
Everything comes from the NHL.

- **Box scores** give ice time, goals, assists, shots on goal, hits, blocks, penalty minutes and plus-minus. For goalies
  they give shots against, saves, goals against and the decision.
- **Play-by-play** gives every shot with its spot on the ice, who made the last pass on each goal, faceoffs and penalties.
- **Shift reports** give who was on the ice each second. They are pulled by hand, so the numbers built on them can run a
  few days behind the rest. The page prints the date they run through when they do.
- **Player bios and career totals** are pulled once a week. The page prints that date too when it is behind.

A player traded during the season keeps every game on his page and is listed with his latest team.

## Expected goals
Each unblocked shot has a chance of going in, from our [expected goals model](nhl-expected-goals.md). A shot is always
scored by a model that never saw that season. The totals are then scaled, season by season, so that the league's expected
goals equal the league's goals. After that step, zero means an average shooter or an average goalie. Shots into an empty
net and shootouts are left out, both from the expected goals and from the goals compared with them.

## Skaters
- **Expected goals**: the sum over his own unblocked shots.
- **Finishing**: his goals (empty-net goals left out) minus his expected goals.
- **Points per 60**: points for each 60 minutes on the ice.
- **Ice time**: minutes per game.
- **Expected goals against per 60**: the chances the other team gets for each 60 minutes he is on the ice at
  five-on-five, with both goalies in. Fewer is better. His teammates and opponents are in this number as well as him.
- **Share of expected goals**: of all the expected goals at five-on-five with him on the ice, the part his team had.
- **Game Score**: the house [Game Score](nhl-game-score.md) for each game, averaged:
  $0.75G + 0.70A_1 + 0.55A_2 + 0.075\,\mathrm{SOG} + 0.05\,\mathrm{BLK} + 0.15\,\mathrm{PD} - 0.15\,\mathrm{PT} +
  0.01\,\mathrm{FOW} - 0.01\,\mathrm{FOL} + 0.15\,(\pm)$. First assists come from the goal events, and second assists are
  the box-score assists minus those.
- **Faceoffs**: draws won over draws taken, shown from 50 draws.
- **Line or pair**: where his ice time ranks among his team's forwards or defensemen each game, averaged over his last 20
  games with shift reports. The label also says whether he is a regular on the power play or the penalty kill.

## Goalies
- **Goals saved above expected**: the expected goals of the shots he faced minus the goals he allowed on them
  ([goals saved above expected](nhl-goalie-gsax.md)).
- **Save percentage**: saves over shots against, from the box score.
- **Best chances**: save percentage on the shots on goal that had a 15% chance or better of going in.
- **Starts better than expected**: the share of his starts in which he allowed fewer goals than expected.
- **Goals-against average**: goals against per 60 minutes in net.
- **Game Score**: $-0.75\,\mathrm{GA} + 0.1\,\mathrm{saves}$.

## Rank, last 10 and trend
Forwards are ranked with forwards, defensemen with defensemen and goalies with goalies. This season a player needs 10
games to be ranked. In earlier seasons a skater needs 40 and a goalie 25. Ties share a rank.

"Last 10" is the same number over his last 10 games. The arrow compares it with his whole season, per game for totals and
rate against rate for the others. Within 10% (or half a point of save percentage) reads as flat. There is no arrow before
12 games.

"Rank of the last 10" lines up his last 10 games against the last 10 of everyone in his position group who is ranked.

## The yardsticks beside each number
- **His own average**: the same number of games into each of his earlier seasons, averaged. It needs two earlier seasons
  at least that long.
- **The average regular in his role**: first-line forwards for a first-line forward, second-pair defensemen for a
  second-pair defenseman, and each team's goalie with the most starts for a goalie. Totals are set to his number of games.
- **The league leader** in his position group.

## The rinks
Shots cover the last three seasons, or fewer for a newer player. Each spot on the ice is a six-sided cell 4.6 feet across,
and the color says how many goals came from it. The five areas (inner slot, high slot, left side, right side, point) add up
the same shots, and "average" is what an average shooter or goalie would have on them. Wrist and snap shots count as one
type, because the label depends on who is keeping score in the building.

"Where he sets up goals" shows the goals on which he made the last pass, at the spot the shot came from. The league does
not record where the pass started. This count can run behind the rest of the page, and the page prints its date when it does.

## Tests
On December 27, 2026, we compared what the pages print with what the card prints for 65 players (24 forwards, 21
defensemen and 20 goalies): 7,327 values and no differences. When the site is built, a player's page is held back to a
simple version if his running totals, shots by cell or set-ups do not add up to the card's.

## Limits
- The five-on-five numbers describe the ten skaters on the ice together. They do not separate a player from his linemates.
- Expected goals do not know about screens or passes before the shot.
- Ten games is a small sample. The arrows and the rank of the last 10 describe what happened and do not forecast.
