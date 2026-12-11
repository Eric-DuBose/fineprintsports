# NHL single-game preview: story brief (voice guide pending)

Six images from facts.json: one full image, five cards. Each image tells one story a casual fan gets in one read. The five card headlines, read in order, tell the game like a front page; the full headline and Fine Print line summarize it.

## The lead (card 1, full headline)
Look for the biggest last-10 vs season gap, a top-5 or bottom-5 rank, or one team's strength meeting the other's weakness. The lead is the collision a fan would mention first. Raw counts beat rates ("19 goals in 10 games"). Card 1's line adds the standings gap, computed only from points in facts.

## Card stories
- Play driving: does a team's share of 5-on-5 chances match its goals? Use `finishing` and the xg5 vs gf5 gap. Say "chances".
- Special teams: one power play against the other kill, whichever has the most extreme last-10 number.
- Goalies: who is hotter over the last 10 starts. Explain once: "saved X more goals than an average goalie would on the same shots."
- Head to head: the streak, then last season (one-goal games, sweeps), and whether this is the first meeting.
Order: hook, the card that explains the model's pick, the underdog's best path, goalies, head to head.

## Dull numbers
If both teams rank 10th to 22nd with flat trends, name who has the small edge and give the plain number. Never inflate it.

## Format
Headline: at most 45 characters, a sentence-case sentence that states the story, never a label ("Special teams"). Line: 1 or 2 sentences, at most 170 characters, using numbers on that card. Caption: at most 400 characters, whole-number win percent, ends with a reason to swipe, no hashtags.

## Banned
"Not X but Y" in any form, staged openers or closers, em or en dashes, forced threes, stock words, puns, Title Case, bold labels, "deserves", rooting, jargon (xG, GSAx, expected goals, sims, luck, regression), "clinch" or "locks up" before spring, and any stake, weekday, time or opponent not in facts.json.
