"""Game of the Night scorer: ranks tonight's games with one consistent, tunable formula.

Usage: python3 gotn.py [configs/tonight_D.py] [scenarios.json]   (defaults: tonight.py, out/scenarios.json)
Needs:  the config's SNAP standings, out/scenarios.json from scenarios.py for the same slate,
        and data/history/games.csv for streaks.
Prints every game's total and breakdown, best first. The top game is the default GOTN;
an override is allowed but should be noted in the log with a reason.

Components (max points; see GOTN.md for the reasoning):
  marquee     25  heavyweight matchup: league points-% rank of the weaker team (top 4 = full, 16th+ = 0)
  quality     20  how good both teams are: half average, half weaker team points %, .400 -> 0 to .800 -> full
  stakes      20  what tonight can change: playoff status, 1st place, division rank, for either team
  crossconf   10  East vs West: rare (each pair meets twice a year), scaled by the weaker team's quality
  closeness   10  pregame win prob near 50/50 (no win chance -> half credit, with a warning)
  narrative   10  3-2-1 flip possible (+4), hot or cold streaks (up to +3 per team)
  showcase     5  US national TV (anything but ESPN+)
"""
import csv, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build, daylog

ROOT = pathlib.Path(__file__).parent
W = dict(quality=20, marquee=25, stakes=20, crossconf=10, closeness=10, narrative=10, showcase=5)  # tune here (v2)
CONF = {"Atlantic": "E", "Metropolitan": "E", "Central": "W", "Pacific": "W"}


def clamp(x):
    return max(0.0, min(1.0, x))


def pct(t):
    return t["pts"] / (2 * t["gp"]) if t["gp"] else 0.5


def streaks(team, through):
    """(win streak, point streak, regulation-loss streak) going into tonight."""
    seq = []
    for g in csv.DictReader(open(ROOT / "data/history/games.csv")):
        if g["date"] > through or team not in (g["away"], g["home"]):
            continue
        me, op = (int(g["away_goals"]), int(g["home_goals"])) if g["away"] == team else (int(g["home_goals"]), int(g["away_goals"]))
        seq.append("W" if me > op else ("L" if g["decision"] == "REG" else "O"))
    def run(ok):
        n = 0
        for r in reversed(seq):
            if not ok(r):
                break
            n += 1
        return n
    return run(lambda r: r == "W"), run(lambda r: r != "L"), run(lambda r: r == "L")


def stakes(outs):
    """0-1 for one team from its scenarios.json entry: can its playoff status / 1st place / rank change tonight?"""
    now = next(iter(outs.values()))["now"]
    plays = {p for v in outs.values() for p in v["playoff"]}
    ranks = {r for v in outs.values() for r in v["div_ranks"]}
    s = 0.0
    if (now["playoff"] == "OUT") != ("OUT" in plays) or len({p == "OUT" for p in plays}) > 1:
        s += 0.6                                   # in/out of a playoff spot is on the line
    if 1 in ranks and len(ranks) > 1:
        s += 0.3                                   # 1st in the division is on the line
    s += 0.1 * clamp((max(ranks) - min(ranks)) / 2)  # any other movement
    return clamp(s)


LRANK = {}


def score(g, teams, scen, through):
    a, h, tm, tv, hp, *_rest = g
    star = g[8]
    A, H = teams[a], teams[h]
    qa, qh = pct(A), pct(H)
    out = {}
    # quality leans on the weaker team, so a mismatch can't ride one great team
    out["quality"] = W["quality"] * clamp((0.5 * (qa + qh) / 2 + 0.5 * min(qa, qh) - 0.40) / 0.40)
    # marquee: both teams among the league's elite (by points %), judged by the lower-ranked one
    worst = max(LRANK[a], LRANK[h])
    out["marquee"] = W["marquee"] * clamp((16 - worst) / 12)  # worse team top-4 = full, 16th or lower = 0
    sa = stakes(scen[f"{a}@{h}"][a]) if a in scen.get(f"{a}@{h}", {}) else 0
    sh = stakes(scen[f"{a}@{h}"][h]) if h in scen.get(f"{a}@{h}", {}) else 0
    out["stakes"] = W["stakes"] * clamp(max(sa, sh) * 0.75 + min(sa, sh) * 0.5)
    cross = CONF[A["division"]] != CONF[H["division"]]
    out["crossconf"] = W["crossconf"] * clamp((min(qa, qh) - 0.45) / 0.25) if cross else 0
    out["closeness"] = W["closeness"] * (0.5 if hp is None else clamp(1 - abs(hp - 50) / 25))
    nar = 4 if star else 0
    for t in (a, h):
        ws, ps, ls = streaks(t, through)
        nar += min(3, max(ws - 2, ps - 4, ls - 3, 0))
    out["narrative"] = min(W["narrative"], nar)
    out["showcase"] = W["showcase"] if tv and "ESPN+" not in tv else 0
    out["total"] = sum(out.values())
    return out


def main(cfg_path="tonight.py", scen_path="out/scenarios.json", quiet=False):
    cfg = daylog.load_cfg(ROOT / cfg_path)
    teams = {t["team"]: t for t in build.load_csv(ROOT / cfg.SNAP)}
    LRANK.clear()
    # league rank by points %; ties by points, then the NHL tiebreakers, then name (never by file order)
    LRANK.update({t: i + 1 for i, t in enumerate(sorted(teams, key=lambda t: (-pct(teams[t]),) + build.official_key(teams[t]) + (t,)))})
    scen = json.load(open(ROOT / scen_path))
    through = pathlib.Path(cfg.SNAP).stem.split("_")[-1]
    games = list(cfg.GAMES) + ([cfg.HERO] if getattr(cfg, "HERO", None) else [])
    missing = [f"{g[0]}@{g[1]}" for g in games if f"{g[0]}@{g[1]}" not in scen]
    if missing:
        sys.exit(f"out/scenarios.json does not cover {missing}: rerun scenarios.py for this slate")
    no_chance = [f"{g[0]}@{g[1]}" for g in games if g[4] is None]
    if no_chance:
        print(f"WARNING: no Fine Print win chance for {', '.join(no_chance)}; closeness gets half credit there "
              f"({W['closeness'] / 2:.0f} of {W['closeness']}). Note this in the log if the pick stands.", file=sys.stderr)
    rows = sorted(((f"{g[0]}@{g[1]}", score(g, teams, scen, through)) for g in games), key=lambda r: -r[1]["total"])
    if quiet:
        return rows
    keys = list(W)
    print(f"{'game':9s} {'total':>6s} " + " ".join(f"{k[:9]:>9s}" for k in keys))
    for k, s in rows:
        print(f"{k:9s} {s['total']:6.1f} " + " ".join(f"{s[c]:9.1f}" for c in keys))
    print(f"\nGame of the Night: {rows[0][0]}" + (f"  (next: {rows[1][0]}, {rows[0][1]['total'] - rows[1][1]['total']:.1f} behind)" if len(rows) > 1 else ""))
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:3])
