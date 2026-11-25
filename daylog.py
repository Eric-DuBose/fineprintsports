"""Daily schedule log: one markdown entry per day with last night's results, the 3-2-1 picture,
and tonight's full slate with every storyline from the preview graphic.

Usage: python3 daylog.py YYYY-MM-DD [path/to/tonight_config.py]
  Reads data/games_<D-1>.csv, out/nhl_321_<D>.json (or rebuilds from data/standings_<D-1>.csv),
  and the tonight config module (defaults to tonight.py). Writes logs/<D>.md and rebuilds logs/README.md (index).
"""
import csv, datetime as dt, html, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build

ROOT = pathlib.Path(__file__).parent
LOGS = ROOT / "logs"
NAMES = {t["team"]: t["name"] for t in build.load_csv(sorted(ROOT.glob("data/standings_*.csv"))[-1])}


def strip(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def bold(s):
    s = re.sub(r"</?b>", "**", s or "")
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def load_cfg(path):
    """Load a tonight config (tonight.py or an archived copy in configs/) with ROOT pinned to the project."""
    src = pathlib.Path(path).read_text().replace(
        "ROOT = pathlib.Path(__file__).parent", f"ROOT = pathlib.Path({str(ROOT)!r})")
    m = type(sys)("cfg")
    m.__file__ = str(ROOT / "tonight.py")
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


def recap(d):
    prev = (dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat()
    lines = []
    gp = ROOT / f"data/games_{prev}.csv"
    if gp.exists():
        lines.append(f"### Last night ({prev})")
        for r in csv.DictReader(open(gp)):
            a, h, ag, hg = r["away"], r["home"], int(r["away_goals"]), int(r["home_goals"])
            w = a if ag > hg else h
            tag = "" if r["decision"] == "REG" else f" ({r['decision']})"
            lines.append(f"- {NAMES[a]} {ag}, {NAMES[h]} {hg}{tag} — **{NAMES[w]}**")
    else:
        lines.append(f"### Last night ({prev})\n- No games.")
    snap = ROOT / f"data/standings_{prev}.csv"
    if snap.exists():
        divs = build.compute(build.load_csv(snap))
        lines.append("\n### Standings snapshot")
        for div, ts in divs.items():
            ld = ts[0]
            lines.append(f"- **{div}:** {ld['name']} leads ({ld['pts']} pts, {ld['p321']} under 3-2-1)")
        flips = [t for ts in divs.values() for t in ts if t["in_off"] != t["in_321"]]
        if flips:
            lines.append("- **★ 3-2-1 flips:** " + "; ".join(
                f"{t['name']} {'in' if t['in_321'] else 'out'} under 3-2-1" for t in flips))
        else:
            lines.append("- **★ 3-2-1 flips:** none")
        moved = [t for ts in divs.values() for t in ts if t["move"]]
        if moved:
            lines.append("- **Biggest 3-2-1 movers:** " + ", ".join(
                f"{t['name']} {t['rank']}→{t['adj']}" for t in sorted(moved, key=lambda t: -abs(t["move"]))[:6]))
    return lines


def slate(cfg):
    games = list(cfg.GAMES)
    hero = getattr(cfg, "HERO", None)
    gotn = set(getattr(cfg, "GOTN", set()))
    if hero:
        a, h = hero[0], hero[1]
        games = [hero] + games
        gotn.add(f"{a}@{h}")
    games.sort(key=lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":"))))
    buzz = getattr(cfg, "BUZZ", {})
    out = [f"### Tonight — {len(games)} games · headline: “{strip(cfg.HEADLINE)}”"]
    stats = getattr(cfg, "STATS", None)
    if stats:
        out.append("")
        for n, t in stats:
            out.append(f"- **{n}** — {strip(t)}")
    scen = ROOT / f"data/scenarios/{getattr(cfg, '_DAY', '')}.json"
    if scen.exists():
        import gotn as gotn_mod
        rows = gotn_mod.main(str(cfg.__dict__["_PATH"]), str(scen), quiet=True)
        out.append("\n**Game of the Night score** (gotn.py; quality/marquee/stakes/cross-conf/closeness/narrative/TV):")
        for k, s_ in rows[:3]:
            a_, h_ = k.split("@")
            out.append(f"- {NAMES[a_]} at {NAMES[h_]}: **{s_['total']:.1f}** "
                       f"({s_['quality']:.0f}/{s_['marquee']:.0f}/{s_['stakes']:.0f}/{s_['crossconf']:.0f}/{s_['closeness']:.0f}/{s_['narrative']:.0f}/{s_['showcase']:.0f})")
    out.append("\n| Time ET | Matchup | TV | Win % (away–home) | Tag |\n|---|---|---|---|---|")
    for g in games:
        a, h, tm, tv, hp = g[0], g[1], g[2], g[3], g[4]
        key = f"{a}@{h}"
        tag = buzz.get(key, "")
        if key in gotn:
            tag = f"**Game of the Night** · {tag}" if tag else "**Game of the Night**"
        wp = f"{100 - hp:.0f}–{hp:.0f}" if hp is not None else "no line"
        out.append(f"| {tm} | {NAMES[a]} at {NAMES[h]} | {tv} | {wp} | {tag} |")
    for g in games:
        a, h, tm = g[0], g[1], g[2]
        ifs, watch, note, star = g[5], g[6], g[7], g[8]
        ifs = ifs if isinstance(ifs, list) else [ifs]
        out.append(f"\n**{NAMES[a]} at {NAMES[h]}** · {tm} ET")
        for x in ifs:
            out.append(f"- {bold(x)}")
        if watch:
            out.append(f"- {bold(watch)}")
        if note:
            out.append(f"- {bold(note)}")
        if star:
            out.append(f"- ★ 3-2-1: {strip(star)}")
    return out


def main(d, cfg_path=None):
    LOGS.mkdir(exist_ok=True)
    day = dt.date.fromisoformat(d)
    lines = [f"# {day:%A, %B} {day.day}, {day.year}", ""]
    lines += recap(d)
    lines.append("")
    if cfg_path:
        cfg = load_cfg(cfg_path)
        cfg._DAY, cfg._PATH = d, pathlib.Path(cfg_path)
        lines += slate(cfg)
    else:
        lines.append("### Tonight\n- No games scheduled.")
    pngs = [p for p in (f"graphics/standings/nhl_321_{d}.png", f"graphics/tonight/tonight_{d}.png") if (ROOT / p).exists()]
    if pngs:
        lines.append("\n### Graphics\n" + "\n".join(f"- [{pathlib.Path(p).name}](../{p})" for p in pngs))
    (LOGS / f"{d}.md").write_text("\n".join(lines) + "\n")
    days = sorted((p.stem for p in LOGS.glob("20*.md")), reverse=True)
    (LOGS / "README.md").write_text("# Daily schedule log\n\n" + "\n".join(f"- [{x}]({x}.md)" for x in days) + "\n")
    print("wrote", LOGS / f"{d}.md")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
