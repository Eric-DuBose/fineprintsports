"""Each morning: did yesterday's NBA and NHL posts use the right rosters? Feeds the one error count in the Evening wrap-up.

    python scripts/roster_check.py 2026-12-31        writes logs/roster-check/2026-12-31.json and prints a summary

Posts checked: both Tonight pages and every NHL game preview. Two lists come out, and only the first counts as errors (Eric's
0.1% standard, Jan 1 2027; definitions in the plan):
  errors         a goalie we printed as confirmed did not start; or the published reports already said something else when we
                 posted (the news watch, social/news_watch.py, saw the change within 10 minutes of the post)
  changed_after  who played differs from the list we used, with no sign that it was published before we posted. Not an error.
"not_checked" says what could not be looked at, so silence is never read as a pass. Files only: no network, no paid calls.
"""
import csv, datetime as dt, gzip, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT / "nba")]
NEAR = 10                       # minutes after posting in which a change counts as already out
REG_MIN, REG_GAMES = 15, 4      # NBA regular: 15+ minutes a game over his last 30 days, 4+ games


def read(p):
    try: return json.loads(p.read_text())
    except (OSError, ValueError): return None


def same(a, b):
    """'Andrei Vasilevskiy' and 'A. Vasilevskiy'."""
    from news import key
    a, b = key(a).split(), key(b).split()
    return bool(a and b) and a[-1] == b[-1] and a[0][0] == b[0][0]


def posts(day):
    """[(record name, sport, {games}, posted at)]"""
    out = []
    for name, sport, page in ((f"{day}-nba-tonight", "nba", f"nba/data/tonight/nba_{day}.json"), (f"{day}-tonight", "nhl", f"data/tonight/nhl_{day}.json")):
        m, p = read(ROOT / f"graphics/posted/{name}.json"), read(ROOT / page)
        if m and p and (m.get("x") or m.get("bluesky")): out.append((name, sport, {f'{g["away"]["abbr"]}@{g["home"]["abbr"]}' for g in p["games"]}, m["updated_at"]))
    for f in sorted((ROOT / f"graphics/nhl/previews/{day}").glob("*.json")):
        m, d = read(ROOT / f"graphics/posted/nhl-preview-{f.stem}.json"), read(f)
        if m and d and "@" in str(d.get("game")) and (m.get("x") or m.get("bluesky")): out.append((f"nhl-preview-{f.stem}", "nhl", {d["game"]}, m["updated_at"]))
    return out


def stale(ps, day, abbr=lambda sport, g: g):
    """Changes the news watch saw within NEAR minutes of a post that used the older list, and the sports with no watch that day."""
    bad, missing = [], []
    for sport in {p[1] for p in ps}:
        f = ROOT / f"social/news_watch/{day}-{sport}.jsonl"
        if not f.exists(): missing.append(f"{sport.upper()}: no news watch record, so whether a list was already out of date when we posted is not known"); continue
        rows = [json.loads(x) for x in f.read_text().splitlines()]
        for name, s, games, at in ps:
            for r in rows if s == sport else []:
                late = (dt.datetime.fromisoformat(r["at"]) - dt.datetime.fromisoformat(at)).total_seconds() / 60
                if r["game"] in {abbr(sport, g) for g in games} and 0 <= late <= NEAR and (r["changed"] or r["starters"]):
                    what = [f"{t} {n}: {a} to {b}" for t, n, a, b in r["changed"]] + [f"{t} starter: {a} to {b}" for t, a, b in r["starters"]]
                    bad.append(dict(post=name, kind="list out of date", what=f"{r['game']}: {'; '.join(what)}, seen {late:.0f} minutes after we posted"))
    return bad, missing


def goalies(day, ps, starts):
    """Printed goalies against who started. starts: {team: name}."""
    bad, after = [], []
    def one(post, t, name, sure):
        if t in starts and name and not same(name, starts[t]):
            (bad if sure else after).append(dict(post=post, kind="wrong goalie" if sure else "expected goalie changed", what=f"{t}: we printed {name}{' as confirmed' if sure else ' as expected'}, {starts[t]} started"))
    for name, sport, games, _ in ps:
        if sport != "nhl": continue
        if name.startswith("nhl-preview"):
            alt = next((a for _, a in (read(ROOT / f"graphics/nhl/previews/{day}/{name[12:]}.json") or {}).get("posts", [{}])[0].get("more", []) if a.startswith("The goalies.")), "")
            for t, who in ((read(ROOT / f"graphics/posted/{name}.json") or {}).get("starters") or {}).items():
                one(name, t, who, "Confirmed starters." in alt or f'{who.split(" ", 1)[-1]} confirmed' in alt)
        else:
            for g in (read(ROOT / f"data/tonight/nhl_{day}.json") or {}).get("games", []):
                b = g.get("box") or {}
                for t, row in zip((g["away"]["abbr"], g["home"]["abbr"]), b.get("rows") or []): one(name, t, None if row[0] == "Not announced" else row[0], b.get("title") == "STARTING GOALIES")
    return bad, after


def nhl(day):
    """({team: starting goalie}, {team: names who dressed})"""
    y = int(day[:4]) - (int(day[5:7]) < 7); D = ROOT / "nhl/game/data"
    G = {r["game_id"]: r for r in csv.DictReader(open(D / f"games_{y}{y + 1}.csv")) if r["date"] == day}
    st, on = {}, {}
    for r in csv.DictReader(gzip.open(D / f"lineups_{y}{y + 1}.csv.gz", "rt")):
        g = G.get(r["game_id"])
        if not g: continue
        t = g["home"] if r["team_id"] == g["home_id"] else g["away"]; on.setdefault(t, []).append(r["name"])
        if r["pos"] == "G" and str(r["starter"]).lower() in ("true", "1", "1.0"): st[t] = r["name"]
    return st, on


def nba_lists(day):
    """Regulars whose night differed from the injury list our page used."""
    import pandas as pd
    rep = read(ROOT / f"nba/data/injuries_{day}.json")
    if rep is None: return [], ["NBA: no saved injury list for the day"]
    b = pd.read_csv(ROOT / "nba/data/player_box.csv").merge(pd.read_csv(ROOT / "nba/data/games.csv")[["game_id", "date"]], on="game_id")
    b["d"] = (pd.to_datetime(b.date) - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")   # the file is in UTC: a 7 PM ET game carries the next day
    b["m"] = pd.to_numeric(b.MIN, errors="coerce").fillna(0); st = {str(r["id"]): r["status"] for r in rep}; out = []
    today = b[b.d == day]
    if today.empty: return [], ["NBA: last night's box scores are not in yet"]
    past = b[(b.d < day) & (b.d >= str(dt.date.fromisoformat(day) - dt.timedelta(days=30))) & (b.m > 0)]
    for t, x in today.groupby("team"):
        p = past[past.team == t]; played = set(x[x.m > 0].player_id)
        if p.empty: continue
        last = set(p[p.game_id == p.sort_values("date").game_id.iloc[-1]].player_id); q = p.groupby("player_id").agg(m=("m", "mean"), n=("m", "size"), name=("name", "last"))
        for i, r in q[(q.m >= REG_MIN) & (q.n >= REG_GAMES)].iterrows():
            s = str(st.get(str(i), "not listed"))
            if s.lower().startswith("out") and i in played: out.append(f"{t} {r['name']}: listed out, played")
            elif not s.lower().startswith("out") and i in last and i not in played: out.append(f"{t} {r['name']}: {s.lower()}, did not play")
    return [dict(post=f"{day}-nba-tonight", kind="lineup differed", what=w) for w in out], []


def nhl_lists(day, on):
    from news import SAME_NAME, is_out, key
    twins = {k for _, k in SAME_NAME}   # two players, one name: the box score prints "E. Pettersson" for both
    rep = read(ROOT / f"nhl/game/data/news/news_{day}.json")
    if rep is None: return [], ["NHL: no saved injury report for the day"]
    return [dict(post=f"{day}-tonight", kind="lineup differed", what=f"{r['team']} {r['name']}: listed out, dressed") for r in rep["injuries"]
            if is_out(r["status"]) and key(r["name"]) not in twins and sum(same(r["name"], n) for n in on.get(r["team"], [])) == 1 and len([n for n in on[r["team"]] if key(n).split()[-1] == key(r["name"]).split()[-1]]) == 1], []


def check(day):
    ps = posts(day); st, on = nhl(day); from_espn = {"GSW": "GS", "NYK": "NY", "SAS": "SA", "NOP": "NO", "WAS": "WSH", "UTA": "UTAH"}
    abbr = lambda s, g: "@".join(from_espn.get(t, t) for t in g.split("@")) if s == "nba" else g
    bad, gaps = stale(ps, day, abbr); b2, after = goalies(day, ps, st)
    if any(p[1] == "nhl" for p in ps) and not st: gaps.append("NHL: last night's lineups are not in yet")
    for sport, f in (("nba", lambda: nba_lists(day)), ("nhl", lambda: nhl_lists(day, on))):
        if any(p[1] == sport for p in ps): a, g = f(); after += a; gaps += g
    gaps.append("NFL posts, recaps and standings are not part of this check")
    return dict(date=day, posts_checked=len(ps), posts_with_errors=len({b["post"] for b in bad + b2}), errors=bad + b2, changed_after=after, not_checked=gaps)


def main(day):
    r = check(day); f = ROOT / f"logs/roster-check/{day}.json"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
    print(f"{day}: {r['posts_checked']} posts checked, {r['posts_with_errors']} with a roster error; {len(r['changed_after'])} players changed after we posted")
    for k in ("errors", "changed_after"): [print(f"  {k}: {x['post']}: {x['what']}") for x in r[k]]
    for x in r["not_checked"]: print("  not checked:", x)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(dt.date.today() - dt.timedelta(days=1)))
