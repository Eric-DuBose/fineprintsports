"""NBA season report card data for every team: seven graded subjects, lineups, on/off, and each player's season against last season.

    python3 nba/holiday/season.py          # -> out/nbaholiday/season.json (needs last season's player box scores, see LAST)

Grades are on a curve against the other 29 teams, the same method as the NHL cards (nhl/holiday/season.py): half the record, half the average of the
other six. The Cup final is left out, as in the standings. Possessions = FGA - OREB + TOV + 0.44 x FTA, averaged across the two teams.
On/off is the box score plus-minus per 48 minutes, in the games he played. Lineups are rebuilt in lineups.py and list only players still on the team.
"""
import collections, json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]; O = ROOT / "out/nbaholiday"; D = ROOT / "nba/data"
sys.path[:0] = [str(ROOT), str(ROOT / "nba")]
sys.path.insert(0, str(ROOT / "nba/holiday"))
import cup, lineups, teams as TM   # noqa: E402

LAST = O / "player_box_2026.csv"   # github.com/sportsdataverse/sportsdataverse-data, release espn_nba_player_boxscores
CUTS = [(1.6, "A+"), (1.15, "A"), (.8, "A-"), (.5, "B+"), (.2, "B"), (-.05, "B-"), (-.3, "C+"), (-.6, "C"), (-.9, "C-"), (-1.2, "D+"), (-1.6, "D"), (-99, "F")]
SUBJ = [("rec", "Record", 0), ("off", "Offense", 0), ("dfn", "Defense", 1), ("sq", "Shot quality", 0), ("efg", "Shooting", 0), ("tov", "Turnovers", 0), ("reb", "Rebounding", 0)]   # 1 = low is good
DIV = {"Atlantic": "BOS BKN NYK PHI TOR", "Central": "CHI CLE DET IND MIL", "Southeast": "ATL CHA MIA ORL WAS", "Northwest": "DEN MIN OKC POR UTA", "Pacific": "GSW LAC LAL PHX SAC", "Southwest": "DAL HOU MEM NOP SAS"}
SWAP = dict(CHA=("Sion James", "Grayson Allen"), POR=("Sidy Cissoko", "Ja Morant"), UTA=("Jaxson Hayes", "Jaren Jackson Jr."), IND=("Kelly Oubre Jr.", "Tyrese Haliburton"))   # starters when healthy whom games missed push out of the five (Dec 25 review)
letter = lambda z: next(g for c, g in CUTS if z >= c)
code = lambda s: TM.ESPN_ABBR.get(s, s)


def games():
    g = pd.read_csv(D / "games.csv"); g["game_id"] = g.game_id.astype(str); g = g[~g.game_id.isin(cup.CUP_FINAL_IDS)].copy()
    g["home"] = g.home.map(code); g["away"] = g.away.map(code)
    return g.sort_values(["date", "game_id"])


def shot_margin(g):
    """Expected margin (home) from the recap model's replays; games the daily cache doesn't have yet are computed here."""
    x = pd.read_csv(D / "xmargin.csv"); x = dict(zip(x.game_id.astype(str), x.xm)); miss = [i for i in g.game_id if i not in x]
    f = O / "xm_extra.json"; ex = json.loads(f.read_text()) if f.exists() else {}
    if [i for i in miss if i not in ex]:
        import models
        m = g.set_index("game_id")
        for i in miss:
            if i not in ex: e = {code(t): v for t, v in models.replay_points(i).items()}; ex[i] = [e[m.home[i]], e[m.away[i]]]
        f.write_text(json.dumps(ex))
    return x, ex


def per_team(g, xm):
    tb = pd.read_csv(D / "team_box.csv"); tb["game_id"] = tb.game_id.astype(str); tb["team"] = tb.team.map(code)
    for a, b, c in (("fgm", "fga", "fieldGoalsMade-fieldGoalsAttempted"), ("tpm", "tpa", "threePointFieldGoalsMade-threePointFieldGoalsAttempted"), ("ftm", "fta", "freeThrowsMade-freeThrowsAttempted")):
        tb[[a, b]] = tb[c].str.split("-", expand=True).astype(int)
    tb = tb.rename(columns={"offensiveRebounds": "orb", "defensiveRebounds": "drb", "totalTurnovers": "tov"})[["game_id", "team", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "tov"]]
    rows = [dict(game_id=r.game_id, date=r.date, team=t, opp=o, pts=a, pa=b, home=h, xm=s * xm[r.game_id]) for r in g.itertuples() for t, o, a, b, h, s in ((r.home, r.away, r.home_score, r.away_score, 1, 1), (r.away, r.home, r.away_score, r.home_score, 0, -1))]
    L = pd.DataFrame(rows).merge(tb, on=["game_id", "team"]).merge(tb.rename(columns={"team": "opp"}), on=["game_id", "opp"], suffixes=("", "_o"))
    p = lambda s: L["fga" + s] - L["orb" + s] + L["tov" + s] + .44 * L["fta" + s]; L["poss"] = (p("") + p("_o")) / 2; L["w"] = L.pts > L.pa
    assert len(L) == 2 * len(g); return L


calc = lambda d: dict(rec=100 * d.w.mean(), off=100 * d.pts.sum() / d.poss.sum(), dfn=100 * d.pa.sum() / d.poss.sum(), sq=d.xm.mean(), efg=100 * (d.fgm.sum() + .5 * d.tpm.sum()) / d.fga.sum(),
                      tov=(d.tov_o.sum() - d.tov.sum()) / len(d), reb=100 * (d.orb.sum() + d.drb.sum()) / (d.orb.sum() + d.drb.sum() + d.orb_o.sum() + d.drb_o.sum()))
more = lambda d: dict(efg_o=100 * (d.fgm_o.sum() + .5 * d.tpm_o.sum()) / d.fga_o.sum(), pace=d.poss.mean(), tovp=100 * d.tov.sum() / d.poss.sum(), tovf=100 * d.tov_o.sum() / d.poss.sum(), orb=100 * d.orb.sum() / (d.orb.sum() + d.drb_o.sum()),
                      drb=100 * d.drb.sum() / (d.drb.sum() + d.orb_o.sum()), ftr=100 * d.fta.sum() / d.fga.sum(), tpr=100 * d.tpa.sum() / d.fga.sum(), tp=100 * d.tpm.sum() / d.tpa.sum(), tp_o=100 * d.tpm_o.sum() / d.tpa_o.sum(), mar=(d.pts - d.pa).mean(), ftp=100 * d.ftm.sum() / d.fta.sum())
LOW = {"efg_o", "tovp", "tp_o"}


def fives(g, b):
    p = pd.read_csv(D / "plays.csv.gz", dtype={"game_id": str, "p1": str, "p2": str}, low_memory=False); p = p[p.game_id.isin(set(g.game_id))].copy()
    for c in ("p1", "p2"): p[c] = p[c].fillna("").str.replace(r"\.0$", "", regex=True)
    p["team"] = p.team.map(lambda s: code(s) if isinstance(s, str) else ""); p["type"] = p.type.fillna(""); p["pts"] = np.where(p.scoring.astype(str) == "True", pd.to_numeric(p.value, errors="coerce").fillna(0), 0)
    return lineups.build(p, b)


def box(g):
    b = pd.read_csv(D / "player_box.csv", dtype={"player_id": str, "game_id": str}, low_memory=False); b = b[b.game_id.isin(set(g.game_id))].copy(); b["team"] = b.team.map(code); b["date"] = b.game_id.map(dict(zip(g.game_id, g.date)))   # game ids are not in date order
    for c in ("MIN", "PTS", "REB", "AST", "TO", "STL", "BLK", "OREB", "DREB", "PF"): b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0)
    b["pm"] = pd.to_numeric(b["+/-"].astype(str).str.replace("+", ""), errors="coerce").fillna(0)
    for a, n in (("FG", "fg"), ("3PT", "tp"), ("FT", "ft")): b[[n + "m", n + "a"]] = b[a].fillna("0-0").str.split("-", expand=True).apply(pd.to_numeric, errors="coerce").fillna(0)
    return b


def line(d, tm=None):
    """One player's season line from game rows with MIN > 0."""
    s = d[["MIN", "PTS", "REB", "AST", "TO", "STL", "BLK", "fgm", "fga", "tpm", "tpa", "ftm", "fta"]].sum(); n = len(d); f = lambda a, b: round(100 * a / b + 1e-9, 1) if b else None
    return dict(gp=n, mpg=round(s.MIN / n + 1e-9, 1), pts=round(s.PTS / n + 1e-9, 1), reb=round(s.REB / n + 1e-9, 1), ast=round(s.AST / n + 1e-9, 1), to=round(s.TO / n + 1e-9, 1), stl=round(s.STL / n + 1e-9, 1), blk=round(s.BLK / n + 1e-9, 1), ts=f(s.PTS, 2 * (s.fga + .44 * s.fta)), efg=f(s.fgm + .5 * s.tpm, s.fga), tp=f(s.tpm, s.tpa), tpa=round(s.tpa / n + 1e-9, 1), tpm=round(s.tpm / n + 1e-9, 1), fga=round(s.fga / n + 1e-9, 1), fta=round(s.fta / n + 1e-9, 1), ftp=f(s.ftm, s.fta), tpatt=int(s.tpa), tot=int(s.PTS))


def starters(b, team_of):
    """The regular starting five of each team, everyone else's best scorers off the bench, and starters against bench: points a game and true shooting, NBA rank, last 10.

    Regular = started the largest share of the team's games since he joined, at least twice, still on the team. A traded player's points are his whole season, as in the rest of the article. Starter and bench points go by who started each game."""
    b = b.assign(st=b.starter.astype(str) == "True"); ts = lambda d: 100 * d.PTS.sum() / (2 * (d.fga.sum() + .44 * d.fta.sum())); T = {t: d.sort_values(["date", "game_id"]) for t, d in b.groupby("team")}; A, F = {}, {}
    for t, d in T.items():
        dates = d.drop_duplicates("game_id").set_index("game_id").date; last = set(dates.index[-10:]); c = {}
        for k, x in (("st", d[d.st]), ("bn", d[~d.st])):
            y = x[x.game_id.isin(last)]; c |= {k + "_pts": (x.PTS.sum() / len(dates), y.PTS.sum() / 10), k + "_ts": (ts(x), ts(y))}
        A[t] = c; ps = []
        for pid, e in d.groupby("player_id"):
            if team_of[pid] != t: continue
            came = e.date.min() if b[b.player_id == pid].team.nunique() > 1 else dates.min(); s, n = e[e.st], e[~e.st]
            ps.append(dict(n=e.name.iloc[-1], starts=len(s), of=int((dates >= came).sum()), bench=len(n), pts=line(b[b.player_id == pid])["pts"], ts=line(b[b.player_id == pid])["ts"], bpts=line(n)["pts"] if len(n) else 0, bts=line(n)["ts"] if len(n) else None))
        five = sorted((p for p in ps if p["starts"] > 1), key=lambda p: (-p["starts"] / p["of"], -p["starts"], -p["pts"]))[:5]; out, inn = SWAP.get(t, (0, 0)); five = [next(q for q in ps if q["n"] == inn) if p["n"] == out else p for p in five]; who = {p["n"] for p in five}
        F[t] = dict(five=sorted(five, key=lambda p: -p["pts"]), subs=sorted((p for p in ps if p["n"] not in who and p["bench"] >= 10), key=lambda p: -p["bpts"])[:2])
    for k in next(iter(A.values())):
        rank = pd.Series({t: A[t][k][0] for t in A}).rank(ascending=False, method="min")
        for t in A: F[t][k] = dict(v=float(A[t][k][0]), l10=float(A[t][k][1]), r=int(rank[t]))
    return F


def last_season():
    b = pd.read_csv(LAST, dtype={"athlete_id": str}, low_memory=False); b = b[(b.season_type == 2) & (b.minutes > 0) & ~b.team_abbreviation.isin(["STARS", "STRIPES", "WORLD"]) & (b.game_date != "2025-12-16")]   # no All-Star games, no Cup final
    b = b.rename(columns=dict(minutes="MIN", points="PTS", rebounds="REB", assists="AST", turnovers="TO", steals="STL", blocks="BLK", field_goals_made="fgm", field_goals_attempted="fga", three_point_field_goals_made="tpm", three_point_field_goals_attempted="tpa", free_throws_made="ftm", free_throws_attempted="fta"))
    return {i: dict(line(d), team="/".join(dict.fromkeys(d.sort_values("game_date").team_abbreviation.map(code)))) for i, d in b.groupby("athlete_id")}


def main():
    g = games(); x, ex = shot_margin(g); xm = {i: x[i] if i in x else ex[i][0] - ex[i][1] for i in g.game_id}; L = per_team(g, xm)
    st = pd.read_csv(sorted(D.glob("standings_*.csv"))[-1])
    Y = pd.DataFrame({t: calc(d) for t, d in L.groupby("team")}).T; X = pd.DataFrame({t: calc(d.tail(10)) for t, d in L.groupby("team")}).T; M = pd.DataFrame({t: more(d) for t, d in L.groupby("team")}).T
    Z = pd.DataFrame({k: (Y[k] - Y[k].mean()) / Y[k].std(ddof=0) * (-1 if low else 1) for k, _, low in SUBJ}); std = lambda s: (s - s.mean()) / s.std(ddof=0)
    ov = std(.5 * std(Z.rec) + .5 * std(Z.drop(columns="rec").mean(axis=1))); rk = lambda s, low: s.rank(ascending=bool(low), method="min").astype(int)
    net = Y.off - Y.dfn; b = box(g); b = b[b.MIN > 0]
    now = b.sort_values("date").drop_duplicates("player_id", keep="last").set_index("player_id"); team_of, name = now.team.to_dict(), now.name.to_dict(); old = last_season(); ST = starters(b, team_of)
    U = collections.defaultdict(lambda: np.zeros(2)); GT = {(r.team, r.game_id): (b[(b.game_id == r.game_id) & (b.team == r.team)].MIN.sum() / 5, r.pts - r.pa) for r in L.itertuples()}
    for _, t, u, mins, mar in fives(g, b):
        if len(u) == 5: U[t, u] += (mins, mar)
    wins = L.groupby("team").w.agg(["sum", "size"]); good = {t for t, r in wins.iterrows() if 2 * r["sum"] >= r["size"]}; per48 = lambda mins, mar: round(mar / mins * 48, 1) if mins else None
    inj = json.loads(sorted(D.glob("injuries_*.json"))[-1].read_text()); R = {}; wl = lambda s: f"{int(s.sum())}-{int((~s).sum())}"
    for t in Y.index:
        d = L[L.team == t]; dv = next(k for k, v in DIV.items() if t in v.split()); s = {k: dict(v=float(Y[k][t]), r=int(rk(Y[k], low)[t]), l10=float(X[k][t]), l10r=int(rk(X[k], low)[t]), g=letter(Z[k][t])) for k, _, low in SUBJ}
        w = d.w.tolist()[::-1]; n = next((i for i, z in enumerate(w) if z != w[0]), len(w)); ps = []
        for pid, e in b[b.team == t].groupby("player_id"):
            if team_of[pid] != t: continue
            on = np.array([e.MIN.sum(), e.pm.sum()]); off = sum(np.array(GT[t, i]) for i in e.game_id) - on   # official box plus-minus; off = the same games, player on the bench
            allb = b[b.player_id == pid]; miss = d[~d.game_id.isin(set(e.game_id))]
            ps.append(dict(id=pid, n=name[pid], **line(allb), l10=line(allb.sort_values("date").tail(10)), on=per48(*on), off=per48(*off), onmin=round(on[0]), offmin=round(off[0]), plus=int(on[1]), last=old.get(pid), w_with=wl(d[d.game_id.isin(set(e.game_id))].w), w_without=wl(miss.w) if len(miss) else None, moved=allb.team.nunique() > 1))
        un = sorted((dict(p=[name[p] for p in u], ids=list(u), min=round(v[0]), pm=int(v[1]), net48=per48(*v)) for (tt, u), v in U.items() if tt == t and all(team_of.get(p) == t for p in u)), key=lambda z: -z["min"])[:8]
        cl = d[(d.pts - d.pa).abs() <= 5]; vg = d[d.opp.isin(good)]
        R[t] = dict(name=TM.TEAMS[t][2], conf=TM.TEAMS[t][1], division=dv, w=int(d.w.sum()), l=int((~d.w).sum()), record=wl(d.w), home=wl(d[d.home == 1].w), road=wl(d[d.home == 0].w), l10=wl(d.tail(10).w), streak=("W" if w[0] else "L") + str(n), close=wl(cl.w), vsgood=wl(vg.w),
                    overall=letter(ov[t]), oz=round(float(ov[t]), 2), orank=int(rk(ov, 0)[t]), net=float(net[t]), netr=int(rk(net, 0)[t]), s=s, more={k: [round(float(M[k][t]), 1), int(rk(M[k], k in LOW)[t])] for k in M}, players=sorted(ps, key=lambda p: -p["pts"]), units=un, starters=ST[t], inj=[i for i in inj if code(i["team"]) == t], games=[[r.date[:10], r.opp, r.home, r.pts, r.pa] for r in d.tail(6).itertuples()])
    for c in ("East", "West"):
        for i, t in enumerate(sorted((t for t in R if R[t]["conf"] == c), key=lambda t: (-R[t]["w"] / (R[t]["w"] + R[t]["l"]), -R[t]["w"])), 1): R[t]["seed"] = i
    for dv in DIV:
        for i, t in enumerate(sorted((t for t in R if R[t]["division"] == dv), key=lambda t: R[t]["seed"]), 1): R[t]["place"] = i
    bad = [(t, R[t]["record"]) for r in st.itertuples() if (t := code(r.team)) and R[t]["record"] != f"{r.w}-{r.l}"]; print("standings mismatches:", bad)
    (O / "season.json").write_text(json.dumps(R, indent=1, ensure_ascii=False, default=float)); return R


if __name__ == "__main__":
    R = main()
    for t, r in sorted(R.items(), key=lambda z: z[1]["orank"]): print(f"{r['orank']:2d} {t} {r['record']:5s} {r['overall']:2s} {r['oz']:+.2f} net {r['net']:+.1f}", " ".join(f"{k}:{v['v']:.1f}/{v['g']}({v['r']})" for k, v in r["s"].items()))
