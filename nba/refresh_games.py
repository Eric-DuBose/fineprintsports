"""Pull the NBA season into nba/raw/: the NBA's own feeds (cdn.nba.com) when they answer, else ESPN's public API.

Usage: python nba/refresh_games.py [--days N]   (N = also re-pull games from the last N days; default: only missing games)

Writes (nba/raw/ is git-ignored):
  raw/schedule.json             full league schedule with scores and records
  raw/box/<gameId>.json.gz      final box score per game
  raw/pbp/<gameId>.json.gz      play-by-play per game
Regular-season games only (gameId prefix 002). models.py checks every box score against the schedule's final.
cdn.nba.com refuses GitHub's runners (403), so in Actions the ESPN path runs and writes instead:
  raw/espn/scoreboard_<YYYYMMDD>.json, raw/espn/summary_<eventId>.json.gz   (box score + play-by-play per game)
"""
import argparse, gzip, json, pathlib, sys, time, urllib.request
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from cup import is_cup_final  # noqa: E402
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
    s = fetch(f"{CDN}/staticData/scheduleLeagueV2.json", tries=1)
    if not s:
        print("cdn.nba.com unavailable; using ESPN")
        return espn(a.days)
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


ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
START = datetime(2026, 10, 20)   # 2026-27 opening night window; scoreboard days with no games are just empty


def espn(days):
    out = RAW / "espn"; out.mkdir(parents=True, exist_ok=True)
    today = datetime.utcnow() - timedelta(hours=5)
    d, n, finals = START, 0, 0
    while d.date() <= today.date():
        ymd = d.strftime("%Y%m%d"); sp = out / f"scoreboard_{ymd}.json"
        recent = (today - d).days <= max(days, 2)
        if not sp.exists() or recent:
            b = fetch(f"{ESPN}/scoreboard?dates={ymd}")
            if b: sp.write_bytes(b)
        if sp.exists():
            for ev in json.loads(sp.read_bytes()).get("events", []):
                st = ev["competitions"][0]["status"]["type"]
                if ev['id'] == '401910212': print('ORLCHA', json.dumps(ev['competitions'][0]['status']), [(c['team']['abbreviation'], c.get('score'), [x.get('value') for x in c.get('linescores', [])], c.get('records', [{}])[0].get('summary')) for c in ev['competitions'][0]['competitors']])
                if ev.get("season", {}).get("type") != 2 or not st.get("completed") or is_cup_final(ev):
                    continue   # the NBA Cup final is not a regular-season game (nba/cup.py)
                finals += 1
                gp = out / f"summary_{ev['id']}.json.gz"
                if gp.exists() and not recent:
                    continue
                b = fetch(f"{ESPN}/summary?event={ev['id']}")
                if b:
                    gp.write_bytes(gzip.compress(b)); n += 1
                time.sleep(0.15)
        d += timedelta(days=1)
    print(f"ESPN: {finals} final regular-season games; {n} game files written")


if __name__ == "__main__":
    main()
