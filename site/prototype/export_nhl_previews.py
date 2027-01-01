"""NHL previews as of each game day (prototype): for date D, every input stops before D's first game.

    OMP_NUM_THREADS=2 python3 site/prototype/export_nhl_previews.py 2026-12-01 2026-12-14 OUT_DIR

Run after export_nhl_games.py (it leaves the pre-range FP-xG fit in nhl/game/data/xg_model.pkl). Per date: events are
cut to games before D, every cache is cleared, then nhl/game/preview.py builds each game (pregame v3 win chance, team
metrics with league ranks and last-10 trend, goalies, little things, head to head) with standings through D-1, and the
exact finals grid. Team metrics for all 32 teams as of D come from the same run.
"""
import json, pathlib, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nhl/game"))
import xg, pregame, pregame_v3, preview  # noqa: E402

d0, d1, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
(out / "previews").mkdir(parents=True, exist_ok=True); (out / "asof").mkdir(parents=True, exist_ok=True)
EV = xg.load()
G = pd.read_csv(ROOT / "nhl/game/data/games_20262027.csv")
CH = ROOT / "nhl/game/data/lineup_changes.json"            # skaters swapped by hand for a game (pregame_v3.lineup_changes)
CHANGED = json.loads(CH.read_text()) if CH.exists() else {}
r = lambda v, n=3: None if v is None else round(float(v), n)
for day in pd.date_range(d0, d1).strftime("%Y-%m-%d"):
    gd = G[G.date == day].sort_values("start_utc")
    if gd.empty: continue
    prev = (pd.Timestamp(day) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    first = int(gd.game_id.min())
    pregame._CACHE.clear(); preview._CTX.clear()
    if hasattr(pregame_v3, "_B"): pregame_v3._B.clear()
    pregame._CACHE["ev"] = EV[EV.game_id < first].copy()
    pairs = list(zip(gd.away, gd.home))
    teams = {}
    for a, h in pairs:
        try:
            F = preview.build(a, h, day, f"data/standings_{prev}.csv")
        except Exception as e:
            print(day, a, h, "FAILED", repr(e)[:200], flush=True); continue
        s = F["sim"]
        en = {int(k): {int(x): y for x, y in v.items()} for k, v in s["en_by_margin"].items()}
        EX = preview.finals_pmf(s["lam_home"], s["lam_away"], s["tie_infl"], en)
        F["grid"] = [[int(hh), int(aa), round(float(p), 5)] for (hh, aa), p in EX.items() if p >= 0.0005]
        gid = int(gd[(gd.away == a) & (gd.home == h)].game_id.iloc[0])
        F["game_id"] = gid; F["start_utc"] = gd[gd.game_id == gid].start_utc.iloc[0]; F["venue"] = gd[gd.game_id == gid].venue.iloc[0]
        up = {*CHANGED.get(str(gid), {}), *F.get("taken_out", {}), *F.get("off_roster", {})}   # by hand, or taken out by the injury report (pregame_v3.newly_out)
        if up: F["lineup_updated"] = sorted(up)
        F.pop("league", None)
        (out / "previews" / f"{gid}.json").write_text(json.dumps(F, separators=(",", ":"), default=str))
        for t in (a, h): teams[t] = dict(metrics=F["teams"][t]["metrics"], last10=F["teams"][t]["last10"], situations=F["teams"][t].get("situations"))
        print(day, a, "at", h, "ok", flush=True)
    (out / "asof" / f"{day}.json").write_text(json.dumps(teams, separators=(",", ":"), default=str))
print("done")
