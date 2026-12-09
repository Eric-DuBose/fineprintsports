"""Walk-forward record of the house picks (the Fine Print line from sim.py's ratings).

Each week is picked with ratings fit only on games finished before that week (plus last season's carryover),
so no pick ever sees its own result. Straight up = sign of our expected margin; against the spread = our line vs
spread_line in the nflverse schedule file (positive = home favored), using our line rounded to the half point we print.
Ties and pushes are counted apart; a game where our printed line equals the market line has no ATS pick.

    python nfl/pick_record.py                 # this season, every finished week
    python nfl/pick_record.py --seasons 2021-2025 --no-carry   # compare without the carryover
"""
import argparse, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sim as S  # noqa: E402


def picks(G, season, carry=True):
    g = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna() & G.away_score.notna()]
    prior = S.prior_ratings(G, season) if carry else None
    lam = S.LAM_TEAM if carry else S.PRIOR_LAM
    rows = []
    for w in sorted(g.week.unique()):
        r, hfa = S.margin_ratings(g[g.week < w], prior, lam)
        for x in g[g.week == w].itertuples():
            m = (0 if x.location == "Neutral" else hfa) + r[S.IX[x.home_team]] - r[S.IX[x.away_team]]
            if pd.notna(x.home_rest) and pd.notna(x.away_rest):
                m += S.REST_PTS * np.clip(float(x.home_rest) - float(x.away_rest), -3, 3)
            rows.append({"season": season, "week": int(w), "away": x.away_team, "home": x.home_team, "line": round(float(m), 2),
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--seasons", default="2026")
    ap.add_argument("--no-carry", action="store_true")
    a = ap.parse_args()
    lo, _, hi = a.seasons.partition("-")
    G = pd.read_csv(a.games, low_memory=False)
    P = pd.concat([picks(G, s, not a.no_carry) for s in range(int(lo), int(hi or lo) + 1)])
    print(record(P))
