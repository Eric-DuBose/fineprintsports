"""Check the outside facts our NFL odds are built from against ESPN, before a post is made from them.

social/league_check.py checks what a post prints. This checks what the model reads (Eric, Jan 1 2027): a wrong score, site or starter
never shows on the graphic, it only moves the odds.

    python nfl/input_check.py [--games nfl/raw/games.csv]

Every 2026 regular-season game: final score, home team, neutral site, and that no finished game is missing a score.
The coming week: kickoff date, betting line (3 points or more apart is a question) and each listed quarterback against the top of ESPN's
depth chart, which is how a benching shows.
WRONG lines end the run with exit code 1. ASK lines need a person. A feed that can't be read is an ASK too, never a silent pass.
"""
import argparse, csv, datetime as dt, json, pathlib, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from qb_starters import key  # noqa: E402

API = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
CODE = {"WSH": "WAS", "LAR": "LA"}
SEASON, LINE_GAP = 2026, 3.0


def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))


def board(events):
    """{(week, away, home): what ESPN has}. `line` is points the home team is favored by, as in games.csv."""
    out = {}
    for e in events:
        if (e.get("season") or {}).get("type") != 2: continue
        c = e["competitions"][0]; s = {x["homeAway"]: x for x in c["competitors"]}; o = next(iter(c.get("odds") or []), None) or {}
        t = {k: CODE.get(x["team"]["abbreviation"], x["team"]["abbreviation"]) for k, x in s.items()}
        out[(int(e["week"]["number"]), t["away"], t["home"])] = {
            "done": bool(c["status"]["type"].get("completed")), "score": tuple(int(s[k].get("score") or 0) for k in ("away", "home")),
            "neutral": bool(c.get("neutralSite")), "line": None if o.get("spread") is None else -float(o["spread"]),
            "day": dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York")).date().isoformat()}
    return out


def depth_qb(js):
    """The first quarterback on a team's ESPN depth chart, or None."""
    for chart in js.get("depthchart") or []:
        a = ((chart.get("positions") or {}).get("qb") or {}).get("athletes") or []
        if a: return a[0].get("displayName")
    return None


def compare(rows, real, depth):
    """(wrong, ask, counts). rows: games.csv as dicts; real: board(); depth: {team: first quarterback}."""
    wrong, ask, n = [], [], {"games": 0, "finals": 0, "lines": 0, "qbs": 0}
    rows = [r for r in rows if r["season"] == str(SEASON) and r["game_type"] == "REG"]; seen = set()
    week = min((int(r["week"]) for r in rows if r["home_score"] == ""), default=0)
    for r in rows:
        k = (int(r["week"]), r["away_team"], r["home_team"]); g = real.get(k); who = f"Week {k[0]} {k[1]} at {k[2]}"
        if g is None: wrong.append(f"{who}: ESPN has no such game, or the home team is the other one"); continue
        seen.add(k); n["games"] += 1
        if (r["location"] == "Neutral") != g["neutral"]: wrong.append(f"{who}: neutral site is {r['location'] == 'Neutral'} on ours, {g['neutral']} on ESPN")
        if r["home_score"] != "":
            ours = (int(float(r["away_score"])), int(float(r["home_score"]))); n["finals"] += 1
            if not g["done"]: wrong.append(f"{who}: final on ours, not on ESPN")
            elif ours != g["score"]: wrong.append(f"{who}: {ours[0]}-{ours[1]} on ours, {g['score'][0]}-{g['score'][1]} on ESPN")
            continue
        if g["done"]: wrong.append(f"{who}: final on ESPN ({g['score'][0]}-{g['score'][1]}), no score on ours")
        if k[0] != week or g["done"]: continue
        if r["gameday"] != g["day"]: wrong.append(f"{who}: {r['gameday']} on ours, {g['day']} on ESPN")
        if r["spread_line"] and g["line"] is not None:
            n["lines"] += 1
            if abs(float(r["spread_line"]) - g["line"]) >= LINE_GAP: ask.append(f"{who}: line is {float(r['spread_line']):g} on ours, {g['line']:g} on ESPN (points the home team is favored by)")
        for s in ("away", "home"):
            t, q = r[f"{s}_team"], r[f"{s}_qb_name"]; d = depth.get(t)
            if not d: ask.append(f"{who}: no ESPN depth chart for {t}, so {q or 'its starter'} is unchecked"); continue
            n["qbs"] += 1
            if r[f"{s}_qb_id"].startswith("out:"): continue   # already counted as a backup starting
            if key(d) != key(q): ask.append(f"{who}: {t} lists {q or 'nobody'} to start, ESPN's depth chart has {d} first")
    wrong += [f"Week {k[0]} {k[1]} at {k[2]}: on ESPN, missing from ours" for k in real if k not in seen and not any((k[0], k[2], k[1]) == (int(r["week"]), r["away_team"], r["home_team"]) for r in rows)]
    return wrong, ask, n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--games", default=str(ROOT / "raw/games.csv")); a = ap.parse_args()
    rows = list(csv.DictReader(open(a.games, newline=""))); ask, depth = [], {}
    try:
        real = {}
        for w in range(1, 19): real.update(board(get(f"{API}/scoreboard?seasontype=2&week={w}&dates={SEASON}&limit=100").get("events", [])))
        ids = {CODE.get(t["team"]["abbreviation"], t["team"]["abbreviation"]): t["team"]["id"] for t in get(f"{API}/teams?limit=40")["sports"][0]["leagues"][0]["teams"]}
    except Exception as e:  # noqa: BLE001
        print(f"::warning::NFL inputs not checked: ESPN can't be read ({type(e).__name__}: {e})\n  ASK every NFL input is unchecked today"); return 0
    for t, i in ids.items():
        try: depth[t] = depth_qb(get(f"{API}/teams/{i}/depthcharts"))
        except Exception as e: print(f"  depth chart {t}: {type(e).__name__}: {e}")  # noqa: BLE001
    wrong, more, n = compare(rows, real, depth); ask += more
    print(f"NFL inputs: {n['games']} games, {n['finals']} finals, {n['lines']} lines and {n['qbs']} quarterbacks compared with ESPN; {len(wrong)} wrong, {len(ask)} to ask about")
    for x in wrong: print("  WRONG " + x)
    for x in ask: print("  ASK " + x)
    if wrong: print(f"::error title=NFL inputs disagree with ESPN::{'; '.join(wrong)[:900]}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
