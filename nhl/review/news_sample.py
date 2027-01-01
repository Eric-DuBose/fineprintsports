"""Print a short sample of every pregame news source nhl/game/news.py reads, so its parsers can be checked against the
real format (the cloud sandbox can't reach these hosts). Run by .github/workflows/model-review.yml (review
"nhl-news-sample"); trigger it once around midday and once about an hour before the first puck drop to see whether
starting goalies show up. Prints to the job log only (a few entries per source, no ESPN text), saves nothing.

    python3 nhl/review/news_sample.py [YYYY-MM-DD]
"""
import datetime, json, os, sys, zoneinfo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game"))
import news as N

N.MAX_AGE_MIN = 0
date = sys.argv[1] if len(sys.argv) > 1 else datetime.datetime.now(zoneinfo.ZoneInfo("America/New_York")).strftime("%Y-%m-%d")


def sheet(gid):
    """The NHL's official roster sheet for one game: who is listed, and the scratches, in the order printed."""
    import re, urllib.request
    y = int(str(gid)[:4])
    try:
        req = urllib.request.Request(f"https://www.nhl.com/scores/htmlreports/{y}{y + 1}/RO{str(gid)[4:]}.HTM", headers={"User-Agent": "Mozilla/5.0 (fineprint-stats)"})
        with urllib.request.urlopen(req, timeout=15) as f:
            raw, mod = f.read().decode("utf-8", "replace"), f.headers.get("Last-Modified")
    except Exception as e:  # noqa: BLE001
        return print(f"   roster sheet {gid}: not there ({type(e).__name__}: {e})")
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw.replace("&nbsp;", " ")))
    print(f"   roster sheet {gid}: last modified {mod}; number/position pairs {len(re.findall(r' [0-9]{1,2} [CLRDG] ', txt))}; scratches heading: {'cratches' in txt}; text: {txt[:2600]}")


def shape(x, depth=0, maxd=4):
    """Keys and types of a JSON value, lists shown by their first element."""
    pad = "  " * depth
    if isinstance(x, dict):
        out = []
        for k, v in list(x.items())[:40]:
            if isinstance(v, (dict, list)) and depth < maxd:
                out.append(f"{pad}{k}: {type(v).__name__}" + (f"[{len(v)}]" if isinstance(v, list) else ""))
                out.append(shape(v, depth + 1, maxd))
            else:
                out.append(f"{pad}{k}: {repr(v)[:60]}")
        return "\n".join(o for o in out if o)
    if isinstance(x, list) and x:
        return shape(x[0], depth, maxd)
    return ""


print(f"=== ESPN NHL injuries ({N.INJ_URL})")
raw = N._get(N.INJ_URL, f"sample_inj_{date}")
if raw:
    print(shape(raw, maxd=5))
    rows = N.parse_injuries(raw)
    print(f"parsed {len(rows)} rows; statuses: {sorted({r['status'] for r in rows})}; fantasy: {sorted({r['fantasy'] for r in rows})}")
    print(f"teams parsed: {len({r['team'] for r in rows})}; unknown team names: "
          f"{[b.get('displayName') for b in raw.get('injuries', []) if N.key(b.get('displayName', '')) not in N.TEAM_NAMES]}")
    for r in rows[:5]: print("  ", r["team"], r["name"], r["status"], r["fantasy"], "out" if N.is_out(r["status"]) or N.is_out(r["fantasy"]) else "")

print(f"\n=== NHL roster (BOS)")
ro = N._get(f"{N.NHL}/roster/BOS/current", f"sample_roster_{date}")
if ro: print(shape(ro, maxd=2)); print("parsed", len(N.parse_roster(ro)), "players")

print(f"\n=== ESPN NHL scoreboard {date}")
sc = N._get(N.SCORE_URL.format(ymd=date.replace("-", "")), f"sample_score_{date}")
if sc:
    ev = (sc.get("events") or [{}])[0]
    comp = (ev.get("competitions") or [{}])[0]
    for c in comp.get("competitors", [])[:2]:
        print("competitor keys:", sorted(c.keys()))
        print("probables:", json.dumps(c.get("probables"), default=str)[:600])
    print("parsed probables:", N.parse_espn_probables(sc))

for d in (0, 1, 2):   # how early do starters show up, and with what status?
    day = (datetime.date.fromisoformat(date) + datetime.timedelta(days=d)).isoformat()
    raw = N._get(N.SCORE_URL.format(ymd=day.replace("-", "")), f"sample_score_{day}") or {}
    teams = sum(len((e.get("competitions") or [{}])[0].get("competitors", [])) for e in raw.get("events", []) or [])
    pr = N.parse_espn_probables(raw)
    st = [((q.get("status") or {}).get("type"), (q.get("status") or {}).get("name")) for e in raw.get("events", []) or [] for c in (e.get("competitions") or [{}])[0].get("competitors", []) for q in c.get("probables") or []]
    print(f"starters {day}: {len(pr)} of {teams} teams, {sum(v['confirmed'] for v in pr.values())} confirmed; statuses {sorted(set(map(str, st)))}; {pr}")

print(f"\n=== NHL game center for {date}")
sch = N._get(f"{N.NHL}/schedule/{date}", f"sample_sched_{date}") or {}
games = [g for w in sch.get("gameWeek", []) if w.get("date") == date for g in w.get("games", [])]
sheet(2026020640)  # a finished game, for comparison
for g in games[:4]:
    gid = g.get("id")
    print(f"-- game {gid} {g.get('awayTeam', {}).get('abbrev')}@{g.get('homeTeam', {}).get('abbrev')} state {g.get('gameState')}")
    box = N._get(f"{N.NHL}/gamecenter/{gid}/boxscore", f"sample_box_{gid}") or {}
    pbg = box.get("playerByGameStats") or {}
    for side in ("awayTeam", "homeTeam"):
        gl = (pbg.get(side) or {}).get("goalies") or []
        print(f"   boxscore {side} goalies:", [(x.get("playerId"), (x.get("name") or {}).get("default"), x.get("starter")) for x in gl])
    print("   parsed NHL starters:", N.parse_nhl_starters(box))
    land = N._get(f"{N.NHL}/gamecenter/{gid}/landing", f"sample_land_{gid}") or {}
    m = land.get("matchup") or {}
    print("   landing keys:", sorted(land.keys())[:30])
    print("   landing matchup keys:", sorted(m.keys()))
    gc = m.get("goalieComparison") or {}
    print("   goalieComparison:", json.dumps(gc, default=str)[:500])
    pbp = N._get(f"{N.NHL}/gamecenter/{gid}/play-by-play", f"sample_pbp_{gid}") or {}
    rs = pbp.get("rosterSpots") or []
    print(f"   play-by-play rosterSpots: {len(rs)} (dressed lineup posted?)", [sorted(x.keys()) for x in rs[:1]])
    # where a dressed lineup could show up before puck drop: scratches in the right rail, and the official roster sheet
    left = (datetime.datetime.fromisoformat(g["startTimeUTC"].replace("Z", "+00:00")) - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / 60
    rail = (N._get(f"{N.NHL}/gamecenter/{gid}/right-rail", f"sample_rail_{gid}") or {}).get("gameInfo") or {}
    print(f"   {left:.0f} min to puck drop; right-rail scratches:", {s_: [(x.get("lastName") or {}).get("default") for x in (rail.get(s_) or {}).get("scratches") or []] for s_ in ("awayTeam", "homeTeam")},
          "roster per team:", {t: sum(x.get("teamId") == t for x in rs) for t in {x.get("teamId") for x in rs}})
    sheet(gid)
