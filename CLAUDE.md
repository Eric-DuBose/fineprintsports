# The Fine Print: notes for any Claude working in this repo

## Writing copy (captions, hooks, headlines, alt text, Substack, website, graphic text)
Follow docs/voice/HOUSE-STYLE.md (humanizer rules): no "not X but Y", no one-line closers or staged openers, no em or en
dashes in prose, no forced triples, no stock words (pivotal, showcase, testament...), no made-up significance. If the
humanizer skill is available, run it on any longer copy before showing it to Eric.

Standing house rules: never @-tag anyone; use each team's official slogan hashtag; one simple story per post a casual fan
gets in one read; no jargon or model terms in captions; every number comes from the facts; Eric's voice guide
(docs/voice/ERIC-VOICE.md) wins, and text Eric wrote or edited is not rewritten.

Every post passes the Copy Editor gate (social/copyedit.py) and the mechanical checks (social/copycheck.py) before it goes out.
Caption rules live in one place: social/story_rules.py. Change them there, not in each writer.

Leaguewide posts (standings, playoff picture, odds, schedules, clinching): the league tag (#NFL, #NHL, #NBA) plus the slogan tag of
every team that matters to the story, as many as fit in 280 (Eric, Dec 27 2026). List them in the caption file's "league_tags",
league first, then teams most important first, no #; social/post.py adds what fits after the Copy Editor.

## Changing code
Every pull request runs every test; merge only on green. On a day with games, nothing that affects posting merges after 3 PM ET
unless something live is broken: docs/process/GAME-DAY-CHANGES.md. Nothing new or changed in a layout, model or caption writer
goes live before it has run on this season's past games (Eric, Dec 29 2026): `python scripts/recap_past_games.py nba|nhl|nfl` for recap layouts and
models (the "Recap past games" workflow runs it on the pull request), `python scripts/claim_past_games.py --show` for captions. Anything public also follows docs/process/REVIEW-PATH.md.

## Assets
Something new (graphic, video, article, model, page, plan) gets a number and an owner in the same pull request:
`python scripts/assets.py add`, then `python scripts/assets.py readme`. See docs/asset-library/README.md.

## Design
No bar, pie, ring or donut charts, no busy dot plots. One font per image. Stats show the number, league rank and last-10 trend.
Team logos beside team names are fine on NFL, NHL and NBA graphics (Eric, Dec 12 2026); no league logos.
