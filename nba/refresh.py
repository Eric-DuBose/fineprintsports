"""Morning NBA data refresh from ESPN's public JSON (site.api.espn.com).

  python3 nba/refresh.py                 # today (ET): standings through last night + tonight's slate
  python3 nba/refresh.py --date 2026-12-07

Writes:
  nba/data/standings_<D-1>.csv   standings through last night's games (format read by nba/standings.py)
  nba/data/games_<D-1>.csv       last night's finals
  nba/data/slate_<D>.csv         tonight's games: time ET, TV, ESPN line if posted

Checks: 30 teams, league W == L, every final from last night is reflected in a team's games played
compared with the previous snapshot when one exists. Fails loudly instead of writing bad data.
"""
import argparse, csv, datetime as dt, json, pathlib, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from teams import TEAMS, abbr  # noqa: E402
from cup import is_cup_final  # noqa: E402

DATA = ROOT / "data"
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "Mozilla/5.0 (fineprint-nba-refresh)"}
STANDINGS = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings?level=2"
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}&limit=50"
COLS = "team,name,conf,w,l,home,away,div_rec,conf_rec,ppg,opp_ppg,streak,l10".split(",")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as f:
        return json.load(f)


def _stats(entry):
    """ESPN stat list -> dict keyed by name, type and abbreviation (whichever exist)."""
    out = {}
    for s in entry["stats"]:
        for k in (s.get("name"), s.get("type"), s.get("abbreviation"), s.get("shortDisplayName")):
            if k:
                out.setdefault(k.lower(), s)
    return out


def _val(st, *keys, display=False):
    for k in keys:
        s = st.get(k.lower())
        if s is not None:
            if display:
                return s.get("displayValue") or s.get("summary") or ""
            return s.get("value")
    raise KeyError(f"none of {keys} in ESPN stats: {sorted(st)}")


def fetch_standings():
    js = get(STANDINGS)
    rows = []
    for child in js["children"]:
        conf = "East" if "east" in child["name"].lower() else "West"
        entries = child["standings"]["entries"]
        seeded = []
        for e in entries:
            st = _stats(e)
            seed = _val(st, "playoffSeed", "seed") if any(k in st for k in ("playoffseed", "seed")) else 99
            seeded.append((seed or 99, e, st))
        seeded.sort(key=lambda x: x[0])  # ESPN's seed = official tiebreak order
        for _, e, st in seeded:
            a = abbr(e["team"].get("abbreviation") or e["team"]["displayName"])
            w, l = int(_val(st, "wins")), int(_val(st, "losses"))
            pf = _val(st, "avgPointsFor", "pointsFor")
            pa = _val(st, "avgPointsAgainst", "pointsAgainst")
            if pf > 400:  # season totals, not per game
                pf, pa = pf / (w + l), pa / (w + l)
            rows.append(dict(
                team=a, name=TEAMS[a][0], conf=conf, w=w, l=l,
                home=_val(st, "home", "Home", display=True), away=_val(st, "road", "Road", "away", display=True),
                div_rec=_val(st, "vsdiv", "vs. Div.", "DIV", display=True),
                conf_rec=_val(st, "vsconf", "vs. Conf.", "CONF", display=True),
                ppg=f"{pf:.1f}", opp_ppg=f"{pa:.1f}",
                streak=_val(st, "streak", display=True), l10=_val(st, "lasttengames", "Last Ten Games", "L10", display=True),
            ))
    assert len(rows) == 30, f"ESPN standings: expected 30 teams, got {len(rows)}"
    assert sum(r["w"] for r in rows) == sum(r["l"] for r in rows), "ESPN standings: league W != L"
    return rows


def fetch_day(day):
    js = get(SCOREBOARD.format(ymd=day.strftime("%Y%m%d")))
    games = []
    for ev in js.get("events", []):
        comp = ev["competitions"][0]
        side = {c["homeAway"]: c for c in comp["competitors"]}
        start = dt.datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ET)
        tv = []
        for b in comp.get("broadcasts", []):
            if b.get("market", "national") == "national":
                tv += b.get("names", [])
        for b in comp.get("geoBroadcasts", []):
            if b.get("market", {}).get("type") == "National":
                n = b.get("media", {}).get("shortName")
                if n and n not in tv:
                    tv.append(n)
        odds = (comp.get("odds") or [{}])[0]
        games.append(dict(
            away=abbr(side["away"]["team"]["abbreviation"]), home=abbr(side["home"]["team"]["abbreviation"]),
            time_et=f"{start:%-I:%M}", start=start.isoformat(),
            tv=" / ".join(tv) if tv else "Local TV", line=odds.get("details", ""),
            status=comp["status"]["type"]["name"], cup=is_cup_final(ev),
            away_pts=side["away"].get("score", ""), home_pts=side["home"].get("score", ""),
        ))
    return games


def write_csv(path, rows, cols):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="today's date in ET (default: now in ET)")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(ET).date()
    last = today - dt.timedelta(days=1)
    DATA.mkdir(exist_ok=True)

    finals = [g for g in fetch_day(last) if g["status"] == "STATUS_FINAL" and not g["cup"]]   # the Cup final does not count in the standings
    rows = fetch_standings()
    # every team that played last night must have one more game than in the previous snapshot
    prev = sorted(DATA.glob("standings_*.csv"))
    prev = [p for p in prev if p.stem.split("_")[1] < last.isoformat()]
    if prev:
        before = {r["team"]: int(r["w"]) + int(r["l"]) for r in csv.DictReader(open(prev[-1]))}
        played = {t for g in finals for t in (g["away"], g["home"])}
        for r in rows:
            if r["team"] in played and r["w"] + r["l"] <= before.get(r["team"], 0):
                raise SystemExit(f"{r['team']} played on {last} but ESPN standings haven't counted it yet; rerun later")
    write_csv(DATA / f"standings_{last}.csv", rows, COLS)
    write_csv(DATA / f"games_{last}.csv", finals, ["away", "away_pts", "home", "home_pts"])
    slate = sorted(fetch_day(today), key=lambda g: g["start"])
    write_csv(DATA / f"slate_{today}.csv", slate, ["away", "home", "time_et", "tv", "line"])
    print(f"standings through {last}: ok · {len(finals)} finals · {len(slate)} games tonight")


if __name__ == "__main__":
    main()
