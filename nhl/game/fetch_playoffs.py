"""Stanley Cup playoff series results (NHL public API), for the playoff backtest in nhl/game/season_sim.py.

    python3 nhl/game/fetch_playoffs.py            # rewrite data/playoff_series.csv from the API, 2021-22 on
    python3 nhl/game/fetch_playoffs.py --check    # compare the file with the API; exit 1 on any difference

Runs where the NHL hosts are reachable (GitHub Actions or a laptop; the cloud workspace can't reach them). Not wired to
any workflow: past playoffs do not change, so run it once after each Cup final.

data/playoff_series.csv, one row per series: season, round (1-4), winner, loser, winner_wins, loser_wins. Team codes as
in season_sim.TEAMS (ARI is written as UTA, the slot Utah took over). The 2021-22 to 2024-25 rows were entered by hand
from the NHL's official results on Dec 23, 2026, when this workspace could not reach the API; season_sim.playoff_truth()
checks every first-round pairing against the final standings built from the game files, and each later round against
the previous round's winners, before any backtest reads them. `--check` confirms the rest (winners and games) against
the API. Data: NHL.
"""
import argparse, csv, json, pathlib, sys, urllib.request

API = "https://api-web.nhle.com/v1/playoff-series/carousel/{season}/"
OUT = pathlib.Path(__file__).parent / "data/playoff_series.csv"
COLS = ["season", "round", "winner", "loser", "winner_wins", "loser_wins"]
FIRST = 20212022
CODE = {"ARI": "UTA", "PHX": "UTA"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "fineprint-data/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def season_rows(season):
    """Finished series of one playoff year, from the API's bracket carousel."""
    rows = []
    for rd in (get(API.format(season=season)) or {}).get("rounds", []):
        for s in rd.get("series", []):
            need = int(s.get("neededToWin") or 4)
            a, b = s.get("topSeed") or {}, s.get("bottomSeed") or {}
            wa, wb = int(a.get("wins") or 0), int(b.get("wins") or 0)
            if max(wa, wb) < need:
                continue          # not finished
            w, l = (a, b) if wa > wb else (b, a)
            rows.append([season, int(rd.get("roundNumber") or s.get("roundNumber")), CODE.get(w.get("abbrev"), w.get("abbrev")),
                         CODE.get(l.get("abbrev"), l.get("abbrev")), max(wa, wb), min(wa, wb)])
    return rows


def seasons_on_disk():
    data = pathlib.Path(__file__).parent / "data"
    return sorted(int(p.stem.split("_")[1]) for p in data.glob("games_*.csv") if int(p.stem.split("_")[1]) >= FIRST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    A = ap.parse_args()
    rows = []
    for season in seasons_on_disk():
        r = season_rows(season)
        if len(r) == 15:          # only complete playoff years
            rows += r
    key = lambda r: (int(r[0]), int(r[1]), str(r[2]))
    api = sorted(([str(x) for x in r] for r in rows), key=key)
    if A.check:
        have = sorted((r for r in csv.reader(open(OUT)) if r and r[0] != "season"), key=key)
        api_cmp = [r for r in api if int(r[0]) in {int(h[0]) for h in have}]
        if have != api_cmp:
            for r in sorted(set(map(tuple, have)) ^ set(map(tuple, api_cmp))):
                print(("file " if list(r) in have else "API  ") + ",".join(r))
            sys.exit(1)
        missing = sorted({int(r[0]) for r in api} - {int(h[0]) for h in have})
        print(f"playoff_series.csv matches the NHL API ({len(have)} series)" + (f"; seasons in the API, not in the file: {missing}" if missing else ""))
        return
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f); w.writerow(COLS); w.writerows(api)
    print(f"wrote {OUT} ({len(api)} series)")


if __name__ == "__main__":
    main()
