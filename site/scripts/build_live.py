"""Build the data behind the website's sport sections (/nhl/, /nfl/, /nba/): season to date plus full game pages.

    python3 site/scripts/build_live.py                      # through yesterday (ET), plus today's previews
    python3 site/scripts/build_live.py --end 2026-12-18 --days 14 --preview-days 7 --nfl-weeks 0 --nba-days 0

Writes site/public/data/<sport>/ and site/public/logos/<sport>/ (both git-ignored; the site build picks them up).
Windows (defaults keep the daily workflow well under its time limit):
  NHL  season to date for teams, standings and the day pages (one cheap pass over the event table); full game pages for
       the last --days days; previews as of each morning for the last --preview-days days plus today.
       Players (site/scripts/export/nhl_players.py, about 5 minutes): the player card's facts for everyone this season.
       Deep pages (site/scripts/export/nhl_deep.py, about 6 minutes): Fine Print metrics, the season simulation with 30
       mornings of history, the rooting guide and the what-if inputs.
       Live pages (site/scripts/export/nhl_live.py, under a minute): the shot model and each team's last five games, which the
       browser uses while a game is on.
  NFL  season to date for teams, ranks and standings; full game pages for every week with results (--nfl-weeks N keeps
       only the last N, about 4 s a game); standings, odds and model lines entering each of those weeks and the next; a full-depth
       preview for every game of the next week.
  NBA  every final this season gets a full game page (--nba-days N keeps only the last N days), team seasons,
       standings with the season simulation, tonight's previews.
Every step is house code (site/prototype/ exporters and site/scripts/export/). Outside data such as MoneyPuck or the
Odds API is never read here, and nothing generated is committed.
"""
import argparse, csv, os, pathlib, shutil, subprocess, sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[2]
PUB = ROOT / "site/public"
OUT = PUB / "data"
PROTO = ROOT / "site/prototype"
EXP = ROOT / "site/scripts/export"
ap = argparse.ArgumentParser()
ap.add_argument("--end"); ap.add_argument("--days", type=int, default=14); ap.add_argument("--preview-days", type=int, default=7)
ap.add_argument("--nfl-weeks", type=int, default=0); ap.add_argument("--nba-days", type=int, default=0)
ap.add_argument("--no-today", action="store_true")
ap.add_argument("--nhl-history", type=int, default=30)   # mornings of playoff odds rerun for the 30-day trend lines
ap.add_argument("--skip-nfl", action="store_true"); ap.add_argument("--skip-nhl", action="store_true"); ap.add_argument("--skip-nba", action="store_true")
A = ap.parse_args()
today = datetime.now(ZoneInfo("America/New_York")).date()
end = date.fromisoformat(A.end) if A.end else today - timedelta(1)
start = end - timedelta(A.days - 1)
pstart = end - timedelta(max(A.preview_days, 1) - 1)
tonight = (end + timedelta(1)).isoformat()
env = dict(os.environ, OMP_NUM_THREADS=os.environ.get("OMP_NUM_THREADS", "2"), PYTHONUNBUFFERED="1")


def run(*args, **kw):
    print("+", " ".join(map(str, args)), flush=True)
    subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, env={**env, **kw}, check=True)


def step(name, fn):
    """A failed sport keeps the others (and yesterday's site) going; the log says what broke."""
    t0 = datetime.now()
    try:
        fn()
        print(f"== {name} done in {(datetime.now() - t0).seconds // 60} min", flush=True)
    except subprocess.CalledProcessError as e:
        print(f"::error::{name} failed: {e}", flush=True)
        FAILED.append(name)


FAILED = []


def nhl():
    G = list(csv.DictReader(open(ROOT / "nhl/game/data/games_20262027.csv")))
    done = [g["game_id"] for g in G if start.isoformat() <= g["date"] <= end.isoformat() and g["state"] in ("OFF", "FINAL")]
    missing = [i for i in done if not (ROOT / f"nhl/game/data/target/{i}_pbp.json").exists()]
    if missing:  # the live recap job normally saved these; fetch the rest from the NHL feed
        run("-c", f"import sys; sys.path.insert(0, 'nhl/game'); import live; live.fetch({[int(i) for i in missing]})")
    shutil.rmtree(OUT / "nhl", ignore_errors=True)
    try:
        run(PROTO / "export_nhl_games.py", start, end, OUT / "nhl")      # also leaves the pre-window FP-xG fit
    except subprocess.CalledProcessError:                                # stop here: yesterday's site stays up, recaps included (Dec 30 2026)
        sys.exit("::error::NHL recap pages did not build, so nothing was published")
    run(EXP / "nhl_season.py", OUT / "nhl", end)
    run(PROTO / "export_nhl_previews.py", pstart, tonight if not A.no_today else end, OUT / "nhl")
    paint_nhl_inks()
    step("NHL players", lambda: run(EXP / "nhl_players.py", OUT / "nhl"))   # its own step: a failure leaves the rest of the NHL pages standing
    step("NHL deep pages", lambda: run(EXP / "nhl_deep.py", OUT / "nhl", tonight, "--history", A.nhl_history))
    step("NHL live pages", lambda: run(EXP / "nhl_live.py", OUT / "nhl", tonight))   # the xG model and last five games, for games in progress


def paint_nhl_inks():
    """Previews carry the pair's inks (alternate colors when two teams clash), as the recaps do."""
    import json
    sys.path.insert(0, str(ROOT))
    import build
    build.PANEL_BG = build.THEMES["pressbox"]["bg"]
    for p in (OUT / "nhl/previews").glob("*.json"):
        P = json.loads(p.read_text())
        if "ink" not in P:
            ca, ch = build.team_inks(P["away"], P["home"])
            P["ink"] = {P["away"]: ca, P["home"]: ch}
            p.write_text(json.dumps(P, separators=(",", ":"), default=str))


def nfl():
    run(ROOT / "nfl/refresh.py")
    run("-c", "import sys; sys.path.insert(0, 'nfl'); import refresh; refresh.game_table()")
    import pandas as pd
    g = pd.read_csv(ROOT / "nfl/raw/games.csv", low_memory=False)
    g = g[g.season == g.season.max()]
    played = g[g.home_score.notna() & (pd.to_datetime(g.gameday).dt.date <= end)]
    w1 = int(played.week.max())
    w0 = 1 if A.nfl_weeks <= 0 else max(1, w1 - A.nfl_weeks + 1)
    shutil.rmtree(OUT / "nfl", ignore_errors=True)
    run(PROTO / "export_nfl_games.py", w0, w1, OUT / "nfl")
    run(EXP / "nfl_season.py", OUT / "nfl")
    subprocess.run(["git", "checkout", "--", "nfl/data/game_table.pkl"], cwd=ROOT)   # keep the repo copy as committed


def nba():
    shutil.rmtree(OUT / "nba", ignore_errors=True)
    run(EXP / "nba_season.py", OUT / "nba", "--days", A.nba_days, "--today", tonight)


if not A.skip_nhl: step("NHL", nhl)
if not A.skip_nfl: step("NFL", nfl)
if not A.skip_nba: step("NBA", nba)
step("indexes", lambda: run(EXP / "assemble.py", OUT, tonight))
for lg, ext in (("nhl", "svg"), ("nfl", "png"), ("nba", "svg")):
    d = PUB / "logos" / lg; d.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "assets/logos" / lg).glob(f"*.{ext}"):
        shutil.copy(f, d / f.name)
sys.path.insert(0, str(ROOT / "nba"))
from teams import ESPN_ABBR   # noqa: E402  (NBA pages use ESPN codes: GS, NY, SA, UTAH, WSH...)
for espn, std in ESPN_ABBR.items():
    if (PUB / "logos/nba" / f"{std}.svg").exists() and not (PUB / "logos/nba" / f"{espn}.svg").exists():
        shutil.copy(PUB / "logos/nba" / f"{std}.svg", PUB / "logos/nba" / f"{espn}.svg")
print("site data ready:", start, "to", end, "previews from", pstart, "today:", tonight, "failed:", FAILED or "none")
if FAILED and len(FAILED) >= 3:
    sys.exit(1)
