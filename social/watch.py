"""Post watch: what should have gone out against what did, every sport, X and Bluesky. Reads files only: no paid calls, no sign-ins.

    python social/watch.py [--now ISO] [--report FILE]     exits 1 when anything is at risk or missing

Three kinds of line:
  AT RISK  a post that is still ahead but in trouble: a preview not out an hour before puck drop, the Claude API out of credit,
           X refusing our posts
  MISSING  a post that should be out by now, with what is known about why
  HELD     a recap our own checks stopped
Schedule: NHL nhl/game/data/games_<season>.csv, NBA nba/data/slate_<date>.csv, NFL the nflverse schedule. The daily and weekly
graphics are DAILY below, plus nfl_cards(). What went out: graphics/posted/. .github/workflows/post-watch.yml runs it every 15 minutes and keeps
one GitHub issue open while something is wrong.
"""
import argparse, datetime as dt, json, pathlib, re, sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT / "nhl/game")]
from fresh import x_too_old   # noqa: E402

ET, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
NFL_GAMES = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"
RISK_MIN = 60                                     # a preview not out this close to puck drop is at risk
RECAP_H = {"NHL": 4.25, "NBA": 4.0, "NFL": 5.0}   # start of the game to "the recap should be out"
STANDINGS_BY = 9                                  # ET hour by which last night's NHL standings file should exist
LOOK_H = 26                                       # how far back a missing recap is still reported
DAILY = [  # marker kind, weekday (None = every day), ET time it must be out by
    ("standings", None, "11:45"), ("tonight", None, "17:15"), ("nba-standings", None, "12:30"), ("nba-tonight", None, "18:30"),
    ("nfl-standings", 1, "14:30"), ("nfl-schedule", 2, "12:30")]
NBA_ABBR = {"NY": "NYK", "NO": "NOP", "SA": "SAS", "GS": "GSW", "UTAH": "UTA", "WSH": "WAS"}


def read(p):
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def posted(name):
    return read(ROOT / f"graphics/posted/{name}.json")


def lacking(done, day, now, where=("x", "bluesky")):
    """Platforms a post is still missing from. X stops counting once a recap is too old for it."""
    return [p for p in where if not (done.get(p) or done.get(f"{p}_done") or (p == "x" and x_too_old(day, now)))]


def names(ps):
    return " and ".join({"x": "X", "bluesky": "Bluesky", "x_reply": "X (the reply)", "bluesky_reply": "Bluesky (the reply)"}[p] for p in ps)


def nhl_games(day):
    import preview_thread as T
    G = T.games(day)
    try:
        own = T.full_games(day, G) if len(G) else set()
    except FileNotFoundError:   # last night's standings land about 4:30 AM ET; until then only the always-on-X teams are known
        own = {int(g) for g, a, h in zip(G.game_id, G.away, G.home) if {a, h} & T.ALWAYS_FULL}
    return [(int(g.game_id), f"{g.away} at {g.home}", g.start.to_pydatetime(), T.platforms(int(g.game_id), own)) for g in G.itertuples()
            if getattr(g, "state", "FUT") not in ("PPD", "CNCL")]


def nba_games(day):
    import pandas as pd
    f = ROOT / f"nba/data/slate_{day}.csv"
    if not f.exists(): return []
    out = []
    for g in pd.read_csv(f).itertuples():
        m = re.match(r"(\d+):(\d+)", str(g.time_et))
        if not m: continue
        h = int(m[1]) + (12 if int(m[1]) < 11 else 0)   # 11 and 12 are morning and noon tips; the rest are PM
        out.append((f"{g.away} at {g.home}", dt.datetime(day.year, day.month, day.day, h, int(m[2]), tzinfo=ET)))
    return out


def nfl_games(now):
    import pandas as pd
    G = pd.read_csv(NFL_GAMES)
    G = G[pd.to_datetime(G.gameday).between(pd.Timestamp(now.date()) - pd.Timedelta(days=3), pd.Timestamp(now.date()) + pd.Timedelta(days=1))]
    return [(g.game_id, f"{g.away_team} at {g.home_team}", dt.datetime.fromisoformat(f"{g.gameday} {g.gametime}").replace(tzinfo=ET), g.gameday)
            for g in G.itertuples() if isinstance(g.gametime, str)]


def nfl_cards(now, today, G=None):
    """The weekly NFL posts that hang on the schedule: Thursday's Super Bowl odds, Tuesday's Scorecard, and the gameday clinch
    card. No clinch card is built on a day that can settle nothing, so only a card that was built and not posted counts as
    missing; a clinch run that fails is caught by the morning check (scripts/content_check.py)."""
    import pandas as pd
    clock = now.astimezone(ET).strftime("%H:%M")
    if clock < "11:55": return []
    G = pd.read_csv(NFL_GAMES, low_memory=False) if G is None else G
    G = G[G.game_type == "REG"]; G = G.assign(day=pd.to_datetime(G.gameday).dt.date)
    G = G[G.season == G[G.day <= today].season.max()]   # the latest season that has started
    done, left, out = G[G.day < today], G[G.day >= today], []
    if today.weekday() == 3 and clock >= "17:15" and len(done) and len(left):
        miss = lacking(posted(f"{today}-nfl-odds"), today, now)
        if miss: out.append(f"MISSING: the Super Bowl odds card for {today} is not on {names(miss)} (due by 17:15 ET)")
    if today.weekday() == 1 and clock >= "13:00":
        for wk, g in G.groupby("week"):
            if not 0 < (today - g.day.max()).days <= 6: continue
            miss = lacking(posted(f"nfl-{g.season.iloc[0]}_{int(wk):02d}_scorecard"), today, now)
            if miss: out.append(f"MISSING: Model vs Eric: The Scorecard, Week {int(wk)}, is not on {names(miss)} (due by 13:00 ET)")
    if (ROOT / f"graphics/nfl/weekly/nfl_clinch_{today}.json").exists():
        miss = lacking(posted(f"{today}-nfl-clinch"), today, now)
        if miss: out.append(f"MISSING: Who can clinch today ({today}) is built but not on {names(miss)} (due by 11:55 ET)")
    return out


def nfl_game_cards(now, today, G=None):
    """The single-game previews (nfl/game_cards.py), 20 minutes after each one was due. Nothing before they go live."""
    import pandas as pd
    sys.path.insert(0, str(ROOT / "nfl"))
    import game_cards as C
    if C.LIVE_FROM is None or str(today) < C.LIVE_FROM: return []
    G = pd.read_csv(NFL_GAMES, low_memory=False) if G is None else G
    G = G[(G.game_type == "REG") & (G.season == today.year - (today.month < 3))]; out = []
    for wk in G[G.gameday == str(today)].week.unique():
        on = dict(C.featured(G, int(wk)))
        for r in G[(G.gameday == str(today)) & G.game_id.isin(on)].itertuples():
            if now < C.post_at(r) + dt.timedelta(minutes=20): continue
            miss = lacking(posted(f"nfl-{r.game_id}_preview"), today, now)
            if miss: out.append(f"MISSING: NFL preview {r.away_team} at {r.home_team} ({on[r.game_id]}) is not on {names(miss)} (due by {C.post_at(r):%H:%M} ET)")
    return out


def previews(now, day):
    out, slate = [], nhl_games(day)
    prev = f"data/standings_{day - dt.timedelta(days=1)}.csv"
    import preview_thread as T
    if slate and now.astimezone(ET).hour >= STANDINGS_BY and not (T.ROOT / prev).exists():
        out.append(f"AT RISK: NHL previews need {prev} and it is not there (the NHL daily data run)")
    for gid, who, start, where in slate:
        mins = (start - now).total_seconds() / 60
        if not -180 <= mins <= RISK_MIN: continue
        miss = lacking(posted(f"nhl-preview-{gid}"), day, now, where)
        if not miss: continue
        r = read(ROOT / f"graphics/nhl/previews/{day}/{gid}.json")
        why = r.get("error") or "; ".join(r.get("needs_review") or [])
        clock = start.astimezone(ET).strftime("%-I:%M PM ET")
        head = f"AT RISK: NHL preview {who} ({clock}) is not on {names(miss)} yet" if mins > 10 else f"MISSING: NHL preview {who} ({clock}) never went out on {names(miss)}"
        out.append(head + (f". Last try: {why[:200]}" if why else ""))
    return out


def recap(sport, who, start, day, marker, cap, now):
    since = (now - start).total_seconds() / 3600
    if not RECAP_H[sport] <= since <= LOOK_H: return []
    st = str(cap.get("status", ""))
    if st.startswith("held"): return [f"HELD: {sport} recap {who} ({day}): {st[:200]}"]
    miss = lacking(posted(marker) if marker else {}, day, now)
    if not miss: return []
    return [f"MISSING: {sport} recap {who} ({day}) is not on {names(miss)}" + ("" if cap else ". It was never built")]


def recaps(now, today):
    out = []
    for day in (today - dt.timedelta(days=1), today):
        for gid, who, start, _ in nhl_games(day):
            out += recap("NHL", who, start, day, f"nhl-game-{gid}", read(ROOT / f"graphics/nhl/recaps/{day}/{gid}.json"), now)
        built = {}
        for f in (ROOT / f"graphics/nba/{day}").glob("*.json"):
            c = read(f); m = re.search(r"NBA Recap (\w+) at (\w+)", c.get("png", ""))
            if m: built[" at ".join(NBA_ABBR.get(t, t) for t in m.groups())] = (f.stem, c)
        for who, start in nba_games(day):
            gid, cap = built.get(who, (None, {}))
            out += recap("NBA", who, start, day, gid and f"nba-{gid}", cap, now)
    try:
        slate = nfl_games(now.astimezone(ET))
    except Exception as e:  # noqa: BLE001
        print(f"::warning::NFL schedule not read ({type(e).__name__}): NFL recaps not checked this time"); slate = []
    for gid, who, start, day in slate:
        out += recap("NFL", who, start, day, f"nfl-{gid}", read(ROOT / f"graphics/nfl/{day}/{gid}.json"), now)
    return out


def daily(now, today):
    out, clock = [], now.astimezone(ET).strftime("%H:%M")
    has = {"tonight": lambda: nhl_games(today), "nba-tonight": lambda: nba_games(today),
           "standings": lambda: nhl_games(today - dt.timedelta(days=1)), "nba-standings": lambda: nba_games(today - dt.timedelta(days=1))}
    if (ROOT / f"graphics/nhl/special/{today}.json").exists():   # a one-off in the standings slot (post.py special())
        has["standings"] = lambda: False
        miss = lacking(posted(f"{today}-nhl-special"), today, now, ("x", "bluesky", "x_reply", "bluesky_reply")) if clock >= "11:45" else []
        if miss: out.append(f"MISSING: the one-off NHL post for {today} is not on {names(miss)} (due by 11:45 ET)")
    for kind, wd, by in DAILY:
        if clock < by or (wd is not None and today.weekday() != wd) or (kind in has and not has[kind]()): continue
        if kind.startswith("nfl") and not (today.month >= 9 or today <= dt.date(today.year, 1, 7)): continue
        miss = lacking(posted(f"{today}-{kind}"), today, now)
        if miss: out.append(f"MISSING: {kind.replace('-', ' ')} graphic for {today} is not on {names(miss)} (due by {by} ET)")
    return out


def health(now):
    """What the last few hours of posts say about the two things that stop everything: API credit and the X sign-in."""
    rows = []
    for p in (ROOT / "graphics/posted").glob("*.json"):
        d = read(p)
        if not isinstance(d, dict) or not d.get("updated_at"): continue
        t = dt.datetime.fromisoformat(d["updated_at"])
        if dt.timedelta(0) <= now - t <= dt.timedelta(hours=14): rows.append((t, p.stem, d))
    rows.sort(key=lambda r: r[0])
    out, credit = [], []   # credit: (time, was the API out of credit)
    for t, _, d in rows:
        for r in d["copy_editor"] if isinstance(d.get("copy_editor"), list) else [d.get("copy_editor") or {}]:
            if r.get("verdict") in ("PASS", "FIX", "FAIL", "HOLD"): credit.append((t, False))
            if "credit balance" in " ".join(map(str, r.get("problems") or [])): credit.append((t, True))
    if credit and max(credit)[1]:
        out.append("AT RISK: the Claude API is out of credit, so captions are the plain backup ones. Add credit at https://platform.claude.com/settings/billing")
    both = [(stem, d) for _, stem, d in rows if not d.get("x_skipped") and (d.get("x") or d.get("x_done") or not stem.startswith("nhl-preview"))]
    if len(both) >= 2 and all((d.get("bluesky") or d.get("bluesky_done")) and not (d.get("x") or d.get("x_done")) for _, d in both[-2:]):
        out.append("AT RISK: the last 2 posts reached Bluesky but not X. Check the X sign-in (python3 social/x_auth.py) and X API credits (https://console.x.com)")
    return out


def goalie_changes(now, today, probables=None):
    """A preview already out names a goalie that ESPN's published starters no longer list, and the game hasn't started."""
    due = [(gid, who, d["starters"]) for gid, who, start, _ in nhl_games(today) if now < start
           for d in [posted(f"nhl-preview-{gid}")] if d.get("starters")]
    if not due: return []
    sys.path.insert(0, str(ROOT / "nhl/game"))
    import news
    if probables is None:
        probables = news.parse_espn_probables(news._get(news.SCORE_URL.format(ymd=today.strftime("%Y%m%d")), f"watch_{now:%H%M}"))
    return [f"CHANGED: NHL preview {who} is out with {name} in goal for {t}; the published starter is now {probables[t]['name']}"
            + (" (confirmed)" if probables[t]["confirmed"] else "")
            for _, who, st in due for t, name in st.items() if t in probables and news.key(probables[t]["name"]) != news.key(name)]


def graphic_holds(now):
    """Posts the Copy Editor stopped for something wrong on the graphic (social/held.py), from the last two days."""
    out = []
    for f in sorted((ROOT / "graphics/posted/held").glob("*.json")):
        r = read(f)
        if not r.get("held_at") or r.get("release") or now - dt.datetime.fromisoformat(r["held_at"]) > dt.timedelta(hours=48): continue
        d = posted(f.stem)
        if d.get("x") or d.get("bluesky"): continue
        out.append(f"HELD: {f.stem}, stopped before posting: {'; '.join(r.get('problems') or [])[:300]} "
                   f"(to post it anyway, add \"release\": true to graphics/posted/held/{f.name})")
    return out


def scheduled(now):
    """Timed one-off posts (graphics/scheduled/<name>.json) that aren't out 40 minutes after their time."""
    out = []
    for f in sorted((ROOT / "graphics/scheduled").glob("*.json")):
        at = dt.datetime.fromisoformat(read(f)["at"])
        if at + dt.timedelta(minutes=40) < now < at + dt.timedelta(hours=LOOK_H):
            miss = lacking(posted(f"scheduled-{f.stem}"), at.date(), at)
            if miss: out.append(f"MISSING: timed post {f.stem}, due {at.astimezone(ET):%-I:%M %p} ET, not on {names(miss)}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--now"); ap.add_argument("--report")
    a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(UTC)
    today = now.astimezone(ET).date()
    out = []
    for check in (lambda: health(now), lambda: previews(now, today), lambda: daily(now, today), lambda: nfl_cards(now, today), lambda: nfl_game_cards(now, today), lambda: recaps(now, today), lambda: scheduled(now), lambda: graphic_holds(now), lambda: goalie_changes(now, today)):
        try:
            out += check()
        except Exception as e:  # noqa: BLE001  one broken check never hides the others, and is itself reported
            out.append(f"AT RISK: part of the post watch itself failed: {type(e).__name__}: {str(e)[:200]}")
    if a.report: pathlib.Path(a.report).write_text("".join(f"- {p}\n" for p in out))
    for p in out: print(f"::error::{p}")
    print(f"post watch, {now.astimezone(ET):%a %b %-d %-I:%M %p} ET: " + (f"{len(out)} to look at" if out else "everything due is out"))
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
