"""Season history: replay every game from opening night and store a daily snapshot.

Inputs
  data/raw/hr_games_*.psv   full-season log (Date|Visitor|G|Home|G|OT/SO), plus data/games_*.csv daily files
Outputs
  data/history/games.csv           one row per game (date, away, home, goals, decision)
  data/history/daily_standings.csv one row per team per date: official + 3-2-1 standings, playoff status, streak, L10
  data/history/flips.csv           every team-date where playoff status differs under 3-2-1
Validation: replayed totals must equal the latest official snapshot for every team, or the script fails.
"""
import csv, glob, pathlib, sys, copy, datetime as dt
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "data/history"
NAMES = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF", "Calgary Flames": "CGY",
    "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL",
    "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL", "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM",
    "Florida Panthers": "FLA", "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montreal Canadiens": "MTL",
    "Nashville Predators": "NSH", "New Jersey Devils": "NJD", "New York Islanders": "NYI",
    "New York Rangers": "NYR", "Ottawa Senators": "OTT", "Philadelphia Flyers": "PHI",
    "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS", "Seattle Kraken": "SEA", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Mammoth": "UTA",
    "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK", "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}


def load_games():
    games = {}
    for p in sorted(glob.glob(str(ROOT / "data/raw/hr_games_*.psv"))):
        for line in open(p):
            d, v, vg, h, hg, x = line.rstrip("\n").split("|")
            games[(d, NAMES[v], NAMES[h])] = dict(date=d, away=NAMES[v], home=NAMES[h], ag=int(vg), hg=int(hg),
                                                  dec=x or "REG")
    for p in sorted(glob.glob(str(ROOT / "data/games_*.csv"))):  # daily files fill in anything newer
        for r in csv.DictReader(open(p)):
            games.setdefault((r["date"], r["away"], r["home"]), dict(
                date=r["date"], away=r["away"], home=r["home"], ag=int(r["away_goals"]),
                hg=int(r["home_goals"]), dec=r["decision"]))
    return sorted(games.values(), key=lambda g: g["date"])


def blank_rows(template):
    return [dict(team=t["team"], name=t["name"], division=t["division"], gp=0, w=0, l=0, otl=0, pts=0,
                 rw=0, ot_w=0, so_w=0, ot_l=0, so_l=0) for t in template]


def apply(by, g):
    a, h = by[g["away"]], by[g["home"]]
    win, lose = (a, h) if g["ag"] > g["hg"] else (h, a)
    for t in (win, lose):
        t["gp"] += 1
    win["w"] += 1; win["pts"] += 2
    if g["dec"] == "REG":
        win["rw"] += 1; lose["l"] += 1
    else:
        k = g["dec"].lower()
        win[f"{k}_w"] += 1; lose[f"{k}_l"] += 1; lose["otl"] += 1; lose["pts"] += 1
    return win["team"], lose["team"], g["dec"]


def main():
    latest = sorted(glob.glob(str(ROOT / "data/standings_*.csv")))[-1]
    official = {t["team"]: t for t in build.load_csv(latest)}
    rows = blank_rows(official.values())
    by = {t["team"]: t for t in rows}
    games = load_games()
    results = defaultdict(list)  # team -> list of 'W'/'L'/'O' in order
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "games.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "away", "away_goals", "home", "home_goals", "decision"])
        for g in games:
            w.writerow([g["date"], g["away"], g["ag"], g["home"], g["hg"], g["dec"]])

    daily, flips = [], []
    dates = sorted({g["date"] for g in games})
    for d in dates:
        for g in [g for g in games if g["date"] == d]:
            wt, lt, dec = apply(by, g)
            results[wt].append("W"); results[lt].append("L" if dec == "REG" else "O")
        divs = build.compute(copy.deepcopy(rows))
        for div, ts in divs.items():
            for t in ts:
                seq = results[t["team"]]
                streak = ""
                if seq:
                    last = seq[-1]; n = 0
                    for r in reversed(seq):
                        if r == last: n += 1
                        else: break
                    streak = f"{last}{n}"
                l10 = seq[-10:]
                rec = dict(date=d, team=t["team"], division=div, gp=t["gp"], w=t["w"], l=t["l"], otl=t["otl"],
                           pts=t["pts"], rw=t["rw"], ot_w=t["ot_w"], so_w=t["so_w"], ot_l=t["ot_l"], so_l=t["so_l"],
                           p321=t["p321"], div_rank=t["rank"], div_rank_321=t["adj"],
                           in_playoffs=int(t["in_off"]), in_playoffs_321=int(t["in_321"]), streak=streak,
                           l10=f'{l10.count("W")}-{l10.count("L")}-{l10.count("O")}')
                daily.append(rec)
                if t["in_off"] != t["in_321"]:
                    flips.append(rec)

    for name, data in (("daily_standings.csv", daily), ("flips.csv", flips)):
        with open(OUT / name, "w", newline="") as f:
            cols = list(daily[0].keys())
            w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(data)

    # validation against the latest official snapshot
    bad = []
    for t in rows:
        o = official[t["team"]]
        for k in ("gp", "w", "l", "otl", "pts", "rw", "ot_w", "so_w", "ot_l", "so_l"):
            if t[k] != o[k]:
                bad.append(f'{t["team"]} {k}: replay {t[k]} vs official {o[k]}')
    print(f"{len(games)} games, {len(dates)} game days, {dates[0]} → {dates[-1]}; {len(flips)} team-days with a 3-2-1 flip")
    if bad:
        print("VALIDATION FAILED:\n  " + "\n  ".join(bad)); sys.exit(1)
    print(f"Validated: all 32 teams match {pathlib.Path(latest).name} on every field")


if __name__ == "__main__":
    main()
