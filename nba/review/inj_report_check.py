"""How ESPN's morning injury report lines up with who played (the listing chances the report simulation in
inj_games.py draws from, and availability.Q_DTD).

  python nba/review/inj_report_check.py      -> printed tables and /tmp/nba-inj/report_check.csv

For every final on a date with a saved report (nba/data/injuries_<date>.json, saved by the card the morning of the
games), every rostered player (availability.prepared: a box-score row this season, latest team) with 10+ typical
minutes: his report status, whether he missed his team's previous game, and whether he sat.
"""
import json, pathlib, sys
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import models as M  # noqa: E402
import availability as AV  # noqa: E402

DATA = HERE.parent / "data"


def rows():
    out = []
    played = AV._played()
    for f in sorted(DATA.glob("injuries_*.json")):
        d = f.stem.split("_")[1]
        today = M.GAMES[M.GAMES.date_et == d]
        if today.empty:
            continue
        inj = json.loads(f.read_text())
        V, _ = AV.prepared(d)
        for g in today.itertuples():
            gid = str(g.game_id)
            if (gid, g.home) not in played:
                continue                                   # not final yet
            for T in (g.home, g.away):
                R = V[(V.team == T) & (V.mpg > 0)]
                rs = AV._report_status(T, R, inj)
                k = AV._streaks(T, d, R)
                for p in R.index:
                    out.append(dict(date=d, team=T, player=AV.names().get(p, p), mpg=round(float(R.mpg[p]), 1),
                                    status=rs.get(p, ("", ""))[0] or "none", missed_last=k[p] > 0,
                                    sat=p not in played.get((gid, T), set())))
    return pd.DataFrame(out)


if __name__ == "__main__":
    r = rows()
    r = r[r.mpg >= 10]
    print(len(r), "player-games,", r.groupby("date").team.nunique().sum(), "team-games on", sorted(r.date.unique()))
    st = r.status.map(lambda s: "Out" if s in ("Out", "Suspension") else "Day-To-Day" if s == "Day-To-Day" else "none")
    print(pd.crosstab([r.missed_last, r.sat], st))
    print(pd.crosstab(st, r.sat))
    print("listed but played:"); print(r[(st != "none") & ~r.sat][["date", "team", "player", "status"]].to_string())
    pathlib.Path("/tmp/nba-inj").mkdir(exist_ok=True)
    r.to_csv("/tmp/nba-inj/report_check.csv", index=False)
