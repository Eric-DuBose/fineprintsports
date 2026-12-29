"""Write graphics/captions/D.json: post text + alt text for the day's two graphics.

Usage: python3 captions.py D [configs/tonight_D.py]
  - standings caption comes from out/nhl_321_D.json (built by build.py)
  - tonight caption comes from the archived preview config (skipped when there are no games)
Each text is kept under 280 characters so the same words work on X and Bluesky.
Edit the JSON by hand afterwards if a day deserves a better line; the posting job reads it as-is.
"""
import datetime as dt, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).parent
LIMIT = 280
BRAND_TAG = "#FinePrintSports"
TAGS = f"{BRAND_TAG} #NHL"
# official team hashtags (2025-26 list; update if a team changes its tag)
TEAM_TAGS = {
    "Anaheim": "#FlyTogether", "Boston": "#NHLBruins", "Buffalo": "#Sabrehood", "Calgary": "#Flames",
    "Carolina": "#CarolinaCulture", "Chicago": "#Blackhawks", "Colorado": "#GoAvsGo", "Columbus": "#CBJ",
    "Dallas": "#TexasHockey", "Detroit": "#LGRW", "Edmonton": "#LetsGoOilers", "Florida": "#TimeToHunt",
    "Los Angeles": "#GoKingsGo", "Minnesota": "#MNWild", "Montreal": "#GoHabsGo", "Nashville": "#Smashville",
    "New Jersey": "#NJDevils", "Islanders": "#Isles", "Rangers": "#NYR", "Ottawa": "#GoSensGo",
    "Philadelphia": "#LetsGoFlyers", "Pittsburgh": "#LetsGoPens", "San Jose": "#TheFutureIsTeal",
    "Seattle": "#SeaKraken", "St. Louis": "#STLBlues", "Tampa Bay": "#GoBolts", "Toronto": "#LeafsForever",
    "Utah": "#TusksUp", "Vancouver": "#Canucks", "Vegas": "#VegasBorn", "Washington": "#ALLCAPS",
    "Winnipeg": "#GoJetsGo"}


# the short names a rewrite may use in place of the city ("the Flyers", "Caps"); case matters, and "Wild card" is not Minnesota
NICKNAMES = {
    "Anaheim": "Ducks", "Boston": "Bruins", "Buffalo": "Sabres", "Calgary": "Flames", "Carolina": "Hurricanes|Canes",
    "Chicago": "Blackhawks", "Colorado": "Avalanche|Avs", "Columbus": "Blue Jackets", "Dallas": "Stars", "Detroit": "Red Wings",
    "Edmonton": "Oilers", "Florida": "Panthers", "Los Angeles": "Kings", "Minnesota": "Wild(?![- ][Cc]ard)",
    "Montreal": "Canadiens|Habs", "Nashville": "Predators|Preds", "New Jersey": "Devils", "Ottawa": "Senators|Sens",
    "Philadelphia": "Flyers", "Pittsburgh": "Penguins|Pens", "San Jose": "Sharks", "Seattle": "Kraken", "St. Louis": "Blues",
    "Tampa Bay": "Lightning|Bolts", "Toronto": "Maple Leafs|Leafs", "Utah": "Mammoth", "Vancouver": "Canucks",
    "Vegas": "Golden Knights", "Washington": "Capitals|Caps", "Winnipeg": "Jets"}


def retag(text):
    """Make the team hashtags match the teams the caption names, in the order it names them. For captions the Copy Editor
    rewrote. A tag that would push the post over LIMIT is left off; #FinePrintSports, #NHL and other tags stay."""
    body, brand, tail = text.partition(BRAND_TAG)
    if not brand:
        return text
    found = []
    for team, tag in TEAM_TAGS.items():
        m = re.search(rf"\b(?:{re.escape(team)}|{NICKNAMES.get(team, re.escape(team))})\b", body)
        if m:
            found.append((m.start(), tag))
    ours = set(TEAM_TAGS.values())
    out = body + brand + re.sub(r"[ \t]*#\w+", lambda m: "" if m.group(0).strip() in ours else m.group(0), tail)
    for _, tag in sorted(found):
        if xlen(f"{out.rstrip()} {tag}") <= LIMIT:
            out = f"{out.rstrip()} {tag}"
    return out


def xlen(text):
    """Length as X counts it (the arrow and newspaper emoji count double)."""
    return len(text) + text.count("\u2b07")


def check(day):
    """Every caption: fits 280 on X, has #FinePrintSports #NHL, and tags every team it names (and no others)."""
    import re
    caps = json.load(open(ROOT / f"graphics/captions/{day}.json"))
    ok = True
    for k in ("standings", "tonight"):
        if k not in caps:
            continue
        t = caps[k]["text"]
        body = t.split(BRAND_TAG)[0]
        named = {n for n in TEAM_TAGS if re.search(rf"\b{re.escape(n)}\b", body)}
        have = set(re.findall(r"#\w+", t))
        want = {TEAM_TAGS[n] for n in named} | {BRAND_TAG, "#NHL"}
        probs = []
        if xlen(t) > LIMIT:
            probs.append(f"{xlen(t)} chars")
        if want - have:
            probs.append("missing " + " ".join(sorted(want - have)))
        if have - want:
            probs.append("extra " + " ".join(sorted(have - want)))
        sys.path.append(str(ROOT / "social"))
        import day_check   # the same check runs again right before the post: a sentence the day's tables don't confirm is cut
        probs += [f"would be cut, the tables don't confirm it: {s!r} ({why})" for s, _, why in day_check.lock(t, day_check.Day("nhl", day))[1]]
        print(f"{k}: {xlen(t)} chars, " + ("OK" if not probs else "PROBLEM: " + "; ".join(probs)))
        ok &= not probs
    sys.exit(0 if ok else 1)


def plain(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def fit(lines):
    """Join lines, dropping optional middle lines until the text fits LIMIT."""
    lines = [l for l in lines if l is not None]
    while len("\n\n".join(lines)) > LIMIT and len(lines) > 2:
        lines.pop(-2)
    text = "\n\n".join(lines)
    assert len(text) <= LIMIT, text
    return text


def nice(d):
    return f"{d:%b} {d.day}"


def listing(names):
    names = [f"the {n}" if n in ("Rangers", "Islanders") else n for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def standings(day):
    """Fallback caption (the morning run writes the real hook by hand or with Claude; see RUNBOOK.md section 4).
    Story: who's on top, then the 3-2-1 beat in plain words. Headline first so the Copy Editor can always fall back."""
    data = json.load(open(ROOT / f"out/nhl_321_{day}.json"))
    through = dt.date.fromisoformat(day) - dt.timedelta(days=1)
    teams = [t for ts in data.values() for t in ts]
    out_ = [t["name"] for t in teams if t["in_off"] and not t["in_321"]]
    in_ = [t["name"] for t in teams if t["in_321"] and not t["in_off"]]
    top = max(teams, key=lambda t: (t["pts"], -t["gp"]))
    plain = f"{top['name']} leads the NHL with {top['pts']} points."
    if in_ or out_:
        plain += (f" Count a regulation win as 3 points and {listing(in_)} would hold a playoff spot"
                  + (f" instead of {listing(out_)}." if out_ else "."))
    else:
        plain += " Count a regulation win as 3 points and the playoff picture stays the same."
    headline = f"NHL standings through {nice(through)}"
    named = [top["name"]] + in_ + out_
    tags = TAGS + " " + " ".join(dict.fromkeys(TEAM_TAGS[n] for n in named if n in TEAM_TAGS))
    text = fit([headline, plain, "Today's Fine Print ⬇️\n" + tags.strip()])
    flips = (["In under 3-2-1: " + ", ".join(in_)] if in_ else []) + (["Out under 3-2-1: " + ", ".join(out_)] if out_ else [])
    leaders = ", ".join(f"{ts[0]['name']} ({ts[0]['pts']} pts)" for ts in data.values())
    alt = (f"Newspaper-style table of NHL standings through {nice(through)}, {through.year}, in four division panels "
           f"(Atlantic, Metropolitan, Central, Pacific). Each row lists the team's record, regulation wins, points, "
           f"3-2-1 points (3 for a regulation win, 2 for an overtime or shootout win, 1 for an overtime or shootout "
           f"loss) and its rank under 3-2-1. Shaded rows are outside a playoff spot. Division leaders: {leaders}. ")
    if flips:
        alt += "A star marks teams whose playoff status would flip under 3-2-1. " + ". ".join(flips) + "."
    return {"text": text, "alt": alt[:1000], "headline": headline, "plain": plain}


def tonight(day, cfg_path):
    sys.path.insert(0, str(ROOT))
    import daylog
    cfg = daylog.load_cfg(ROOT / cfg_path)
    games = sorted(cfg.GAMES, key=lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":"))))
    teams = cfg.teams  # abbr -> team row (has "name")
    nm = lambda a: teams[a]["name"]
    g0 = next((g for g in games if f"{g[0]}@{g[1]}" in cfg.GOTN), None)
    n = len(games)
    d = dt.date.fromisoformat(day)
    headline = f"NHL tonight: {n} game{'s' if n != 1 else ''}, {d:%A} {nice(d)}"
    story = (f"Game of the Night: {nm(g0[0])} at {nm(g0[1])}, {g0[2]} ET on {g0[3]}." if g0 else
             f"First puck drop at {games[0][2]} ET.")
    named = [nm(g0[0]), nm(g0[1])] if g0 else []
    tags = TAGS + " " + " ".join(TEAM_TAGS[x] for x in named if x in TEAM_TAGS)
    text = fit([headline, story, "Tonight's Fine Print ⬇️\n" + tags.strip()])
    slate = "; ".join(f"{nm(g[0])} at {nm(g[1])} {g[2]} ET" + (" (Game of the Night)" if g is g0 else "")
                      for g in games)
    alt = (f"Preview card for {n} NHL game{'s' if n != 1 else ''} on {plain(cfg.DATE_LONG)}, in start-time order, "
           f"each with TV, pregame win probability and what each result does to the standings. {slate}.")
    # early slate (first puck drop before 5 PM ET): post the preview in the morning instead of 4:30 PM
    h, m = map(int, games[0][2].split(":"))
    early = ((h + 12) if h < 11 else h) < 17
    return {"text": text, "alt": alt[:1000], "early": early, "headline": headline, "plain": story}


def facts(day):
    """What the Copy Editor checks NHL standings/tonight captions against: last night's finals, every active streak of
    3+ and the day's log (logs/D.md, which has the standings snapshot, 3-2-1 flips and tonight's slate)."""
    import csv, glob
    names = {}
    snap = sorted(glob.glob(str(ROOT / "data/standings_*.csv")))
    if snap:
        names = {r["team"]: r["name"] for r in csv.DictReader(open(snap[-1]))}
    nm = lambda a: names.get(a, a)
    res = {}
    last = []
    for f in sorted(glob.glob(str(ROOT / "data/games_*.csv"))):
        if pathlib.Path(f).stem[6:] >= day:
            continue
        for g in csv.DictReader(open(f)):
            ag, hg = int(g["away_goals"]), int(g["home_goals"])
            w, l = (g["away"], g["home"]) if ag > hg else (g["home"], g["away"])
            res.setdefault(w, []).append("W"); res.setdefault(l, []).append("L")
            if g["date"] == str(dt.date.fromisoformat(day) - dt.timedelta(days=1)):
                dec = "" if g["decision"] == "REG" else f" ({g['decision']})"
                last.append(f"{nm(w)} {max(ag, hg)}, {nm(l)} {min(ag, hg)}{dec}")
    streaks = {}
    for t, r in res.items():
        n = len(r) - len("".join(r).rstrip(r[-1])) if r else 0
        if n >= 3:
            streaks[nm(t)] = f"{'won' if r[-1] == 'W' else 'lost'} {n} straight"
    out = {"last_night": last, "streaks_3_plus": streaks}
    # division place before and after last night, so "moved into 3rd" / "dropped to 4th" can be checked
    snaps = [s for s in snap if pathlib.Path(s).stem[10:] < day][-2:]
    if len(snaps) == 2:
        def places(path):
            rows, by_div = list(csv.DictReader(open(path))), {}
            for r in rows:   # snapshots list each division in standings order
                by_div.setdefault(r["division"], []).append(r["team"])
            return {t: (d, i + 1) for d, ts in by_div.items() for i, t in enumerate(ts)}
        before, after = places(snaps[0]), places(snaps[1])
        sfx = lambda n: {1: "st", 2: "nd", 3: "rd"}.get(n, "th")
        out["division_moves"] = {nm(t): f"{before[t][1]}{sfx(before[t][1])} to {p}{sfx(p)} in the {d}"
                                 for t, (d, p) in after.items() if t in before and before[t][1] != p}
        out["division_places_now"] = {nm(t): f"{p}{sfx(p)} in the {d}" for t, (d, p) in after.items()}
    log = ROOT / f"logs/{day}.md"
    if log.exists():
        out["daily_log"] = log.read_text()[:5000]
    return out


def main(day, cfg_path=None):
    out = {"date": day, "standings": standings(day)}
    if cfg_path:
        out["tonight"] = tonight(day, cfg_path)
    f = facts(day)
    for k in ("standings", "tonight"):
        if k in out:
            out[k]["facts"] = f
    p = ROOT / f"graphics/captions/{day}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    for k in ("standings", "tonight"):
        if k in out:
            print(f"--- {k} ({len(out[k]['text'])} chars)\n{out[k]['text']}\n")
    print("wrote", p)


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        check(sys.argv[2])
    else:
        main(*sys.argv[1:3])
