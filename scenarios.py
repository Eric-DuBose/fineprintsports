"""Exhaustive tonight-scenarios: every REG/OT result of every game that touches a conference.

For each game and each winner, reports what is GUARANTEED for both teams (official standings and 3-2-1),
what is merely POSSIBLE, and which other games are PIVOTAL (their result changes the outcome).
Usage: python scenarios.py data/standings_YYYY-MM-DD.csv AWAY@HOME AWAY@HOME ...
"""
import sys, csv, itertools, json, pathlib
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build

CONF = {"East": ("Atlantic", "Metropolitan"), "West": ("Central", "Pacific")}
OUTCOMES = [("A", "REG"), ("A", "OT"), ("H", "OT"), ("H", "REG")]


def rank(teams, metric):
    key = build.official_key if metric == "pts" else build.key_321   # same tiebreakers as the standings graphic
    res = {}
    for conf, divs in CONF.items():
        pool = []
        for d in divs:
            ts = sorted([t for t in teams.values() if t["division"] == d], key=key)
            for i, t in enumerate(ts, 1):
                res[t["team"]] = dict(div_rank=i, playoff="DIV" if i <= 3 else None)
            pool += ts[3:]
        for i, t in enumerate(sorted(pool, key=key)):
            if i < 2:
                res[t["team"]]["playoff"] = f"WC{i + 1}"
    return res


def run(base, results):
    teams = {t["team"]: dict(t) for t in base}
    for (a, h), (side, dec) in results:
        w, l = (teams[a], teams[h]) if side == "A" else (teams[h], teams[a])
        w["gp"] += 1; l["gp"] += 1; w["pts"] += 2; w["w"] += 1
        if dec != "REG": w["ot_w"] += 1   # "OT" here stands for overtime or shootout; the ROW key assumes overtime
        if dec == "REG":
            w["rw"] += 1; w["p321"] += 3
        else:
            w["p321"] += 2; l["pts"] += 1; l["p321"] += 1
    return rank(teams, "pts"), rank(teams, "321")


def main(snapshot, games):
    base = build.load_csv(snapshot)
    for t in base:
        t["p321"] = 3 * t["rw"] + 2 * (t["ot_w"] + t["so_w"]) + t["ot_l"] + t["so_l"]
    div_of = {t["team"]: t["division"] for t in base}
    conf_of = {t: c for t, d in div_of.items() for c, ds in CONF.items() if d in ds}
    off0, r0 = run(base, [])
    report = {}
    for conf in CONF:
        cg = [g for g in games if conf in (conf_of[g[0]], conf_of[g[1]])]
        # streaming aggregation (no per-combo storage, so 10+ game conferences fit in memory)
        agg = {}   # (gi, side, dec, team) -> dict(ranks=set, plays=set, n, flip, piv={j: {outcome_j: set}})
        for combo in itertools.product(OUTCOMES, repeat=len(cg)):
            res = list(zip(cg, combo))
            off, r321 = run(base, res)
            for gi, (g, (side, dec)) in enumerate(res):
                for team in g:
                    if conf_of[team] != conf:
                        continue
                    o, r = off[team], r321[team]
                    a = agg.get((gi, side, dec, team))
                    if a is None:
                        a = agg[(gi, side, dec, team)] = dict(ranks=set(), plays=set(), n=0, flip=0, piv={})
                    st = (o["div_rank"], o["playoff"] or "OUT")
                    a["ranks"].add(st[0]); a["plays"].add(st[1]); a["n"] += 1
                    a["flip"] += (o["playoff"] is None) != (r["playoff"] is None)
                    for j, cj in enumerate(combo):
                        if j != gi:
                            a["piv"].setdefault(j, {}).setdefault(cj, set()).add(st)
        for (gi, side, dec, team), a in agg.items():
            g = cg[gi]
            piv = [f"{cg[j][0]}@{cg[j][1]}" for j, by in sorted(a["piv"].items())
                   if len({frozenset(v) for v in by.values()}) > 1]
            report.setdefault(f"{g[0]}@{g[1]}", {}).setdefault(team, {})[f"{'away' if side == 'A' else 'home'} {dec}"] = dict(
                now=dict(div_rank=off0[team]["div_rank"], playoff=off0[team]["playoff"] or "OUT",
                         div_rank_321=r0[team]["div_rank"], playoff_321=r0[team]["playoff"] or "OUT"),
                div_ranks=sorted(a["ranks"]), playoff=sorted(a["plays"]), flip_share=round(a["flip"] / a["n"], 3), pivotal=piv)
    return report


if __name__ == "__main__":
    snap = sys.argv[1]
    games = [tuple(a.split("@")) for a in sys.argv[2:]]
    rep = main(snap, games)
    json.dump(rep, open(pathlib.Path(__file__).parent / "out/scenarios.json", "w"), indent=1)
    for g, teams in rep.items():
        print(f"\n=== {g}")
        for team, outs in teams.items():
            now = next(iter(outs.values()))["now"]
            print(f"  {team} now #{now['div_rank']} {now['playoff']} (3-2-1 #{now['div_rank_321']} {now['playoff_321']})")
            for o, v in outs.items():
                print(f"    {o:9s} rank {v['div_ranks']} {v['playoff']} flip {v['flip_share']} pivots {v['pivotal']}")
