"""Remaining NBA regular-season schedule from ESPN's public scoreboard, for the season simulation (nba/season_sim.py).

  python3 nba/schedule.py                    # from today (ET) to the end of the regular season
  python3 nba/schedule.py --from 2026-12-09

Writes nba/data/schedule.csv: game_id, date (ET), home, away (ESPN short codes, the same ones games.csv uses).
Only regular-season games that are not final. The NBA Cup final is left out (it does not count in the standings).
Cup knockout nights list "TBD" placeholders until the bracket is set; those are skipped here and the simulation fills
any team that is short of 82 games with games against an average opponent on a neutral floor.
Fails loudly if ESPN can't be reached, so a stale file is never mistaken for a fresh one.
"""
import argparse, csv, datetime as dt, json, pathlib, sys, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "data" / "schedule.csv"
ET = ZoneInfo("America/New_York")
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}&limit=50"
END = dt.date(2027, 4, 18)          # last possible regular-season day for 2026-27 (empty days are harmless)
UA = {"User-Agent": "Mozilla/5.0 (fineprint-nba-schedule)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as f:
                return json.load(f)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def is_cup_final(ev):
    notes = " ".join(n.get("headline", "") for c in ev.get("competitions", []) for n in c.get("notes", []))
    return "cup" in notes.lower() and ("final" in notes.lower() and "semi" not in notes.lower() and "quarter" not in notes.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start")
    a = ap.parse_args()
    d = dt.date.fromisoformat(a.start) if a.start else dt.datetime.now(ET).date()
    rows, tbd = [], 0
    while d <= END:
        js = get(URL.format(ymd=d.strftime("%Y%m%d")))
        for ev in js.get("events", []):
            if ev.get("season", {}).get("type") != 2:
                continue
            comp = ev["competitions"][0]
            if comp["status"]["type"].get("completed") or is_cup_final(ev):
                continue
            side = {c["homeAway"]: c["team"].get("abbreviation", "TBD") for c in comp["competitors"]}
            if "TBD" in side.values() or len(side) != 2:
                tbd += 1
                continue
            rows.append({"game_id": ev["id"], "date": d.isoformat(), "home": side["home"], "away": side["away"]})
        d += dt.timedelta(days=1)
        time.sleep(0.1)
    if len(rows) < 30 and d.month not in (4, 5):
        sys.exit(f"only {len(rows)} games found; ESPN scoreboard looks wrong, not writing")
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["game_id", "date", "home", "away"])
        w.writeheader(); w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} remaining games ({tbd} TBD placeholders skipped)")


if __name__ == "__main__":
    main()
