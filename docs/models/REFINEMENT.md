# Monthly deep model refinement

Runs on the 2nd of each month at 1:35 PM ET (scheduled task "Monthly model refinement", Opus; first run Jan 2, 2027). Eric's brief (Dec 12):
nothing is off the table, including new datasets and ideas copied from others or invented here, every revision gets
patch notes, and every run ends with decisions for Eric.

## Steps

1. **Scorecard.** Re-score every model in the registry (docs/whitepapers/README.md) on the games since the last run
   and season to date: log loss, Brier, calibration by decile, and the best free benchmark (closing line where we have
   it, MoneyPuck for NHL). Flag any model that got worse or drifted out of calibration.
2. **Sources.** Re-check the terms and free tiers in docs/data/SOURCES.md. Look for new free sources (public repos,
   league endpoints, papers with data). Add one to the pull only after its terms check.
3. **Ideas.** At least three candidates a run, mixing:
   - borrowed: published methods from MoneyPuck, Evolving-Hockey, nflfastR, Basketball-Reference, FiveThirtyEight's
     archived methods, academic papers (cite the source in the whitepaper);
   - original: features or structures nobody we know of uses;
   - the standing backlog below.
4. **Test.** Walk-forward only, inputs from earlier dates only. A candidate ships only if it beats the current model
   on unseen games with a 95% paired interval excluding a loss (Eric, Dec 9). Report the losers too.
5. **Ship.** One pull request per revision, with the model code, its whitepaper, the registry and a CHANGELOG entry
   (docs/models/CHANGELOG.md). Merge on its own only if nothing posted changes; otherwise hold for Eric.
6. **Decisions.** End with a short list for Eric: each one a question, the options, a recommendation and the numbers
   behind it. Always at least one, even if it is "keep everything as is".

## Cost

Modeling, design of experiments and the write-up run on Opus (Eric's rule: top model for modeling). Data pulls and the
scorecard's number crunching are plain scripts with no model calls.

## Standing backlog (add to it every run)

- NHL: MoneyPuck xG as a pregame input or benchmark (first test Dec 12, PR 108); longer xG history (pre-2021-22 seasons
  from the NHL API); MoneyPuck shot-level xG as a paired benchmark for house xG on the same shots.
- NHL/NBA/NFL: closing lines from the odds pull as the accuracy benchmark in every scorecard. Eric decided Dec 12:
  benchmark only. Lines never go inside a posted win chance; big gaps between our number and the market can be story
  angles. (NHL needs about a month of history before the first comparison.)
- NFL: nflverse injuries, depth charts and snap counts for the season sim's quarterback and injury adjustments; Next
  Gen Stats for expected points.
- NBA: player on/off from ESPN play-by-play for injury adjustments.
- College basketball: only if Eric opens a desk (hoopR, SportsDataverse NCAA MBB, CollegeBasketballData).
