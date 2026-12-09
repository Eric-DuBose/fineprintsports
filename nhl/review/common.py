"""Shared loaders for the NHL model review (Dec 2026). Run scripts from the repo root, e.g. python nhl/review/validate_all.py.

Nothing here writes inside the repo: caches and outputs go to /tmp/nhl-review (override with NHL_REVIEW_OUT).
Out-of-sample xG for every season (oos_shots):
  2024-25 onward: forward-chained, a model trained on the three seasons before it (the production recipe in xg.py).
  2021-22 to 2023-24: there are not three earlier seasons in the data, so each is scored by a model trained on the
  three nearest OTHER seasons (2021-22 by 2022-25, 2022-23 by 2021-22, 2023-24 and 2024-25, 2023-24 by 2021-23 and
  2024-25). No shot is ever scored by a model that saw it.
"""
import os, pathlib, sys, pickle
os.environ.setdefault("OMP_NUM_THREADS", "1")   # the sandbox is shared; threaded fits thrash
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
GAME = ROOT / "nhl" / "game"
sys.path.insert(0, str(GAME)); sys.path.insert(0, str(ROOT))
import xg  # noqa: E402

OUT = pathlib.Path(os.environ.get("NHL_REVIEW_OUT", "/tmp/nhl-review"))
CACHE = OUT / "cache"
CACHE.mkdir(parents=True, exist_ok=True)
SEASONS = [20212022, 20222023, 20232024, 20242025, 20252026, 20262027]
CUR = SEASONS[-1]


def label(s):
    return f"{s // 10000}-{str(s % 10000)[2:]}"


def events():
    f = CACHE / "events.pkl"
    if f.exists():
        return pd.read_pickle(f)
    ev = xg.load().reset_index(drop=True)
    ev.to_pickle(f)
    return ev


def shots():
    f = CACHE / "shots.pkl"
    if f.exists():
        return pd.read_pickle(f)
    sh = xg.features(events())
    sh.to_pickle(f)
    return sh


def train_seasons(s):
    i = SEASONS.index(s)
    if i >= 3:
        return SEASONS[i - 3:i]
    others = [x for x in SEASONS[:-1] if x != s]           # never the partial current season
    return sorted(sorted(others, key=lambda x: (abs(SEASONS.index(x) - i), x))[:3])


def oos_shots(fit=None, feats=None, tag="prod"):
    """Unblocked shots with column xg scored out of sample (see module doc). fit/feats default to xg.fit / xg.FEATS."""
    f = CACHE / f"oos_{tag}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    sh = shots().copy()
    sh["xg"] = np.nan
    for s in SEASONS:
        tr = sh[sh.season.isin(train_seasons(s))]
        m = (fit or xg.fit)(tr)
        te = sh.season == s
        sh.loc[te, "xg"] = m.predict_proba(sh.loc[te, feats or xg.FEATS].astype(float))[:, 1]
        print(f"  oos xG {label(s)}: trained on {[label(x) for x in train_seasons(s)]}", flush=True)
    sh.to_pickle(f)
    return sh


def results(ev=None):
    """One row per game: home/away goals excluding the shootout, decision, home_win (shootout included)."""
    f = CACHE / "results.pkl"
    if ev is None and f.exists():
        return pd.read_pickle(f)
    e = events() if ev is None else ev
    g = e[e.type == "goal"]
    so = g.period_type == "SO"
    h = g.team_id == g.home_id
    r = pd.DataFrame({"hg": (h & ~so).groupby(g.game_id).sum(), "ag": (~h & ~so).groupby(g.game_id).sum(),
                      "sh": (h & so).groupby(g.game_id).sum(), "sa": (~h & so).groupby(g.game_id).sum()})
    meta = e.groupby("game_id").agg(season=("season", "first"), home_id=("home_id", "first"), away_id=("away_id", "first"),
                                    maxper=("period", "max"), so=("period_type", lambda x: (x == "SO").any()))
    r = meta.join(r).fillna({"hg": 0, "ag": 0, "sh": 0, "sa": 0})
    for c in ("hg", "ag", "sh", "sa"):
        r[c] = r[c].astype(int)
    r["decision"] = np.where(r.so, "SO", np.where(r.maxper >= 4, "OT", "REG"))
    r["home_win"] = ((r.hg > r.ag) | ((r.hg == r.ag) & (r.sh > r.sa))).astype(int)
    r["tied_reg"] = r.decision != "REG"
    if ev is None:
        r.to_pickle(f)
    return r


def brier(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def logloss(y, p, eps=1e-12):
    y, p = np.asarray(y, float), np.clip(np.asarray(p, float), eps, 1 - eps)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def cal_table(y, p, bins):
    d = pd.DataFrame({"y": np.asarray(y, float), "p": np.asarray(p, float)})
    d["bin"] = pd.cut(d.p, bins, include_lowest=True)
    t = d.groupby("bin", observed=True).agg(n=("y", "size"), pred=("p", "mean"), obs=("y", "mean"))
    return t


def md_table(df, floatfmt="{:.3f}"):
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                cells.append(floatfmt.format(v))
            elif isinstance(v, (int, np.integer)):
                cells.append(str(v) if "game" in str(c) or "season" in str(c) else f"{v:,}")
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def write(name, text):
    p = OUT / name
    p.write_text(text)
    print(f"wrote {p}")
    return p


FLIP = {"O": "D", "D": "O", "N": "N"}


def prev_zone_shooter_view(sh, ev=None):
    """For each shot in sh (needs game_id, idx, team_id): the zone of the previous event, from the SHOOTER's view.
    NHL zoneCode is written from the event owner's view, except true blocked shots, which carry the blocker's view
    while the owner is the shooting team."""
    e = (events() if ev is None else ev).sort_values(["game_id", "idx"])
    p = pd.DataFrame({"game_id": e.game_id, "idx": e.idx,
                      "pz": e.groupby("game_id").zone.shift(1), "pt": e.groupby("game_id").team_id.shift(1),
                      "ptype": e.groupby("game_id").type.shift(1), "preason": e.groupby("game_id").reason.shift(1)})
    m = sh[["game_id", "idx", "team_id"]].merge(p, on=["game_id", "idx"], how="left")
    true_block = (m.ptype == "blocked-shot") & (m.preason.fillna("") != "teammate-blocked")
    view_team_is_shooter = np.where(true_block, m.pt != m.team_id, m.pt == m.team_id)
    z = np.where(view_team_is_shooter, m.pz, m.pz.map(FLIP))
    return pd.Series(z, index=sh.index)


def pmf(p):
    """Poisson-binomial probability mass function by repeated convolution."""
    f = np.array([1.0])
    for q in p:
        f = np.convolve(f, [1 - q, q])
    return f


def dtw_exact(ph, pa, ot):
    """Exact Deserve to Win for the home team: P(G_H > G_A) + ot * P(G_H = G_A)."""
    fh, fa = pmf(ph), pmf(pa)
    joint = np.outer(fh, fa)
    i, j = np.indices(joint.shape)
    return float(joint[i > j].sum() + ot * joint[i == j].sum())
