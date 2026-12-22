"""NHL game previews on X and Bluesky: one post per game with four phone cards, built just before it posts.

    python3 nhl/game/preview_thread.py due [--now ISO]        what to post now: "<id>[,<id>...] <date>", or nothing
    python3 nhl/game/preview_thread.py build DATE GAME_ID     facts -> copy (Claude) -> cards -> thread.json

What (Eric, Dec 22 2026): one post, four cards in his order: the pick, little things, where they rank, the goalies
(visual/phone/nhl_preview_cards.py). Bluesky gets a preview of every game. X gets up to 5 featured games: any Lightning
or Wild game, then the NHL desk's ranking (Game of the Night, then most combined standings points), plus one roundup post
(visual/phone/nhl_roundup.py, up to 4 images) for the rest of the slate. Both teams' slogan hashtags and #NHL.
When: each game posts once, from 3 hours to 10 minutes before puck drop, earliest start first. The workflow runs every
15 minutes and takes as many games per run as it needs to finish before puck drop (up to 4), so a big slate spreads out.
Images are built in the job and not committed; the copy is kept in graphics/nhl/previews/<date>/.
A game that fails to build or whose copy fails its checks turns the run red and is tried again 25 minutes later; the
other games in the run still post.
"""
import argparse, ast, datetime as dt, json, pathlib, subprocess, sys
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


ALWAYS_FULL = {"TBL", "MIN"}   # Eric: Lightning and Wild games always get their own X post
N_FULL = 5                     # games a night with their own X post, Lightning and Wild included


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
    """Game ids that get their own X post tonight (the rest go in the roundup)."""
    G = games(day) if G is None else G
    must = [int(g) for g, a, h in zip(G.game_id, G.away, G.home) if {a, h} & ALWAYS_FULL]
    rest = [g for g in ranked(day, G, C) if g not in must]
    return set(must + rest[:max(0, N_FULL - len(must))])


RETRY_MIN = 25                 # a build that hasn't posted by then is tried again
MAX_RUN = 4                    # most previews one run builds


def platforms(gid, own):
    """Eric, Dec 22: "Bluesky gets em all. X gets the highlights": featured games on both, every other game on Bluesky."""
    return ["x"] if len(str(gid)) == 8 else ["x", "bluesky"] if gid in own else ["bluesky"]


def taken(gid, day, now, where=("x", "bluesky")):
    """Posted everywhere it goes, or tried in the last 25 minutes (its post job may still be waiting its turn).
    When one platform posted and the other failed, that job has finished, so the game is due again right away."""
    m, posted_at = ROOT / f"graphics/posted/nhl-preview-{gid}.json", None
    if m.exists():
        d = json.loads(m.read_text())
        if all(d.get(f"{p}_done") for p in where):
            return True
        posted_at = d.get("updated_at")
    c = ROOT / f"graphics/nhl/previews/{day}/{gid}.json"
    built = json.loads(c.read_text()).get("built_utc") if c.exists() else None
    if not built or (posted_at and posted_at > built):
        return False
    return (now - dt.datetime.fromisoformat(built)).total_seconds() < RETRY_MIN * 60


def batch(minutes):
    """How many of the waiting previews to build now. minutes: each one's time to puck drop, in posting order. Assumes
    every second 15-minute run may be missed or late, so the last one still goes out in time."""
    need = [-(-i // max(1, int((m - CLOSE_MIN) // 30))) for i, m in enumerate(minutes, 1)]
    return min(MAX_RUN, max(need, default=0))


def due(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    day = now.astimezone(ET).date()
    G = games(day)
    if G.empty:
        return None
    own = full_games(day, G)   # decided on the whole slate, before the time window
    todo = []
    for g in G.itertuples():
        mins = (g.start - now).total_seconds() / 60
        if getattr(g, "state", "FUT") in ("FUT", "PRE") and CLOSE_MIN <= mins <= OPEN_MIN \
                and not taken(g.game_id, day, now, platforms(g.game_id, own)):
            todo.append((g.start, 0 if g.game_id in own else 2, int(g.game_id), mins))
    R = roundup_games(day, now, own)
    if not R.empty and not taken(roundup_id(day), day, now, ("x",)):
        mins = (R.start.iloc[0] - now).total_seconds() / 60
        if mins <= OPEN_MIN:
            todo.append((R.start.iloc[0], 1, roundup_id(day), mins))
    todo.sort()   # earliest start first; at the same start: featured games, the roundup, everyone else
    pick = todo[:batch([t[3] for t in todo])]
    return f"{','.join(str(t[2]) for t in pick)} {day}" if pick else None


def roundup_id(day):
    return int(f"{day:%Y%m%d}")   # 8 digits: never a real game id


def roundup_games(day, now, own=None):
    """Tonight's games without their own X post that haven't started (10+ minutes out), in start order."""
    G = games(day)
    own = full_games(day, G) if own is None else own
    G = G[~G.game_id.isin(own) & ((G.start - now).dt.total_seconds() / 60 >= CLOSE_MIN)]
    return G.sort_values(["start", "game_id"])


def build_roundup(day):
    """One X post, up to 4 cards (visual/phone/nhl_roundup.py), for every game without its own X post."""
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
    thread = dict(game_id=gid, date=str(day), game="roundup", platforms=["x"], start_utc=str(R.start.iloc[0]) if len(R) else "", posts=[post],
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
    slate = games(day)
    G = slate.set_index("game_id")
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
    print("facts", folder.name, f"{F['home']} {round(100 * F['sim']['model_home_win'])}%, final {F['sim']['most_common']}")
    hand = HERE / f"previews/{day}_{g.away}_at_{g.home}.thread.copy.json"   # copy Eric approved word for word wins
    approved = hand.exists() and bool(json.loads(hand.read_text()).get("copy_approved"))   # else the Copy Editor still runs
    if hand.exists() and not (folder / "copy.json").exists():
        (folder / "copy.json").write_text(hand.read_text())
    record = ROOT / f"graphics/nhl/previews/{day}/{gid}.json"
    if not (folder / "copy.json").exists() and (ROOT / f"graphics/posted/nhl-preview-{gid}.json").exists() and record.exists():
        old = json.loads(record.read_text())   # one platform already posted these words: the other gets the same ones
        if old.get("status") == "auto" and "post" in old.get("copy", {}):
            (folder / "copy.json").write_text(json.dumps(old["copy"], ensure_ascii=False))
    subprocess.run([sys.executable, str(HERE / "write_thread.py"), str(folder)], check=False)
    if not (folder / "copy.json").exists():
        sys.exit("no copy written: nothing to post")
    cp = json.loads((folder / "copy.json").read_text())
    sys.path.insert(0, str(ROOT))
    from visual.phone import nhl_preview_cards
    from visual.phone.nhl_preview_xg import render_fit
    imgs = [(str(render_fit(page, folder / "cards" / k).relative_to(ROOT)), alt) for k, page, alt in nhl_preview_cards.cards(folder, cp)]
    tags = " ".join(x for x in (cp.get("hashtags", ""), "#NHL") if x)
    text, bsky = (f"{cp['post'][k]}\n{tags}" for k in ("text", "text_bsky"))
    posts = [dict(png=imgs[0][0], alt=imgs[0][1], text=text, text_bsky=bsky, more=[list(i) for i in imgs[1:]])]
    thread = dict(game_id=int(gid), date=str(day), game=key, platforms=platforms(int(gid), full_games(day, slate, C)), start_utc=str(g.start), posts=posts,
                  built_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  **({"copy_approved": f"Eric, {day}"} if approved else {}),
                  status="auto" if not cp.get("needs_review") else "needs_review", needs_review=cp.get("needs_review", []),
                  facts=dict(pick=f"{F['home'] if F['sim']['model_home_win'] >= .5 else F['away']} "
                                  f"{round(100 * max(F['sim']['model_home_win'], 1 - F['sim']['model_home_win']))}%",
                             final=F["sim"]["most_common"], model=F["sim"]["model"]))
    (folder / "thread.json").write_text(json.dumps(thread, indent=1, ensure_ascii=False) + "\n")
    keep = ROOT / f"graphics/nhl/previews/{day}"
    keep.mkdir(parents=True, exist_ok=True)
    (keep / f"{gid}.json").write_text(json.dumps({**thread, "copy": cp}, indent=1, ensure_ascii=False) + "\n")
    print(f"thread {key}: {len(imgs)} cards, {' and '.join(thread['platforms'])}, status {thread['status']}" + (f" ({'; '.join(thread['needs_review'])})" if thread["needs_review"] else ""))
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
        return
    try:
        build(a.date, a.game_id)
    except (Exception, SystemExit) as e:   # leave a record, so this game waits its 25 minutes instead of holding up the others
        keep = ROOT / f"graphics/nhl/previews/{a.date}/{a.game_id}.json"
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_text(json.dumps(dict(game_id=int(a.game_id), date=a.date, status="failed", error=str(e)[:500],
                                        built_utc=dt.datetime.now(dt.timezone.utc).isoformat()), indent=1) + "\n")
        print(f"FAILED {a.game_id}: {str(e)[:300]}", flush=True)
        raise


if __name__ == "__main__":
    main()
