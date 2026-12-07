"""Pull the NBA season from the NBA's public site feeds (cdn.nba.com) into nba/raw/.

Usage: python nba/refresh.py [--days N]   (N = also re-pull games from the last N days; default: only missing games)

Writes (nba/raw/ is git-ignored):
  raw/schedule.json             full league schedule with scores and records
  raw/box/<gameId>.json.gz      final box score per game
  raw/pbp/<gameId>.json.gz      play-by-play per game
Regular-season games only (gameId prefix 002). models.py checks every box score against the schedule's final.
"""
import argparse, gzip, json, pathlib, sys, time, urllib.request
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw"
CDN = "https://cdn.nba.com/static/json"
HDR = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.nba.com/", "Accept": "application/json"}


def fetch(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=30) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print(f"  failed {url}: {e}", file=sys.stderr)
                return None
            time.sleep(2 * (i + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0)
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    s = fetch(f"{CDN}/staticData/scheduleLeagueV2.json")
    if not s:
        sys.exit("schedule download failed")
    (RAW / "schedule.json").write_bytes(s)
    sched = json.loads(s)["leagueSchedule"]
    print("season", sched.get("seasonYear"))
    finals = [g for d in sched["gameDates"] for g in d["games"] if g["gameId"].startswith("002") and g["gameStatus"] == 3]
    cutoff = datetime.utcnow() - timedelta(days=a.days) if a.days else None
    n = 0
    for g in finals:
        gid = g["gameId"]
        when = datetime.strptime(g["gameDateEst"][:10], "%Y-%m-%d")
        for kind, url in (("box", f"{CDN}/liveData/boxscore/boxscore_{gid}.json"),
                          ("pbp", f"{CDN}/liveData/playbyplay/playbyplay_{gid}.json")):
            p = RAW / kind / f"{gid}.json.gz"
            if p.exists() and not (cutoff and when >= cutoff):
                continue
            b = fetch(url)
            if b:
                p.parent.mkdir(exist_ok=True)
                p.write_bytes(gzip.compress(b))
                n += 1
            time.sleep(0.15)
    print(f"{len(finals)} final regular-season games; {n} files written")


if __name__ == "__main__":
    main()
