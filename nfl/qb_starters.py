"""Correct the coming games' starting quarterbacks in nflverse's games.csv before any house number is made from it.

games.csv repeats each team's last starter until someone updates it. On Dec 30 2026 all 32 Week 17 starters were simply the
last name listed, so J.J. McCarthy's broken thumb (known Dec 29) was in neither our score pick nor the Giants' playoff odds.
sim.py takes QB_PTS off a team whose listed starter is not its usual one, so a stale name means no deduction.

Two sources, applied only to games without a score:
  1. data/qb_starters.csv: named starters entered by hand, with the news source. A row counts only while games.csv still lists
     the name in `file_had`; once games.csv names anyone else, games.csv wins.
  2. ESPN's injury feed: a listed starter who is out (OUT below) no longer counts as the starter. The feed doesn't name the replacement, so
     the id becomes "out:<id>". The coming week only.
It also names, for a person to check, every usual starter who isn't listed to start and isn't on ESPN's report.

    python nfl/qb_starters.py [--games nfl/raw/games.csv] [--no-espn] [--check]      # --check: print, change nothing
A feed that can't be read is a warning; the hand list still applies.
"""
import argparse, csv, json, os, pathlib, re, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
HAND = ROOT / "data/qb_starters.csv"
FEED = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"
OUT = ("out", "injured reserve", "physically unable to perform", "suspension", "suspended")   # doubtful and questionable stay listed
SEASON = 2026


def key(name):
    """'J.J. McCarthy' and 'JJ McCarthy Jr.' read the same."""
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", str(name).lower()))


def feed(url=FEED):
    """{player key: status} for every quarterback on ESPN's injury report."""
    js = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)); out = {}
    for t in js.get("injuries") or []:
        for i in t.get("injuries") or []:
            a = i.get("athlete") or {}
            if (a.get("position") or {}).get("abbreviation") == "QB" and a.get("displayName"): out[key(a["displayName"])] = str(i.get("status") or "")
    if not out: raise ValueError("no quarterbacks in ESPN's injury feed")   # there is always one; an empty answer is a changed feed
    return out


def report(url=FEED):
    """[(team's full name, player, position, status)] for everyone on ESPN's injury report."""
    js = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    out = [(str(t.get("displayName") or ""), a["displayName"], (a.get("position") or {}).get("abbreviation") or "", str(i.get("status") or ""))
           for t in js.get("injuries") or [] for i in t.get("injuries") or [] for a in [i.get("athlete") or {}] if a.get("displayName")]
    if len({x[0] for x in out if x[0]}) < 20: raise ValueError("fewer than 20 teams on ESPN's injury page")
    return out


def usual(rows):
    """{team: (id, name)}: most starts this season, first to start on a tie, three or more starts (as sim.usual_qb and sim.qb_change)."""
    c, nm = {}, {}
    for r in sorted((r for r in rows if r["home_score"] != ""), key=lambda r: int(r["week"])):
        for s in ("home", "away"):
            q = r[f"{s}_qb_id"]
            if q: t = c.setdefault(r[f"{s}_team"], {}); t[q] = t.get(q, 0) + 1; nm[q] = r[f"{s}_qb_name"]
    best = {t: max(v.items(), key=lambda kv: kv[1]) for t, v in c.items()}
    return {t: (q, nm[q]) for t, (q, n) in best.items() if n >= 3}


def correct(rows, hand, hurt, season=SEASON):
    """Edits `rows` (games.csv as dicts) in place. Returns (changes, questions), both lists of sentences."""
    now = [r for r in rows if r["season"] == str(season)]; U = usual(now); todo = [r for r in now if r["home_score"] == "" and r["game_type"] == "REG"]
    changes, ask = [], []; week = min((int(r["week"]) for r in todo), default=0)
    H = {(h["game_id"], h["team"]): h for h in hand}
    for r in todo:
        for s in ("away", "home"):
            t, q, n = r[f"{s}_team"], r[f"{s}_qb_id"], r[f"{s}_qb_name"]; h = H.get((r["game_id"], t))
            if h and key(h["file_had"]) == key(n):
                r[f"{s}_qb_id"], r[f"{s}_qb_name"] = h["qb_id"], h["qb_name"]; changes.append(f"{r['game_id']} {t}: {h['qb_name']} starts, file had {n or 'nobody'}, ESPN status {hurt.get(key(n)) or 'none'} ({h['source']})")
                q, n = h["qb_id"], h["qb_name"]
            if int(r["week"]) != week or not q: continue
            st = hurt.get(key(n), "")
            if st.lower() in OUT:
                r[f"{s}_qb_id"] = "out:" + q; changes.append(f"{r['game_id']} {t}: {n} is listed to start but ESPN has {st}; counted as a backup starting")
            u = U.get(t)
            if u and u[0] != q and hurt and key(u[1]) not in hurt: ask.append(f"{r['game_id']} {t}: {n} is listed; usual starter {u[1]} is not on ESPN's injury report. Benched, or back?")
    return changes, ask


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--games", default=str(ROOT / "raw/games.csv")); ap.add_argument("--no-espn", action="store_true"); ap.add_argument("--check", action="store_true"); a = ap.parse_args()
    with open(a.games, newline="") as f: R = csv.DictReader(f); rows = list(R); cols = R.fieldnames
    hand = list(csv.DictReader(open(HAND, newline=""))) if HAND.exists() else []; hurt = {}
    if not a.no_espn:
        try: hurt = feed()
        except Exception as e: print(f"::warning::QB check: ESPN's injury feed can't be read ({type(e).__name__}: {e}); only the hand list was used")
    changes, ask = correct(rows, hand, hurt)
    if changes and not a.check:
        tmp = a.games + ".new"
        with open(tmp, "w", newline="") as f: w = csv.DictWriter(f, cols, lineterminator="\n"); w.writeheader(); w.writerows(rows)
        os.replace(tmp, a.games)
    print(f"QB check: {len(hurt)} quarterbacks on ESPN's report, {len(changes)} starters corrected")
    for c in changes: print("  FIXED " + c)
    for q in ask: print("  ASK " + q)


if __name__ == "__main__":
    main()
