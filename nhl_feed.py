"""NHL results and standings from the NHL's own feed (Eric, Dec 22 2026; replaces Hockey-Reference and the scores tool).

  python3 nhl_feed.py official 2026-12-21   save the NHL's own standings for that date (needs the NHL API; runs in the
                                            "NHL daily data" workflow) -> data/official/standings_2026-12-21.csv
  python3 nhl_feed.py day 2026-12-21        write data/games_<date>.csv and data/standings_<date>.csv from every finished
                                            game in nhl/game/data/games_<season>.csv, then check all 32 teams against the
                                            official file. Any difference, unfinished game or missing file stops with an error.

The official file is the check, never the source of the table, so a feed that lags a late final can't reach a graphic.
"""
import copy, csv, json, pathlib, sys, urllib.request
import build

ROOT = pathlib.Path(__file__).resolve().parent
SEASON = "20262027"
COLS = ["team", "name", "division", "gp", "w", "l", "otl", "pts", "rw", "so_w", "so_l", "ot_w", "ot_l"]
COUNTS = COLS[3:]
DONE = {"OFF", "FINAL"}


def feed_games(through=None):
    """Finished regular-season games in date order: date, away, home, ag, hg, dec (REG, OT or SO)."""
    rows = csv.DictReader(open(ROOT / f"nhl/game/data/games_{SEASON}.csv"))
    return sorted((dict(date=r["date"], away=r["away"], home=r["home"], ag=int(r["away_score"]), hg=int(r["home_score"]), dec=r["last_period"])
                   for r in rows if r["state"] in DONE and (through is None or r["date"] <= through)), key=lambda g: g["date"])


def replay(games, teams):
    """Standings rows after `games`; teams gives each team's abbreviation, name and division."""
    import history
    rows = history.blank_rows(teams)
    by = {t["team"]: t for t in rows}
    for g in games: history.apply(by, g)
    return rows


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore"); w.writeheader(); w.writerows(rows)


def fetch_json(url, tries=3):
    """GET json with a plain browser-style header and a few retries (the NHL answered 403 to a bare urllib call, Dec 22)."""
    import time
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; FinePrintSports/1.0)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as f: return json.load(f)
        except Exception as e:
            err = e; print(f"{url}: {e} (try {i + 1} of {tries})"); time.sleep(5 * (i + 1))
    raise err


def official(date):
    try:
        rows, got = build.parse_live(fetch_json(f"https://api-web.nhle.com/v1/standings/{date}"))
    except Exception:
        # Dated table unavailable: the live table is the same thing before tonight's puck drops. day() still checks every
        # team against our own replay of the finished games, so a table that is not through `date` stops with an error.
        print("Dated standings unavailable; using standings/now")
        rows, got = build.parse_live(fetch_json("https://api-web.nhle.com/v1/standings/now"))
    if len(rows) != 32: raise SystemExit(f"NHL standings for {date} came back with {len(rows)} teams")
    known = {t["team"]: t["name"] for t in build.load_csv(sorted(ROOT.glob("data/standings_*.csv"))[-1])}
    for t in rows: t["name"] = known.get(t["team"], t["name"])      # our spelling of the place names
    write(ROOT / f"data/official/standings_{date}.csv", rows); print(f"NHL standings saved, dated {got}")


def differences(rows, off):
    o = {t["team"]: t for t in off}
    return [f'{t["team"]} {k}: ours {t[k]}, NHL {o[t["team"]][k]}' for t in rows for k in COUNTS if t[k] != o[t["team"]][k]]


def day(date):
    sched = [r for r in csv.DictReader(open(ROOT / f"nhl/game/data/games_{SEASON}.csv")) if r["date"] == date]
    late = [f'{r["away"]} at {r["home"]}' for r in sched if r["state"] not in DONE | {"PPD", "CNCL"}]
    if late: raise SystemExit(f"{date}: no final yet for {', '.join(late)}. Run the NHL daily data workflow, then try again.")
    path = ROOT / f"data/official/standings_{date}.csv"
    if not path.exists(): raise SystemExit(f"{path.name} is missing from data/official. Run the NHL daily data workflow, then try again.")
    off = build.load_csv(path); games = feed_games(date); rows = replay(games, off)
    bad = differences(rows, off)
    if bad: raise SystemExit(f"{date}: our standings do not match the NHL's. Nothing written.\n  " + "\n  ".join(bad))
    order = [t["team"] for d in build.compute(copy.deepcopy(rows)).values() for t in d]
    rows.sort(key=lambda t: order.index(t["team"]))
    write(ROOT / f"data/standings_{date}.csv", rows)
    tonight = [g for g in games if g["date"] == date]
    if tonight:
        with open(ROOT / f"data/games_{date}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "away", "away_goals", "home", "home_goals", "decision"])
            w.writerows([g["date"], g["away"], g["ag"], g["home"], g["hg"], g["dec"]] for g in tonight)
    print(f"{date}: {len(tonight)} games; all 32 teams match the NHL's standings")


if __name__ == "__main__":
    {"official": official, "day": day}[sys.argv[1]](sys.argv[2])
