"""Which team a player is on now, for the model's rosters (availability.py).

Until Dec 29 2026 a player stayed on the team of his latest box score, so a traded player counted for his old team until he
played for the new one (Anthony Davis and Draymond Green, Dec 29). Two public ESPN lists settle it sooner, read each morning
and again right before the NBA Tonight page posts:

  nba/data/rosters_<date>.json    every team's roster: {player id: [team, name]}
  nba/data/injuries_<date>.json   the injury report, which lists a traded player under his new team, often the same day

The latest list saved after a player's last box score wins. On the same day a list that shows a move beats one that doesn't
(the two update at different times). In neither list: he stays where he last played, as before. This only moves players
between teams; it never adds or drops one.

  python nba/rosters.py 2026-12-30        read the rosters and save them for that day (never fails the run)
"""
import json, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{t}/roster"
TEAMS = ("ATL BKN BOS CHA CHI CLE DAL DEN DET GS HOU IND LAC LAL MEM MIA MIL MIN NO NY OKC ORL PHI PHX POR SA SAC TOR UTAH WSH").split()
FROM = "2026-12-30"   # first day it counts: the numbers of games already played never move (Eric, Dec 22 2026)


def parse(raw, team):
    """{player id: [team, name]} from one team's roster (a flat list, or lists by position)."""
    out = {}
    for a in raw.get("athletes") or []:
        for p in (a["items"] if "items" in a else [a]):
            if p.get("id"): out[str(p["id"])] = [team, p.get("displayName", "")]
    return out


def fetch():
    """Every team's roster now, or None unless all 30 were read: a half list would look like a trade that wasn't."""
    out = {}
    for t in TEAMS:
        for n in range(3):
            try:
                raw = json.load(urllib.request.urlopen(urllib.request.Request(URL.format(t=t.lower()), headers={"User-Agent": "Mozilla/5.0"}), timeout=15))
                one = parse(raw, t)
                if len(one) >= 10: break
                err = f"{len(one)} players"
            except Exception as e:  # noqa: BLE001
                err = repr(e)
            time.sleep(2 * (n + 1))
        else:
            print(f"::warning title=NBA rosters not refreshed::{t}: {err}; the injury report alone says who moved"); return None
        out.update(one)
    return out


def save(day, data=None):
    r = fetch()
    if r: ((data or ROOT / "data") / f"rosters_{day}.json").write_text(json.dumps(r, sort_keys=True, separators=(",", ":")).replace('],"', '],\n"') + "\n")
    return r


def lists(asof, data=None):
    """[(day, {id: team} from the rosters, [injury report entries])], newest first, days up to `asof`."""
    data = data or ROOT / "data"; days = {}
    for k, name in enumerate(("rosters", "injuries")):
        for f in data.glob(f"{name}_20*.json"):
            d = f.stem.split("_")[1]
            if d > asof: continue
            try: x = json.loads(f.read_text())
            except ValueError: continue
            days.setdefault(d, [{}, []])[k] = {p: v[0] for p, v in x.items()} if k == 0 else x
    return [(d, *days[d]) for d in sorted(days, reverse=True)]


def moves(last, asof, names, key, data=None, start=None):
    """{player id: (new team, first day a list showed it)} for players now on another team than their latest box score.
    last: {id: (team, date of latest box score)}; names: {id: name}, key: name -> matching key, for entries without an id."""
    asof = asof or "9999"
    if asof < (FROM if start is None else start): return {}
    by = {}
    for p in last: by.setdefault(key(names.get(p, "")), []).append(p)
    said = {}                                             # {id: [(day, team)]}, newest first
    for d, roster, rep in lists(asof, data):
        inj = {}
        for e in rep:
            p = str(e.get("id") or ""); same = by.get(key(e.get("name", "")), [])
            if not p and len(same) == 1: p = same[0]
            if p in last: inj[p] = e["team"]
        for p in inj.keys() | (roster.keys() & last.keys()):
            old, seen = last[p]
            if d <= seen: continue
            t = next((x for x in (inj.get(p), roster.get(p)) if x and x != old), old)
            said.setdefault(p, []).append((d, t))
    out = {}
    for p, s in said.items():
        t = s[0][1]
        if t == last[p][0]: continue
        first = s[0][0]
        for d, x in s:
            if x != t: break
            first = d
        out[p] = (t, first)
    return out


if __name__ == "__main__":
    got = save(sys.argv[1])
    print(f"rosters for {sys.argv[1]}: {len(got)} players" if got else "rosters not saved")
