"""NHL game preview threads on X and Bluesky: one game at a time, built just before it posts.

    python3 nhl/game/preview_thread.py due [--now ISO]        next game to post: "<game_id> <date>", or nothing
    python3 nhl/game/preview_thread.py build DATE GAME_ID     facts -> copy (Claude) -> cards -> thread.json

When: each game posts once, in a window from 3 hours to 10 minutes before puck drop, earliest start first and the
Game of the Night first among games that start together (configs/tonight_<date>.py GOTN). The workflow runs every
15 minutes and posts one thread per run, so a crowded 7 PM slate spreads out over the afternoon.
What (Eric, Dec 12): four posts, one phone card each: pick, little things, ladder, special teams. Up to 5 games a
night get their own thread: any Lightning or Wild game, then the rest by the NHL desk's ranking (Game of the Night
first, then most combined standings points). Every other game goes into one roundup post (preview_roundup.py, up to 4
images). Each post carries both teams' slogan hashtags and #NHL.
Images are built in the job and not committed; the copy and thread text are kept in graphics/nhl/previews/<date>/.
Copy that fails its checks is held ("needs_review") and the run fails loudly instead of posting.
"""
import argparse, ast, datetime as dt, json, os, pathlib, subprocess, sys
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
ET = ZoneInfo("America/New_York")
OPEN_MIN, CLOSE_MIN = 180, 10   # post window: from 3 hours to 10 minutes before puck drop


def games(day):
    import pandas as pd
    season = f"{day.year}{day.year + 1}" if day.month >= 7 else f"{day.year - 1}{day.year}"
    G = pd.read_csv(ROOT / f"nhl/game/data/games_{season}.csv")
    G["start"] = pd.to_datetime(G.start_utc, utc=True)
    G["et_date"] = G.start.dt.tz_convert(ET).dt.date
    return G[(G.et_date == day) & (G.game_id.astype(str).str[4:6] == "02")]   # regular season


def config(day):
    """GOTN, starters and per-game time/TV/stakes from the NHL desk's tonight config, read without running it."""
    f = ROOT / f"configs/tonight_{day}.py"
    out = {"gotn": set(), "starters": {}, "listing": {}}
    if not f.exists():
        return out
    for node in ast.parse(f.read_text()).body:
        if not isinstance(node, ast.Assign) or not hasattr(node.targets[0], "id"):
            continue
        name = node.targets[0].id
        try:
            val = ast.literal_eval(node.value)
        except ValueError:
            continue
        if name == "GOTN": out["gotn"] = set(val)
        if name == "STARTERS": out["starters"] = dict(val)
        if name == "GAMES":
            for g in val:
                ifs = g[5] if isinstance(g[5], list) else [g[5]]
                out["listing"][f"{g[0]}@{g[1]}"] = dict(tv=g[3], stakes=[s for s in ifs + [g[6], g[7]] if s])
    return out


ALWAYS_FULL = {"TBL", "MIN"}   # Eric: Lightning and Wild games always get their own thread
N_FULL = 5                     # games a night with their own thread, Lightning and Wild included


def ranked(day, G=None, C=None):
    """Slate order the NHL desk uses on the tonight graphic: Game of the Night first, then most combined standings points."""
    import pandas as pd
    G = games(day) if G is None else G
    C = config(day) if C is None else C
    S = pd.read_csv(ROOT / f"data/standings_{day - dt.timedelta(days=1)}.csv").set_index("team")
    pts = lambda t: int(S.pts.get(t, 0)) if "pts" in S else 0
    rows = [(f"{a}@{h}" not in C["gotn"], -(pts(a) + pts(h)), int(gid)) for gid, a, h in zip(G.game_id, G.away, G.home)]
    return [gid for *_, gid in sorted(rows)]


def full_games(day, G=None, C=None):
    """Game ids that get their own thread tonight (the rest go in the roundup)."""
    G = games(day) if G is None else G
    must = [int(g) for g, a, h in zip(G.game_id, G.away, G.home) if {a, h} & ALWAYS_FULL]
    rest = [g for g in ranked(day, G, C) if g not in must]
    return set(must + rest[:max(0, N_FULL - len(must))])


def taken(gid, day, now):
    """Posted on both platforms, or built in the last 25 minutes (its post job may still be waiting its turn).
    A build older than that with no finished thread is retried; held copy is retried too (it is rewritten)."""
    m = ROOT / f"graphics/posted/nhl-preview-{gid}.json"
    if m.exists():
        d = json.loads(m.read_text())
        if d.get("x_done") and d.get("bluesky_done"):
            return True
    c = ROOT / f"graphics/nhl/previews/{day}/{gid}.json"
    if c.exists():
        built = json.loads(c.read_text()).get("built_utc")
        if built and (now - dt.datetime.fromisoformat(built)).total_seconds() < 25 * 60:
            return True
    return False


def due(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    day = now.astimezone(ET).date()
    G = games(day)
    if G.empty:
        return None
    C = config(day)
    own = full_games(day, G, C)   # decided on the whole slate, before the time window
    G = G[(G.state == "FUT") | (G.state == "PRE")] if "state" in G else G
    mins = (G.start - now).dt.total_seconds() / 60
    G = G[(mins <= OPEN_MIN) & (mins >= CLOSE_MIN)].copy()
    G = G[G.game_id.isin(own)]   # the rest go in the roundup
    G = G[[not taken(g, day, now) for g in G.game_id]]
    if G.empty:
        return roundup_due(day, now, own)
    G["gotn"] = [f"{a}@{h}" not in C["gotn"] for a, h in zip(G.away, G.home)]
    g = G.sort_values(["start", "gotn", "game_id"]).iloc[0]
    return f"{g.game_id} {day}"


def roundup_id(day):
    return int(f"{day:%Y%m%d}")   # 8 digits: never a real game id


def roundup_games(day, now, own=None):
    """Tonight's games without their own thread that haven't started (10+ minutes out), in start order."""
    G = games(day)
    own = full_games(day, G) if own is None else own
    G = G[~G.game_id.isin(own) & ((G.start - now).dt.total_seconds() / 60 >= CLOSE_MIN)]
    return G.sort_values(["start", "game_id"])


def roundup_due(day, now, own):
    """The roundup posts once, as soon as the first game it covers is inside the post window."""
    R = roundup_games(day, now, own)
    if R.empty or taken(roundup_id(day), day, now):
        return None
    return f"{roundup_id(day)} {day}" if (R.start.iloc[0] - now).total_seconds() / 60 <= OPEN_MIN else None


def build_roundup(day):
    """One post, up to 4 cards (visual/phone/nhl_roundup.py), for every game without its own thread."""
    import preview
    sys.path.insert(0, str(ROOT))
    from visual.phone import nhl_roundup
    from visual.cards import render
    now = dt.datetime.now(dt.timezone.utc)
    R = roundup_games(day, now)
    folder = ROOT / "out" / "preview" / f"{day}_roundup"
    folder.mkdir(parents=True, exist_ok=True)
    standings = f"data/standings_{day - dt.timedelta(days=1)}.csv"
    games_ = []
    for g in R.itertuples():
        F = preview.build(g.away, g.home, str(day), standings)
        F["game_id"] = int(g.game_id)
        (folder / f"{g.away}_at_{g.home}.json").write_text(json.dumps(F, default=str))
        games_.append((F, g.start.tz_convert(ET).strftime("%-I:%M %p")))
        print("facts", g.away, "at", g.home, flush=True)
    label = day.strftime("%a %b ") + str(day.day)
    pngs = render(nhl_roundup.cards(games_, label), folder / "cards" / "roundup")
    per = -(-len(games_) // len(pngs))
    alts = []
    for i in range(len(pngs)):
        lines = []
        for F, when in games_[i * per:(i + 1) * per]:
            p = nhl_roundup.P(F, {})
            nm = lambda t: F["teams"][t]["name"]
            sh, sa = p.final
            pick = "even, 50-50" if round(p.wp) == 50 else f"{nm(p.w)} {round(p.wp)}%"
            lines.append(f"{nm(p.a)} at {nm(p.h)}, {when} ET: our pick {pick}, projected final {nm(p.h)} {sh}, {nm(p.a)} {sa}.")
        alts.append(" ".join(lines)[:1000])
    names = ", ".join(f"{F['teams'][F['away']]['name']} at {F['teams'][F['home']]['name']}" for F, _ in games_)
    text = f"The rest of tonight's NHL games: {names}."   # Eric, Dec 12: captions never name a pick (the cards do)
    if len(text) > 250:
        text = "The rest of tonight's NHL games, with one stat for each."
    text += "\n#NHL"
    post = dict(png=str(pngs[0].relative_to(ROOT)), text=text, text_bsky=text, alt=alts[0],
                more=[[str(x.relative_to(ROOT)), a] for x, a in zip(pngs[1:], alts[1:])])
    gid = roundup_id(day)
    thread = dict(game_id=gid, date=str(day), game="roundup", start_utc=str(R.start.iloc[0]) if len(R) else "", posts=[post],
                  built_utc=now.isoformat(), status="auto" if games_ else "needs_review",
                  needs_review=[] if games_ else ["no games for the roundup"],
                  facts=dict(games=[f"{F['away']}@{F['home']}" for F, _ in games_]))
    (folder / "thread.json").write_text(json.dumps(thread, indent=1, ensure_ascii=False) + "\n")
    keep = ROOT / f"graphics/nhl/previews/{day}"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / f"{gid}.json").write_text(json.dumps(thread, indent=1, ensure_ascii=False) + "\n")
    print(f"thread roundup: {len(games_)} games on {len(pngs)} cards, status {thread['status']}")
    return folder


def build(day, gid):
    import preview
    day = dt.date.fromisoformat(day)
    if int(gid) == roundup_id(day):
        return build_roundup(day)
    G = games(day).set_index("game_id")
    g = G.loc[int(gid)]
    C = config(day)
    start = g.start.tz_convert(ET)
    key = f"{g.away}@{g.home}"
    folder = ROOT / "out" / "preview" / f"{day}_{g.away}_at_{g.home}"
    folder.mkdir(parents=True, exist_ok=True)
    prev = (day - dt.timedelta(days=1)).isoformat()
    standings = f"data/standings_{prev}.csv"
    starters = {t: C["starters"][t] for t in (g.away, g.home) if C["starters"].get(t)} or None
    F = preview.build(g.away, g.home, str(day), standings, starters)
    F["game_id"] = int(gid)
    F["listing"] = dict(time=start.strftime("%-I:%M"), tv=C["listing"].get(key, {}).get("tv", ""),
                        stakes=C["listing"].get(key, {}).get("stakes", []), venue=g.venue)
    (folder / "facts.json").write_text(json.dumps(F, indent=1, default=str))
    print("facts", folder.name, f"{F['home']} {round(100 * F['sim']['model_home_win'])}%, final {F['sim'].get('pick_final', F['sim']['most_common'])}")
    hand = HERE / f"previews/{day}_{g.away}_at_{g.home}.thread.copy.json"   # copy Eric approved word for word wins
    approved = hand.exists() and bool(json.loads(hand.read_text()).get("copy_approved"))   # else the Copy Editor still runs
    if hand.exists() and not (folder / "copy.json").exists():
        (folder / "copy.json").write_text(hand.read_text())
    subprocess.run([sys.executable, str(HERE / "write_thread.py"), str(folder)], check=False)
    if not (folder / "copy.json").exists():
        sys.exit("no copy written: nothing to post")
    r = subprocess.run([sys.executable, "-m", "visual.phone.nhl_preview_xg", str(folder), "--inventory"], cwd=ROOT)
    if r.returncode:
        sys.exit(f"render failed for {folder.name}")
    cp = json.loads((folder / "copy.json").read_text())
    n = 4
    inv = {f.stem.split("_", 1)[1]: f for f in (folder / "inventory").glob("[0-9][0-9]_*.png")}
    tags = " ".join(x for x in (cp.get("hashtags", ""), "#NHL") if x)
    posts = []
    pairs = [(k, p) for (k,), p in list(zip(cp["x_thread"], cp["posts"]))[:n] if k in inv]   # one card per post
    for i, (k, p) in enumerate(pairs, 1):
        mark = f"\U0001F9F5 {i}/{len(pairs)}"   # Eric, Dec 12: every threaded post carries the thread emoji and its number
        posts.append(dict(png=str(inv[k].relative_to(ROOT)), text=f"{mark}\n{p['text']}\n{tags}",
                          text_bsky=f"{mark}\n{p['text_bsky']}\n{tags}", alt=p["alt"]))
    if len(posts) != n:
        cp.setdefault("needs_review", []).append(f"{len(posts)} cards rendered for {n} posts")
    thread = dict(game_id=int(gid), date=str(day), game=key, start_utc=str(g.start), posts=posts,
                  built_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  **({"copy_approved": f"Eric, {day}"} if approved else {}),
                  status="auto" if not cp.get("needs_review") else "needs_review", needs_review=cp.get("needs_review", []),
                  facts=dict(pick=f"{F['home'] if F['sim']['model_home_win'] >= .5 else F['away']} "
                                  f"{round(100 * max(F['sim']['model_home_win'], 1 - F['sim']['model_home_win']))}%",
                             final=F["sim"].get("pick_final", F["sim"]["most_common"]), model=F["sim"]["model"]))
    (folder / "thread.json").write_text(json.dumps(thread, indent=1, ensure_ascii=False) + "\n")
    keep = ROOT / f"graphics/nhl/previews/{day}"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / f"{gid}.json").write_text(json.dumps({**thread, "copy": cp}, indent=1, ensure_ascii=False) + "\n")
    print(f"thread {key}: {len(posts)} posts, status {thread['status']}" + (f" ({'; '.join(thread['needs_review'])})" if thread["needs_review"] else ""))
    return folder


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("due"); d.add_argument("--now")
    b = sub.add_parser("build"); b.add_argument("date"); b.add_argument("game_id")
    a = ap.parse_args(argv)
    if a.cmd == "due":
        now = dt.datetime.fromisoformat(a.now) if a.now else None
        print(due(now) or "")
    else:
        build(a.date, a.game_id)


if __name__ == "__main__":
    main()
