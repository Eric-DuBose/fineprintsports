"""Walk-forward record of the house picks (the Fine Print line from sim.py's ratings).

Each week is picked with ratings fit only on games finished before that week (plus last season's carryover),
so no pick ever sees its own result. Availability (injuries, absences, the listed starting quarterback) enters through
sim.expected_margins, the same function sim.run uses, with the reports and rosters a Wednesday run would have. Straight up = sign of our expected margin; against the spread = our line vs
spread_line in the nflverse schedule file (positive = home favored), using our line rounded to the half point we print.
Ties and pushes are counted apart; a game where our printed line equals the market line has no ATS pick.

    python nfl/pick_record.py                 # this season, every finished week
    python nfl/pick_record.py --seasons 2021-2025 --no-carry   # compare without the carryover
    python nfl/pick_record.py --ledger        # the posted record (frozen picks), as the Wednesday preview prints it

The posted record (Model Reviewer finding 6, Dec 12 2026) is graded from a ledger of frozen picks, never recomputed
with today's model: a model change must not rewrite picks already posted.
  * Weeks before the preview launched (2026 Weeks 1-13) come from data/pick_ledger_2026.csv, a backtest of the model as
    it stood at launch (ratings only, no quarterback adjustment; each week from earlier games only), marked "backtest".
    It reproduces the record printed on Dec 9: 118-74 and 93-83-7 through Week 13.
  * Every posted preview stores the lines it printed (weekly.py writes "posted_picks" into its JSON; the workflow
    commits it after a live post). A week counts as posted only when graphics/posted/<date>-nfl-schedule.json exists.
    Week 14 (Dec 9) was posted before the JSON carried its lines; its rows in the seed file were read off the posted
    graphic and are marked "posted".
  Straight up grades the team we named as the modeled winner; against the spread grades our printed half-point line
  against the market line printed beside it (no pick when they are equal), as the post showed them.
"""
import argparse, json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
SEED = ROOT / "data/pick_ledger_{season}.csv"
WEEKLY, POSTED = REPO / "graphics/nfl/weekly", REPO / "graphics/posted"
LEDGER_COLS = ["season", "week", "game_id", "away", "home", "pick", "win_pct", "our_line", "market_line", "source", "model", "posted"]
sys.path.insert(0, str(ROOT))
import sim as S  # noqa: E402


def picks(G, season, carry=True, qb=True, avail="auto"):
    """qb=False: no availability at all (ratings and rest only). avail: "auto" (the availability model when sim.AVAIL is
    on and its data loads, as in sim.run; otherwise the flat rule, with a printed warning), an (Avail, params) pair, or
    None for the flat quarterback rule. Each week sees the injury reports and rosters of earlier weeks only
    (info_max = w - 1: what the Wednesday preview knows, since game designations come out on Friday) and the listed
    starting quarterbacks, through sim.expected_margins, the function sim.run uses."""
    g = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna() & G.away_score.notna()]
    if isinstance(avail, str):
        avail, status = S.load_availability(season) if (S.AVAIL and qb) else (None, "off")
        if avail is None and S.AVAIL and qb: print(f"WARNING pick record: player availability {status}; flat quarterback rule")
    rows = []
    for w in sorted(g.week.unique()):
        done, left = g[g.week < w], g[g.week == w]
        if qb:
            E = S.expected_margins(G, season, done, left, avail, info_max=w - 1, carry=carry)
        else:
            E = S.expected_margins(G, season, done.assign(home_qb_id=None, away_qb_id=None), left.assign(home_qb_id=None, away_qb_id=None), None, carry=carry)
        for k, x in enumerate(left.itertuples()):
            rows.append({"season": season, "week": int(w), "away": x.away_team, "home": x.home_team, "line": round(float(E["m"][k]), 2),
                         "spread": x.spread_line, "result": x.home_score - x.away_score})
    return pd.DataFrame(rows)


def half(x):
    """Our published line: always a whole or half point (Eric, Dec 9 2026)."""
    return np.round(np.asarray(x, float) * 2) / 2


def record(P):
    """Straight up: the side of our line. Against the spread: our printed half-point line vs the market line; when the two
    are the same number we have no side, so that game is left out."""
    su = P[P.result != 0]
    w = int(((su.line > 0) == (su.result > 0)).sum())
    P = P.assign(line_h=half(P.line))
    a = P[P.spread.notna() & (P.line_h != P.spread)]
    c = a.result - a.spread
    aw = int((((c > 0) & (a.line_h > a.spread)) | ((c < 0) & (a.line_h < a.spread))).sum()); push = int((c == 0).sum())
    al = len(a) - aw - push
    return {"games": len(P), "su": f"{w}-{len(su) - w}", "su_pct": round(w / max(len(su), 1), 3),
            "ats": f"{aw}-{al}-{push}", "ats_pct": round(aw / max(aw + al, 1), 3),
            "margin_rmse": round(float(np.sqrt(((P.line - P.result) ** 2).mean())), 2)}


def ledger(season, seed=None, weekly_dir=WEEKLY, posted_dir=POSTED):
    """Frozen picks for the season: the seed file (backtest weeks before launch, plus posted weeks whose JSON predates
    "posted_picks"), then every live-posted preview's own rows (a later post of the same game replaces an earlier one).
    our_line and market_line are home-side points as printed (positive = home favored); pick is the team named."""
    seed = pathlib.Path(seed or str(SEED).format(season=season))
    rows = pd.read_csv(seed) if seed.exists() else pd.DataFrame(columns=LEDGER_COLS)
    for f in sorted(pathlib.Path(weekly_dir).glob("nfl_schedule_*.json")):
        date = f.stem.replace("nfl_schedule_", "")
        if not (pathlib.Path(posted_dir) / f"{date}-nfl-schedule.json").exists(): continue   # never went out
        pk = json.loads(f.read_text()).get("posted_picks")
        if not pk: continue
        x = pd.DataFrame(pk); x = x[x.season == season]
        if len(x): rows = pd.concat([rows[~rows.game_id.isin(x.game_id)], x.assign(source="posted", posted=date)], ignore_index=True)
    return rows[LEDGER_COLS].sort_values(["week", "game_id"]).reset_index(drop=True)


def grade(L, G):
    """Join the frozen picks to final scores: columns result (home minus away), su (1 right, 0 wrong, NaN tie or not
    played), ats ('W', 'L', 'P', or '' for no pick or not played)."""
    res = G.set_index("game_id")[["home_score", "away_score"]]
    L = L.join(res, on="game_id")
    L["result"] = L.home_score - L.away_score
    won = np.where(L.result > 0, L.home, np.where(L.result < 0, L.away, ""))
    L["su"] = np.where(L.result.isna() | (L.result == 0), np.nan, (L.pick == won).astype(float))
    c = L.result - L.market_line; side = np.sign(L.our_line - L.market_line)
    L["ats"] = np.where(L.result.isna() | L.market_line.isna() | (side == 0), "", np.where(c == 0, "P", np.where(np.sign(c) == side, "W", "L")))
    return L


def ledger_record(L):
    """Record of graded ledger rows, in the format record() returns."""
    L = L[L.result.notna()]
    su = L[L.su.notna()]; w = int(su.su.sum())
    a = L[L.ats != ""]; aw, al, push = int((a.ats == "W").sum()), int((a.ats == "L").sum()), int((a.ats == "P").sum())
    return {"games": len(L), "su": f"{w}-{len(su) - w}", "su_pct": round(w / max(len(su), 1), 3),
            "ats": f"{aw}-{al}-{push}", "ats_pct": round(aw / max(aw + al, 1), 3)}


def posted_record(G, season, before_week):
    """The record the Wednesday preview prints: frozen picks of every finished week before `before_week`, the latest of
    those weeks on its own, and the weeks that are a backtest (before launch) rather than posted picks."""
    L = grade(ledger(season), G)
    L = L[(L.week < before_week) & L.result.notna()]
    if L.empty: return None
    last = int(L.week.max()); bt = sorted(int(w) for w in L[L.source == "backtest"].week.unique())
    return {"through": last, "all": ledger_record(L), "last": ledger_record(L[L.week == last]),
            "backtest_weeks": [bt[0], bt[-1]] if bt else None,
            "posted_weeks": sorted(int(w) for w in L[L.source == "posted"].week.unique())}


def seed_backtest(G, season, through_week, model="ratings only, no quarterback adjustment (the model at launch, Dec 9 2026)"):
    """Rows for the weeks before launch: the walk-forward picks of the model as it stood at launch."""
    P = picks(G, season, True, False, None); P = P[P.week <= through_week]
    gid = G[(G.season == season) & (G.game_type == "REG")].set_index(["week", "away_team", "home_team"]).game_id
    return pd.DataFrame({"season": season, "week": P.week, "game_id": [gid[(w, a, h)] for w, a, h in zip(P.week, P.away, P.home)],
                         "away": P.away, "home": P.home, "pick": np.where(P.line > 0, P.home, P.away), "win_pct": np.nan,
                         "our_line": half(P.line), "market_line": P.spread, "source": "backtest", "model": model, "posted": ""})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--seasons", default="2026")
    ap.add_argument("--no-carry", action="store_true")
    ap.add_argument("--no-qb", action="store_true", help="no availability adjustment at all (the line before Dec 9 2026)")
    ap.add_argument("--flat-qb", action="store_true", help="the flat quarterback rule (what posts while the availability model is in shadow)")
    ap.add_argument("--ledger", action="store_true", help="the posted record from the frozen picks (what the preview prints)")
    a = ap.parse_args()
    lo, _, hi = a.seasons.partition("-")
    G = pd.read_csv(a.games, low_memory=False)
    if a.ledger:
        L = grade(ledger(int(lo)), G)
        for src, x in L[L.result.notna()].groupby("source"): print(src, "weeks", int(x.week.min()), "to", int(x.week.max()), ledger_record(x))
        print("all", ledger_record(L)); sys.exit(0)
    out = []
    for s in range(int(lo), int(hi or lo) + 1):
        av = None if (a.no_qb or a.flat_qb) else "auto"
        if av and s < int(G[G.home_score.notna()].season.max()):   # a finished season: its files never change
            import availability as AV
            AV.fetch([s - 1, s]); av = (AV.Avail([s - 1, s]), AV.load_params())
        out.append(picks(G, s, not a.no_carry, not a.no_qb, av))
    print(record(pd.concat(out)))
