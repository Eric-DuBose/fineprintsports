"""MoneyPuck team game-by-game data (expected goals by their model) for the NHL model review.

    python3 pull/moneypuck.py              # seasons 2020-21 onward -> data/external/moneypuck/team_games.csv.gz
    python3 pull/moneypuck.py --since 2015

Source: https://moneypuck.com/data.htm (the page lists this file for download). Terms on that page: free for
non-commercial use, credit MoneyPuck.com wherever something shown used their data as an input, no scraping beyond the
listed files. So: one download per run of a listed file, never committed to this public repo (data/external/ is
gitignored; the workflow keeps it as an artifact), and any graphic built on it says "Data: MoneyPuck.com".
Full review: docs/data/SOURCES.md.

Output: one row per team per game per situation (5on5 and all), with MoneyPuck's raw, score-and-venue adjusted and
flurry-adjusted xG for and against, plus goals and unblocked shots. game_id matches the NHL API game id.
"""
import argparse, io, pathlib, sys, time, urllib.request
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "external" / "moneypuck"
URL = "https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv"
UA = "fineprint-data-pull/1.0 (once a week, listed file only)"
KEEP = ["team", "season", "gameId", "gameDate", "home_or_away", "opposingTeam", "situation", "iceTime",
        "xGoalsFor", "xGoalsAgainst", "scoreVenueAdjustedxGoalsFor", "scoreVenueAdjustedxGoalsAgainst",
        "flurryScoreVenueAdjustedxGoalsFor", "flurryScoreVenueAdjustedxGoalsAgainst",
        "goalsFor", "goalsAgainst", "unblockedShotAttemptsFor", "unblockedShotAttemptsAgainst",
        "highDangerxGoalsFor", "highDangerxGoalsAgainst"]


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read()
        except Exception as e:  # network hiccup: back off and retry
            print(f"  {url}: {e} (try {i + 1}/{tries})", file=sys.stderr)
            time.sleep(10 * (i + 1))
    sys.exit(f"MoneyPuck download failed: {url}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--since", type=int, default=2020); a = ap.parse_args()
    raw = get(URL)
    d = pd.read_csv(io.BytesIO(raw), usecols=lambda c: c in KEEP, low_memory=False)
    d = d[(d.season >= a.since) & d.situation.isin(["5on5", "all"])]
    d = d.rename(columns={"gameId": "game_id"})
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "team_games.csv.gz"
    d.to_csv(f, index=False)
    print(f"MoneyPuck: {len(d)} rows, seasons {d.season.min()}-{d.season.max()}, last game {d.gameDate.max()} -> {f}")


if __name__ == "__main__":
    main()
