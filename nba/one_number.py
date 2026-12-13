"""One number per game: the season simulation, the tonight card and the recap must print the same home win chance.

  python nba/one_number.py --date 2026-12-12      # after standings.py and tonight.py in nba-daily

Reads what the morning season sim used (nba/data/sim_<date>.json, written by standings.py: the injury report file it
read and its per-game chances for the date) and recomputes the card's number for every game on the slate with
predict.pregame (the recap's call, equal to the card's), from the injury report on disk now. Exit 1, with the games
that differ, when the sim read a different report than the card (Model Reviewer finding F1, Dec 12 2026: the sim ran
at 6:30 AM before the card fetched the report) or any chance differs. Neutral-site NBA Cup games are left out: the sim
does not model them (they do not count in the standings). With models.AVAILABILITY off the check only compares chances.

Exit codes (Model Reviewer C1, Dec 12 2026): 0 one number per game, or a slate game the sim did not model (missing from
schedule.csv: a postponement, ESPN's schedule and scoreboard out of step, a Cup reslot), which is a ::warning:: naming
the games and never a failure; 1 a real mismatch (the sim read a different report, or a chance differs); 2 the check
itself crashed. On 1 or 2 nba-daily re-runs the projection once, and on a second failure holds only the tonight card:
the standings and the day's data still commit.
"""
import argparse, csv, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import models as M  # noqa: E402
import predict as P  # noqa: E402
import season_sim as SS  # noqa: E402
import cup  # noqa: E402
from teams import ESPN_ABBR  # noqa: E402

TOL = 1e-9


def check(date):
    f = ROOT / "data" / f"sim_{date}.json"
    if not f.exists():
        return False, [f"no {f.name}: standings.py did not run for {date}"]
    sim = json.loads(f.read_text())
    msgs, ok, missing = [], True, []
    now = SS.report_info(date)
    if M.AVAILABILITY and sim.get("report") is not None:
        if sim["report"].get("sha1") != now["sha1"]:
            ok = False
            msgs.append(f"injury report differs: the sim read {sim['report'].get('file') or 'none'} "
                        f"({sim['report'].get('entries', 0)} entries), the card reads {now['file'] or 'none'} "
                        f"({now['entries']} entries)")
        elif not now["file"]:
            msgs.append(f"::warning::no injury report for {date}: the sim, the card and the recap all use missed-game "
                        "streaks only")
    to_espn = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}
    ps = {(h, a): p for h, a, p in sim.get("games", [])}
    slate = ROOT / "data" / f"slate_{date}.csv"
    n = 0
    for g in (csv.DictReader(open(slate)) if slate.exists() else []):
        h, a = g["home"], g["away"]
        eh, ea = to_espn.get(h, h), to_espn.get(a, a)
        if cup.neutral(date, eh, ea):
            continue
        if (h, a) not in ps:
            missing.append(f"{a} at {h}"); continue          # a schedule gap, not an injury mismatch: warn only
        card = P.pregame(eh, ea, date)["p_home"]
        d = abs(card - ps[(h, a)])
        n += 1
        if d > TOL:
            ok = False
            msgs.append(f"{a} at {h}: sim {ps[(h, a)]:.4f}, card and recap {card:.4f}")
    if missing:
        msgs.append(f"::warning::NBA {date}: {len(missing)} slate game(s) not in the season sim ({', '.join(missing)}); "
                    "missing from nba/data/schedule.csv (postponed, ESPN's schedule out of step, or a Cup reslot). The "
                    "card posts; the projection leaves the game out until the schedule has it")
    msgs.append(f"{n} games compared; {'one number per game' if ok else 'MISMATCH'}")
    return ok, msgs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    try:
        ok, msgs = check(a.date)
    except Exception as e:  # noqa: BLE001  (a crash here must not read as an injury-report mismatch)
        import traceback
        traceback.print_exc()
        print(f"one-number check crashed: {type(e).__name__}: {e}")
        sys.exit(2)
    print("\n".join(msgs))
    sys.exit(0 if ok else 1)
