"""Model 10 review: tonight scenarios (scenarios.py). Writes /tmp/nhl-review/scenarios.md.

Back-test: for every night with a games file (data/games_D.csv) and a standings snapshot before it, run scenarios.main
on the prior snapshot and that night's slate, then check that each team's actual next-morning division rank and
playoff status (build.compute on data/standings_D.csv) is inside the set scenarios.py said was possible for the
outcome that actually happened. Any miss is an error in a published IF line. Nights where one conference has more
than MAXG games are skipped for run time (4^n outcome combinations) and counted.
Also: ranks from scenarios.rank must equal build.compute on random records (the two files sort separately).
"""
import common as C  # first: sets OMP_NUM_THREADS before numpy/sklearn load
import csv, glob, pathlib, random, sys, time, os
import common as C
import build, scenarios

MAXG = int(os.environ.get("MAXG", "8"))
snaps = {pathlib.Path(p).stem.split("_")[1]: p for p in glob.glob(str(C.ROOT / "data/standings_*.csv"))}
games = {pathlib.Path(p).stem.split("_")[1]: p for p in glob.glob(str(C.ROOT / "data/games_*.csv"))}
nights = checked = miss = skipped = 0; misses = []; outcome_count = 0; t0 = time.time()
for d in sorted(games):
    prev = [s for s in snaps if s < d]
    if not prev or d not in snaps: continue
    base = snaps[max(prev)]
    g = list(csv.DictReader(open(games[d])))
    slate = [(r["away"], r["home"]) for r in g]
    div = {t["team"]: t["division"] for t in build.load_csv(base)}
    conf = lambda tm: "East" if div[tm] in ("Atlantic", "Metropolitan") else "West"
    n_conf = max(sum(1 for a, h in slate if c in (conf(a), conf(h))) for c in ("East", "West"))
    if n_conf > MAXG:
        skipped += 1; continue
    nights += 1
    rep = scenarios.main(base, slate)
    after = {t["team"]: t for ts in build.compute(build.load_csv(snaps[d])).values() for t in ts}
    for r in g:
        key = f"{r['away']}@{r['home']}"
        side = "away" if int(r["away_goals"]) > int(r["home_goals"]) else "home"
        dec = "REG" if r["decision"] == "REG" else "OT"          # shootouts are scored as OT in scenarios.py
        for tm in (r["away"], r["home"]):
            v = rep[key][tm][f"{side} {dec}"]
            act_rank, act_po = after[tm]["rank"], ("IN" if after[tm]["in_off"] else "OUT")
            ok_rank = act_rank in v["div_ranks"]
            po_set = {"OUT" if p == "OUT" else "IN" for p in v["playoff"]}
            ok_po = act_po in po_set
            checked += 1; outcome_count += 1
            if not (ok_rank and ok_po):
                miss += 1; misses.append(f"{d} {key} {tm} ({side} {dec}): actual rank {act_rank} {act_po}, predicted ranks {v['div_ranks']} {sorted(po_set)}")
    print(f"  {d}: {len(slate)} games ({n_conf} max per conference), {time.time() - t0:.0f}s", flush=True)

# rank consistency: scenarios.rank vs build.compute on perturbed real snapshots
random.seed(1); agree = tot = 0
base = build.load_csv(snaps[max(snaps)])
for _ in range(300):
    rows = []
    for t in base:
        t = dict(t); rw = random.randint(5, 20); otw = random.randint(0, 4); sow = random.randint(0, 3)
        l = random.randint(5, 15); otl_ = random.randint(0, 4); sol = random.randint(0, 3)
        t.update(rw=rw, ot_w=otw, so_w=sow, w=rw + otw + sow, l=l, ot_l=otl_, so_l=sol, otl=otl_ + sol)
        t["gp"] = t["w"] + t["l"] + t["otl"]; t["pts"] = 2 * t["w"] + t["otl"]
        t["p321"] = 3 * rw + 2 * (otw + sow) + otl_ + sol
        rows.append(t)
    teams = {t["team"]: t for t in rows}
    s_off, s_321 = scenarios.rank(teams, "pts"), scenarios.rank(teams, "321")
    b = {t["team"]: t for ts in build.compute([dict(t) for t in rows]).values() for t in ts}
    for tm in teams:
        tot += 1
        agree += (s_off[tm]["div_rank"] == b[tm]["rank"] and (s_off[tm]["playoff"] is not None) == b[tm]["in_off"]
                  and s_321[tm]["div_rank"] == b[tm]["adj"] and (s_321[tm]["playoff"] is not None) == b[tm]["in_321"])
out = ["# Tonight scenarios review", "",
       f"Back-test over {nights} nights (skipped {skipped} nights with more than {MAXG} games touching one conference, for run time).",
       f"Team-outcome checks: {checked}. Actual next-morning division rank and playoff status inside the predicted set: {checked - miss}; misses: {miss}.", ""]
out += [f"- {m}" for m in misses[:30]] + [""]
out += [f"scenarios.rank vs build.compute on 300 random standings tables (9,600 team-rows): {agree} of {tot} agree on division rank and playoff status in both tables.", ""]
C.write("scenarios.md", "\n".join(out))
