"""Pregame odds snapshots from The Odds API (free plan: 500 credits a month) to build our own closing-line history.

    ODDS_API_KEY=... python3 pull/odds.py nhl nba        # moneylines
    ODDS_API_KEY=... python3 pull/odds.py nfl --spreads  # moneylines + spreads + totals

Why: betting lines beat every house pregame model we have tested (docs/whitepapers/review/*-findings.md), and for the
NHL we have no line history at all to benchmark against. Each run appends the current US-book prices of every upcoming
game to data/external/odds/<sport>.csv.gz; the last snapshot before puck drop is the closing line.

Cost: The Odds API charges 1 credit per market per region per call; the /events and /scores calls used for nothing
here. NHL + NBA moneylines twice a day and NFL three markets on game days is about 150 credits a month.

Terms (the-odds-api.com/terms-and-conditions.html): use in our own site and models is fine, including commercially;
the raw data must not be republished as a feed or downloadable file. So it never goes in this public repo
(data/external/ is gitignored; the workflow keeps the history as an artifact). Full review: docs/data/SOURCES.md.
Without ODDS_API_KEY the script says so and exits 0, so the workflow stays green until Eric adds the key.
"""
import argparse, json, os, pathlib, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "external" / "odds"
SPORT = {"nhl": "icehockey_nhl", "nba": "basketball_nba", "nfl": "americanfootball_nfl"}
BASE = "https://api.the-odds-api.com/v4/sports/{}/odds"


def fetch(sport, markets, key):
    q = urllib.parse.urlencode({"apiKey": key, "regions": "us", "markets": ",".join(markets), "oddsFormat": "american"})
    for i in range(4):
        try:
            with urllib.request.urlopen(BASE.format(SPORT[sport]) + "?" + q, timeout=60) as r:
                left = r.headers.get("x-requests-remaining")
                return json.loads(r.read()), left
        except Exception as e:
            print(f"  {sport}: {e} (try {i + 1}/4)", file=sys.stderr)
            time.sleep(10 * (i + 1))
    sys.exit(f"odds pull failed for {sport}")


def rows(sport, events, now):
    for ev in events:
        for bk in ev.get("bookmakers", []):
            for mk in bk.get("markets", []):
                for oc in mk.get("outcomes", []):
                    yield {"pulled_utc": now, "sport": sport, "event_id": ev["id"], "commence_utc": ev["commence_time"],
                           "home": ev["home_team"], "away": ev["away_team"], "book": bk["key"], "market": mk["key"],
                           "outcome": oc["name"], "price": oc.get("price"), "point": oc.get("point"),
                           "book_updated_utc": mk.get("last_update")}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sports", nargs="+", choices=list(SPORT))
    ap.add_argument("--spreads", action="store_true", help="also spreads and totals (3 credits a call instead of 1)")
    a = ap.parse_args()
    key = os.environ.get("ODDS_API_KEY", "").strip()
    if not key:
        print("ODDS_API_KEY is not set: no odds pulled (add the free key as a repo secret to start the history).")
        return
    markets = ["h2h", "spreads", "totals"] if a.spreads else ["h2h"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.mkdir(parents=True, exist_ok=True)
    for sp in a.sports:
        ev, left = fetch(sp, markets, key)
        new = pd.DataFrame(list(rows(sp, ev, now)))
        f = OUT / f"{sp}.csv.gz"
        old = pd.read_csv(f) if f.exists() else pd.DataFrame()
        allr = pd.concat([old, new], ignore_index=True)
        allr.to_csv(f, index=False)
        print(f"{sp}: {len(ev)} games, {len(new)} prices this pull, {len(allr)} in history; credits left this month: {left}")


if __name__ == "__main__":
    main()
