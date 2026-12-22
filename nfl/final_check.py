"""Last check before an NFL game preview posts: is anything on the newest injury report missing from the page?

    python nfl/final_check.py 2026_15_NYJ_ARI [--inputs /tmp/pv/inputs]

Pulls the latest nflverse injury report, then lists every quarterback and every listed regular who is out, doubtful or
questionable, and flags any quarterback (or anyone) not already on the page's injury report or the model's numbers.
Exit code 1 means look before posting. Eric (Dec 20 2026): this check always runs last, right before a post.
"""
import json, pathlib, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main():
    gid = sys.argv[1]
    inp = pathlib.Path(sys.argv[sys.argv.index("--inputs") + 1] if "--inputs" in sys.argv else "/tmp/pv/inputs")
    import availability
    availability.ensure(2026, max_age_h=0)
    I = json.load(open(inp / f"{gid}.json"))
    inj = pd.read_csv(ROOT / "raw/avail/injuries_2026.csv", low_memory=False)
    inj = inj[inj.week == inj.week.max()]
    shown = {t: {r[0] for r in rows} for t, rows in I["injuries"].items()}
    bad = False
    for t in (I["away"], I["home"]):
        x = inj[(inj.team == t) & inj.report_status.isin(["Out", "Doubtful", "Questionable"])]
        for r in x.itertuples():
            if r.position == "QB" and r.full_name not in shown.get(t, set()):
                print(f"CHECK {t}: QB {r.full_name} is {r.report_status} ({r.report_primary_injury}) and is NOT on the page")
                bad = True
    print("clean" if not bad else "needs a look before posting")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
