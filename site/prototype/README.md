# Interactive site prototype (Dec 15, 2026)

A private prototype for Eric to react to: NHL and NFL standings, a game preview and a game recap for each, built
from the posted data and house models. Not wired to the site, posting or any schedule.

- `export_nhl.py` and `export_nfl.py` write the JSON in `data/` (run commands are in each file's docstring).
- `colors.json` holds team inks from `build.team_ink` (paper theme) and `nfl/weekly.py`.
- `index.html` is one page with hash routes (#nhl-standings, #nhl-preview, #nhl-recap, #nfl-...). It loads
  `data/*.json` and `logos/nhl/*.png`, `logos/nfl/*.png` (copy or rasterize from assets/logos/).
- `shot.js` screenshots every route at desktop and phone width with Playwright (edit ROOT first).

The NHL numbers come from a fresh fit of FP-xG v1 in the sandbox, so a few differ by a hundredth or two from the
posted graphics.
