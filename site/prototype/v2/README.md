# 14-day prototype (Dec 1 to 14, 2026)

Private prototype, not public. Day view, NHL and NFL game pages (recap with every graphic element as its own section, plus the as-of-that-morning preview), team pages and league pages.

Build (data is not committed; it lands in OUT_DIR/data):

    python3 site/prototype/export_nhl_games.py 2026-12-01 2026-12-14 OUT/data/nhl
    OMP_NUM_THREADS=2 python3 site/prototype/export_nhl_previews.py 2026-12-01 2026-12-14 OUT/data/nhl
    python3 nfl/refresh.py   # then rebuild this season's game table if new weeks are missing
    python3 site/prototype/export_nfl_games.py 13 14 OUT/data/nfl
    python3 site/prototype/assemble_site.py OUT
    cp site/prototype/v2/index.html OUT/; copy logos/ from the first slice

Check: `node site/prototype/v2/shot2.js "day,nhl/league,nfl/league" d,m` (set ROOT inside to OUT).
