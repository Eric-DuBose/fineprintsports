"""NBA season simulation: plays out every remaining regular-season game 10,000 times (same standard as nfl/sim.py).

  python3 nba/season_sim.py --asof 2026-12-09                # projected records, printed
  python3 nba/season_sim.py --validate                       # walk-forward check (see below)

  from season_sim import run;  R = run("2026-12-09", base={"SAS": (19, 5), ...})

Method
  1. Team strength: the shared rating in models.py (models.rating), the same one the recap and the tonight card use. A
     recency-weighted ridge rating on the real per-100-possession margin (opponent-adjusted, 40-day half-life), shrunk
     toward half of each team's 2025-26 adjusted net rating (Basketball-Reference NRtg/A, nba/ref/prior_2025_26.csv)
     early on. The prior is worth 6 games on opening night and fades to nothing by 25 games played, after which
     ratings shrink toward an average team. Home court is half this season's fitted edge and half the long-run 2.5
     points per 100.
  2. Each remaining game: expected home margin = (rating gap + home court) x league pace / 100, minus 2.5 points for a
     team on the second night of a back-to-back (read off the schedule). This is models.pregame_wp's margin.
  3. Uncertainty in the ratings themselves: each simulated season first draws one shock per team, carried through all
     its games. Its size is the rating's own standard error (13.5 / sqrt(games + 8), per 100) plus 1.5 points per 100
     of in-season drift (injuries, trades, rotations). This is what keeps a 19-5 team's range honest.
  4. Game result: margin = expected + both teams' shocks + game noise. The game noise sd is sqrt(11.5^2 - shock
     variance), so that, averaged over the shocks, every game's home win chance is Phi(margin / 11.5): the same number
     the card prints. (Until Dec 9 2026 the noise was 13.5 on top of the shocks, which pulled every game toward 50-50.)
  5. Availability (Dec 12 2026, with models.AVAILABILITY): the rating is a full-strength rating, so each game also
     gets 0.7 x the two teams' expected availability gap (capped at 12 points), the same term the card uses
     (availability.future). A player on ESPN's report as out whose comment gives a time ("re-evaluated in four
     weeks", "out for the season") keeps tonight's chance of sitting until that date; the date is counted from when
     the news first appeared (the first saved report with the same comment, ESPN's entry date, or a date written in the
     comment), not from today, so an unchanged comment keeps its date, and a comment is ignored once he has played
     since. After the date, and for anyone out with no date or missing recent games without a listing, each next game
     is missed with the streak chance q(k), q(k + 1), ... (0.54 after one missed game up to 0.966 after 21+), so short
     absences fade within a week or two and long ones last. Everyone else plays. The report used is the one saved for
     the date (never fetched here); nba-daily fetches it before this runs, and run()["_meta"]["report"] says which
     file was read (nba/one_number.py checks it against the card's).
  6. A team that is short of 82 listed games (NBA Cup knockout nights show TBD until the bracket is set) is given the
     missing games against an average opponent on a neutral floor.
Projected record = mean simulated wins, rounded, and 82 minus that. The 10th-90th percentile range is kept too.
"""
import argparse, csv, datetime as dt, json, math, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import models as M  # noqa: E402
from teams import abbr  # noqa: E402

SEASON_GAMES = 82
S_DEFAULT = 10_000
SIGMA = M.SIGMA            # 11.5 points: each game's chance is Phi(margin / SIGMA), as on the card
RESID_SD = M.RESID_SD      # 13.5 points: spread of real margins around the forecast, for the ratings' standard error
B2B = M.B2B                # 2.5 points
HCA_PRIOR = M.HCA_FIXED    # points per 100, long-run NBA home edge (half of the home edge used)
DRIFT = 1.5                # points per 100 of in-season change in true strength
MIN_NOISE = 6.0            # floor on the game noise sd (never binds with these settings)
SCHED = ROOT / "data" / "schedule.csv"
PRIOR_CSV, PRIOR_REG = M.PRIOR_CSV, M.PRIOR_REG
LAM, FADE_GP, LAM_FLOOR = M.LAM_PRIOR, M.FADE_GP, M.LAM_FLOOR


def load_schedule(asof, path=SCHED):
    """Remaining games on or after asof, as (date, home, away) in house abbreviations."""
    if not pathlib.Path(path).exists():
        return []
    return [(r["date"], abbr(r["home"]), abbr(r["away"])) for r in csv.DictReader(open(path)) if r["date"] >= asof]


def trim_cup_overlap(games, left):
    """During the NBA Cup knockout stretch ESPN can list a December game that a knockout team will not play (the league
    reslots those games once the bracket is set), leaving that team one listed game over 82. Drop such games, preferring a
    game between two over-listed teams, then the over team's earliest December game. More than 2 extra means real bad data."""
    games = list(games)
    while True:
        cnt = {}
        for _, h, a in games:
            cnt[h] = cnt.get(h, 0) + 1; cnt[a] = cnt.get(a, 0) + 1
        over = {t for t, c in cnt.items() if c > left.get(t, 0)}
        if not over:
            return games
        if any(cnt[t] - left.get(t, 0) > 2 for t in over):
            raise ValueError(f"schedule lists 3+ more games than {', '.join(sorted(over))} have left; standings and schedule are out of step")
        dec = [g for g in games if g[0][5:7] == "12"]
        pick = next((g for g in dec if g[1] in over and g[2] in over), None) or next(
            (g for g in dec if g[1] in over or g[2] in over), None)
        if pick is None:
            raise ValueError(f"schedule lists more games than {', '.join(sorted(over))} have left; standings and schedule are out of step")
        print(f"season_sim: dropped {pick[2]} at {pick[1]} on {pick[0]} (Cup reslotting: team listed over 82 games)")
        games.remove(pick)


def back_to_backs(games, played_dates):
    """{(date, team)} where team also played the day before (finals or scheduled)."""
    days = {}
    for d, h, a in games:
        days.setdefault(h, set()).add(d); days.setdefault(a, set()).add(d)
    for t, ds in played_dates.items():
        days.setdefault(t, set()).update(ds)
    out = set()
    for t, ds in days.items():
        for d in ds:
            if (dt.date.fromisoformat(d) - dt.timedelta(days=1)).isoformat() in ds:
                out.add((d, t))
    return out


def ratings(asof):
    """(rating by house abbr in points per 100, home edge used per 100, league pace): models.rating, relabeled."""
    r, hca, pace = M.rating(asof)
    return pd.Series(r.values, index=[abbr(k) for k in r.index]), hca, pace


def strength(asof):
    """Ratings (points per 100, house abbr), home edge, pace, rating standard error by team."""
    r, hca, pace = ratings(asof)
    tg = M.tg(); tg = tg[tg.date < asof]
    w = 0.5 ** ((pd.to_datetime(asof) - pd.to_datetime(tg.date)).dt.days / M.HALF_LIFE)
    n_eff = w.groupby(tg.team.map(abbr)).sum()
    se = {t: math.sqrt((RESID_SD * 100 / pace) ** 2 / (n_eff.get(t, 0) + LAM_FLOOR) + DRIFT ** 2) for t in r.index}
    return r, hca, pace, se


def report_info(asof):
    """Which injury report the sim reads for `asof`: the file the daily run saved before the sim (nba-daily.yml fetches it
    first), its entry count and a hash, so nba/one_number.py can confirm the card read the same one."""
    import hashlib
    f = ROOT / "data" / f"injuries_{asof}.json"
    if not f.exists():
        return {"date": asof, "file": None, "entries": 0, "sha1": None}
    b = f.read_bytes()
    return {"date": asof, "file": f.name, "entries": len(json.loads(b)), "sha1": hashlib.sha1(b).hexdigest()}


def availability_terms(asof, games):
    """{(date, home, away): points added to the home margin} from availability.future (house abbreviations in and
    out); empty when models.AVAILABILITY is off."""
    if not M.AVAILABILITY or not games:
        return {}
    import availability as AV
    import predict as P
    from teams import ESPN_ABBR
    to_espn = {v: k for k, v in ESPN_ABBR.items() if k not in ("PHO", "BRK", "CHO")}
    code = lambda t: to_espn.get(t, t)
    inj = P.fetch_injuries(asof, fetch=False)
    eg = [(d, code(h), code(a)) for d, h, a in sorted(games)]
    F = AV.future(asof, inj, eg)
    idx, out = {}, {}
    for (d, h, a), (_, eh, ea) in zip(sorted(games), eg):
        jh = idx[eh] = idx.get(eh, -1) + 1; ja = idx[ea] = idx.get(ea, -1) + 1
        out[(d, h, a)] = AV.margin_effect(F[eh][jh], F[ea][ja])
    return out


def run(asof, base, S=S_DEFAULT, seed=7, games=None, rating=None, fill=True):
    """base: {team: (w, l)} official records before asof. Returns {team: {...}} with projected record and range."""
    rng = np.random.default_rng(seed)
    r, hca, pace, se = rating or strength(asof)
    teams = sorted(base); ix = {t: i for i, t in enumerate(teams)}; n = len(teams)
    games = load_schedule(asof) if games is None else games
    games = [g for g in games if g[1] in ix and g[2] in ix]
    games = trim_cup_overlap(games, {t: SEASON_GAMES - sum(base[t]) for t in teams})
    played = {}
    G = M.GAMES[M.GAMES.date_et < asof]
    for x in G.itertuples():
        played.setdefault(abbr(x.home), set()).add(x.date_et); played.setdefault(abbr(x.away), set()).add(x.date_et)
    b2b = back_to_backs(games, played)
    avail = availability_terms(asof, games)

    rat = np.array([r.get(t, 0.0) for t in teams]); sd = np.array([se.get(t, 3.0) for t in teams])
    shock = rng.normal(0, 1, (S, n)) * sd                       # one draw per team per simulated season
    wins = np.tile(np.array([base[t][0] for t in teams], float), (S, 1))
    left = np.array([SEASON_GAMES - sum(base[t]) for t in teams])
    count = np.zeros(n, int)
    p_game = []
    for d, h, a in games:
        i, j = ix[h], ix[a]
        m = (rat[i] - rat[j] + hca) * pace / 100 + (B2B if (d, a) in b2b else 0) - (B2B if (d, h) in b2b else 0)
        m += avail.get((d, h, a), 0.0)
        noise = math.sqrt(max(SIGMA ** 2 - (sd[i] ** 2 + sd[j] ** 2) * (pace / 100) ** 2, MIN_NOISE ** 2))
        mm = (m + (shock[:, i] - shock[:, j]) * pace / 100) + rng.normal(0, noise, S)
        hw = mm > 0
        wins[:, i] += hw; wins[:, j] += ~hw
        count[i] += 1; count[j] += 1
        p_game.append((d, h, a, M.win_prob(m)))
    over = [t for k, t in enumerate(teams) if count[k] > left[k]]
    if over:
        raise ValueError(f"schedule lists more games than {', '.join(over)} have left; standings and schedule are out of step")
    for k, t in enumerate(teams):                                # missing games: neutral floor, average opponent
        extra = max(0, left[k] - count[k]) if fill else 0
        if extra:
            m = (rat[k] + shock[:, k]) * pace / 100
            p = 0.5 * (1 + np.vectorize(math.erf)(m / (math.sqrt(SIGMA ** 2 + (3.0 * pace / 100) ** 2) * math.sqrt(2))))
            wins[:, k] += rng.binomial(extra, p)
    out = {}
    for t in teams:
        k = ix[t]; w = wins[:, k]; mw = int(round(w.mean()))
        out[t] = {"proj_w": mw, "proj_l": SEASON_GAMES - mw, "mean_w": float(w.mean()),
                  "p10": int(np.percentile(w, 10)), "p90": int(np.percentile(w, 90)),
                  "listed": int(count[k]), "left": int(left[k]), "rating": float(rat[k])}
    out["_meta"] = {"S": S, "asof": asof, "hca": hca, "pace": pace, "games": len(games),
                    "report": report_info(asof) if M.AVAILABILITY else None}
    out["_games"] = p_game                                       # (date, home, away, home win chance) per listed game
    return out


# ---------- walk-forward validation ----------
def validate(cuts=("2026-11-10", "2026-11-17", "2026-11-24")):
    """From each cut date, project every team's wins over the games it actually played between the cut and the last final
    on file, using only data before the cut. Compared with three simpler projections:
      carry   - keep winning at the current win %
      old     - the retired PROJ formula (0.5 + 0.033 x shrunk margin)
      coin    - .500 the rest of the way
    Score: mean absolute error in wins, and Brier score per game."""
    import model as OLD
    GA = M.GAMES.sort_values("date_et"); last = GA.date_et.max()
    res = {k: [] for k in ("sim", "carry", "old", "coin")}; brier = {k: [] for k in res}
    for cut in cuts:
        before, after = GA[GA.date_et < cut], GA[GA.date_et >= cut]
        rec, pf, pa = {}, {}, {}
        for x in before.itertuples():
            h, a = abbr(x.home), abbr(x.away)
            for me, us, them in ((h, x.home_score, x.away_score), (a, x.away_score, x.home_score)):
                w_, l_ = rec.get(me, (0, 0)); rec[me] = (w_ + (us > them), l_ + (us < them))
                pf[me] = pf.get(me, 0) + us; pa[me] = pa.get(me, 0) + them
        games = [(x.date_et, abbr(x.home), abbr(x.away)) for x in after.itertuples()]
        sim = run(cut, rec, S=2000, games=games, fill=False)
        # exact per-game probabilities from the same model (no shocks) for the Brier score: the chance run() prints
        # for each game (rating, home edge, back-to-backs and, since Dec 12 2026, the availability term)
        pg = {(d, h, a): p for d, h, a, p in sim["_games"]}
        actual = {t: 0 for t in rec}; ng = {t: 0 for t in rec}
        for x in after.itertuples():
            h, a = abbr(x.home), abbr(x.away); hw = x.home_score > x.away_score
            actual[h] += hw; actual[a] += not hw; ng[h] += 1; ng[a] += 1
            ph = pg[(x.date_et, h, a)]
            gp_ = {t: sum(rec[t]) for t in (h, a)}
            pct = {t: rec[t][0] / gp_[t] for t in (h, a)}
            fpr = {t: OLD.fpr((pf[t] - pa[t]) / gp_[t], gp_[t]) for t in (h, a)}
            p_old = OLD.home_win_prob(fpr[h], fpr[a])
            p_carry = min(.99, max(.01, pct[h] / (pct[h] + pct[a]) if pct[h] + pct[a] else .5))
            for k, p in (("sim", ph), ("old", p_old), ("carry", p_carry), ("coin", .5)):
                brier[k].append((p - hw) ** 2)
        for t in rec:
            gp_ = sum(rec[t]); n_ = ng[t]
            # expected wins over the same games, per method
            res["sim"].append(abs(sim[t]["mean_w"] - rec[t][0] - actual[t]))
            res["carry"].append(abs(n_ * rec[t][0] / gp_ - actual[t]))
            res["old"].append(abs(n_ * OLD.true_pct(OLD.fpr((pf[t] - pa[t]) / gp_, gp_)) - actual[t]))
            res["coin"].append(abs(n_ * .5 - actual[t]))
    out = {"cuts": list(cuts), "through": last, "team_seasons": len(res["sim"]),
           "wins_mae": {k: round(float(np.mean(v)), 2) for k, v in res.items()},
           "brier": {k: round(float(np.mean(v)), 4) for k, v in brier.items()}}
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof")
    ap.add_argument("--csv", help="standings CSV (nba/refresh.py) for the official records")
    ap.add_argument("--validate", action="store_true")
    a = ap.parse_args()
    if a.validate:
        validate()
    else:
        base = {r["team"]: (int(r["w"]), int(r["l"])) for r in csv.DictReader(open(a.csv))}
        R = run(a.asof, base)
        for t, v in sorted(((t, v) for t, v in R.items() if not t.startswith("_")), key=lambda kv: -kv[1]["mean_w"]):
            print(f"{t:4} {v['proj_w']}-{v['proj_l']}  ({v['p10']}-{v['p90']} wins)  listed {v['listed']}/{v['left']}")
        print(R["_meta"])
