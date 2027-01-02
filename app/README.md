# The Fine Print app

One Expo project that builds the iPhone and the Android app. The Webmaster owns it; the iPhone programmer, the Android
programmer and the app designer work in it (`.claude/agents/`). Private until Eric says go: no store account, build
service, tester list or submission without his OK, because each one costs money or accepts terms.

## Run it
```
npm ci
npm run logos        # team logos, drawn from assets/logos (logos:none builds without them)
npm run pack         # numbers, packed from site/public/data (build those first: site/scripts/build_live.py)
python3 scripts/pack.py --cards DIR   # also puts the player rating cards inside (DIR from nhl/players/cards.py)
npm run play         # Fine Print Fantasy and Build Your Own Model, from the NHL model's own inputs (about a minute)
npm start            # then open it in Expo Go, a simulator, or press w for the web
npm run typecheck && npm test
npm run export:web && node scripts/preview.cjs   # dist-preview/: the private preview page
```
`src/data/` is git-ignored on purpose. This repository is public and the data is not ours to publish in bulk.

## How it is put together
- `App.tsx`: fonts, tabs, stack. `src/nav.ts`: every screen and what it takes.
- `src/lib/data.ts`: the only place that reads numbers. They ship inside the app today; a refresh from the web goes here.
- `src/screens/Cards.tsx`, `src/lib/cards.ts`: the player rating cards. The copy hosted at `/beta/app/` on the private site
  is rebuilt nightly by `nhl-cards.yml` and reads the site's card files. Set in Inter like the card; everything else is Lora.
- `src/lib/replay.ts`: Deserve to win on the phone. `tests/` holds it to the published numbers.
- The season machine runs `site/public/app/nhl-sim.js`, the website's own file. Fix it there once.
- `src/ui/dock.tsx`: the clock at the bottom of a game page. Every panel above it reads the same moment.
- `src/lib/play.ts`: scoring for Fine Print Fantasy and the math behind Build Your Own Model. Paper: `docs/whitepapers/app-play-games.md`.
- `src/lib/terms.ts`: the plain-words notes. Each restates a model paper; change both together.
- `src/theme.ts`: colors and Lora, matching the website's `global.css`.

## House rules that bind this code
No bar, pie, ring or donut charts and no busy dot plots. One font. Every team stat shows its number, league rank and last
10 (last 4 in football). Team names print in team colors, with the alternate when two clash. Text is 13 points or larger.
A Cup chance over 25% carries its caveat. Anything showing a betting line carries "Gamble responsibly. 21+."

## Not done yet
Live scores, a data refresh, notifications, NBA preview pages, and a run on a real phone or simulator.
Team logos need permission or removal before a store submission (App Store guideline 5.2.1): `npm run logos:none`.
