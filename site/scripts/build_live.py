"""Build the data behind /live/ (the interactive scores-and-stats pages) for a rolling two-week window.

    python3 site/scripts/build_live.py                 # window ends yesterday (ET), plus tonight's NHL previews
    python3 site/scripts/build_live.py --end 2026-12-14 --days 14 --no-today

Writes site/public/live/data/ and site/public/live/logos/ (both git-ignored; the site build picks them up).
Steps: fetch any missing NHL game files, NHL recaps (FP-xG fit only on games before the window), NHL previews as of
each morning (tonight included), nflverse refresh, NFL recaps for the last two finished weeks plus standings, odds
and previews entering each week, then the indexes. Every step is the house code in site/prototype/.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIVE = ROOT / "site/public/live"
PROTO = ROOT / "site/prototype"
ap = argparse.ArgumentParser()
ap.add_argument("--end"); ap.add_argument("--days", type=int, default=14); ap.add_argument("--no-today", action="store_true")
ap.add_argument("--skip-nfl", action="store_true"); ap.add_argument("--skip-nhl", action="store_true")
A = ap.parse_args()
today = datetime.now(ZoneInfo("America/New_York")).date()
end = date.fromisoformat(A.end) if A.end else today - timedelta(1)
start = end - timedelta(A.days - 1)
tonight = None if A.no_today else (end + timedelta(1)).isoformat()
OUT = LIVE / "data"
env = dict(os.environ, OMP_NUM_THREADS=os.environ.get("OMP_NUM_THREADS", "2"), PYTHONUNBUFFERED="1")


def run(*args, **kw):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, env={**env, **kw}, check=True)


if not A.skip_nhl:
    import csv
    G = list(csv.DictReader(open(ROOT / "nhl/game/data/games_20262027.csv")))
    done = [g["game_id"] for g in G if start.isoformat() <= g["date"] <= end.isoformat() and g["state"] in ("OFF", "FINAL")]
    missing = [i for i in done if not (ROOT / f"nhl/game/data/target/{i}_pbp.json").exists()]
    if missing:  # the live recap job normally saved these; fetch the rest from the NHL feed
        run("-c", f"import sys; sys.path.insert(0, 'nhl/game'); import live; live.fetch({[int(i) for i in missing]})")
    shutil.rmtree(OUT / "nhl", ignore_errors=True)
    run(PROTO / "export_nhl_games.py", start, end, OUT / "nhl")
    run(PROTO / "export_nhl_previews.py", start, tonight or end, OUT / "nhl")

if not A.skip_nfl:
    run(ROOT / "nfl/refresh.py")
    run("-c", "import sys; sys.path.insert(0, 'nfl'); import refresh; refresh.game_table()")
    import pandas as pd
    g = pd.read_csv(ROOT / "nfl/raw/games.csv", low_memory=False)
    g = g[g.season == g.season.max()]
    played = g[g.home_score.notna() & (pd.to_datetime(g.gameday).dt.date <= end)]
    w1 = int(played.week.max())
    w0 = max(1, w1 - 1)   # the last two weeks with results (a week in progress shows its finished games)
    shutil.rmtree(OUT / "nfl", ignore_errors=True)
    run(PROTO / "export_nfl_games.py", w0, w1, OUT / "nfl")
    run(PROTO / "export_nfl.py", "-", 0, OUT / "nfl")
    subprocess.run(["git", "checkout", "--", "nfl/data/game_table.pkl"], cwd=ROOT)   # keep the repo copy as committed

run(PROTO / "assemble_site.py", LIVE, start, end, *([tonight] if tonight else []))
for lg, ext in (("nhl", "svg"), ("nfl", "png")):
    d = LIVE / "logos" / lg; d.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "assets/logos" / lg).glob(f"*.{ext}"):
        shutil.copy(f, d / f.name)
print("live data ready:", start, "to", end, "tonight:", tonight)
