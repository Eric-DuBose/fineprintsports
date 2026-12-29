"""Chart options for the single-game NHL preview (prototype, for Eric to pick a direction). Posts nothing.

    OMP_NUM_THREADS=1 python3 -m visual.phone.nhl_preview_charts out/preview/2026-12-10_BOS_at_TBL

Six phone cards (540x675 at 2x), each one story with one chart, hand-built SVG so the card keeps one typeface (Inter):
  A  every final in the 10,000 simulated games (score grid, cells shaded by how often)
  B  goals vs. chances, running totals across the season (the finishing story)
  C  5-on-5 chance share, 10-game rolling, both teams around the 50% line
  D  special teams slope: season to last 10, the power play against the kill it meets
  E  goalies: goals saved vs. an average goalie, running total by start
  F  rank ladder: both teams on a 1-32 scale for every stat (2 dots per row)
House bans hold: no bar, pie, ring or donut charts, no busy dot plots. Lines 2px, end dots with a paper ring,
direct labels instead of legends, recessive hairline grid.
"""
import html, json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
import build   # noqa: E402
from visual.cards import shell, render   # noqa: E402

build.PANEL_BG = "#F4EFE6"
PAPER, INK, MUTE, GRID, RED = "#F4EFE6", "#1A1612", "#4A4239", "#D9D0C1", "#B4361B"
W = 488   # plot width inside the card (540 - 2 x 26 padding)

CSS = """
h1{font:800 32px/1.08 Inter;letter-spacing:-.02em;margin:14px 0 4px}
.deck{font:500 19px/1.3 Inter;margin:0 0 6px}
.line{font:500 19px/1.32 Inter;margin-top:6px}
svg text{font-family:Inter}
"""


def series(folder):
    """Game-by-game numbers behind the charts, from the same data and models as facts.json."""
    import preview, pregame
    F = json.loads((folder / "facts.json").read_text())
    X = preview.context()
    TG, sh = X["TG"], X["sh"]
    out = {"F": F, "teams": {}, "goalies": {}}
    for t in (F["away"], F["home"]):
        g = TG[TG.team == t].sort_values("gid")
        r = g.xf5.rolling(10, min_periods=10).sum() / (g.xf5 + g.xa5).rolling(10, min_periods=10).sum()
        out["teams"][t] = dict(gf=g.gf.cumsum().tolist(), xf=g.xf.cumsum().tolist(), roll=(100 * r).tolist())
    s = sh[(sh.season == pregame.SEASON) & ~sh.empty_net & sh.goalie_id.notna() & (sh.period_type != "SO")]
    P = pd.read_csv(ROOT / "nhl/game/data/players.csv").set_index("player_id").name
    for t, gk in F["goalies"].items():
        pid = int(P[P == gk["name"]].index[0])
        gg = s[s.goalie_id == pid].groupby("game_id").agg(xga=("xg", "sum"), ga=("goal", "sum")).sort_index()
        out["goalies"][t] = (gg.xga - gg.ga).cumsum().tolist()
    S = F["sim"]
    en = {int(k): {int(a): b for a, b in v.items()} for k, v in S["en_by_margin"].items()}
    hg, ag, hw, dec = preview.sim(S["lam_home"], S["lam_away"], S["n"], np.random.default_rng(S["seed"]), S["tie_infl"], en)
    out["grid"] = pd.crosstab(pd.Series(hg, name="h"), pd.Series(ag, name="a")).to_dict()
    return out


def esc(s):
    return html.escape(str(s))


class Plot:
    """Tiny SVG helper: x/y scales over a plot box, hairline grid, 2px lines, ringed end dots, direct labels."""

    def __init__(self, w, h, x0, x1, y0, y1, pad=(8, 64, 26, 40)):   # top, right, bottom, left
        self.w, self.h, self.pad = w, h, pad
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.el = []

    def X(self, v):
        t, r, b, l = self.pad
        return l + (v - self.x0) / (self.x1 - self.x0) * (self.w - l - r)

    def Y(self, v):
        t, r, b, l = self.pad
        return t + (1 - (v - self.y0) / (self.y1 - self.y0)) * (self.h - t - b)

    def hgrid(self, ticks, fmt="{:g}", ref=None):
        for v in ticks:
            strong = v == ref
            self.el.append(f'<line x1="{self.X(self.x0)}" x2="{self.X(self.x1)}" y1="{self.Y(v)}" y2="{self.Y(v)}" '
                           f'stroke="{MUTE if strong else GRID}" stroke-width="{1.5 if strong else 1}"'
                           f'{" stroke-dasharray=\"6 4\"" if strong else ""}/>')
            self.el.append(f'<text x="{self.pad[3] - 8}" y="{self.Y(v) + 6}" text-anchor="end" font-size="16" fill="{MUTE}" font-weight="600">{fmt.format(v)}</text>')

    def xlabel(self, v, s, anchor="middle"):
        self.el.append(f'<text x="{self.X(v)}" y="{self.h - 4}" text-anchor="{anchor}" font-size="16" fill="{MUTE}" font-weight="600">{esc(s)}</text>')

    def line(self, xs, ys, color, width=2.5, dash=None):
        pts = " ".join(f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y in zip(xs, ys) if y == y)
        self.el.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" '
                       f'stroke-linecap="round"{f" stroke-dasharray=\"{dash}\"" if dash else ""}/>')

    def area(self, xs, ya, yb, color, op=.14):
        up = [f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y in zip(xs, ya)]
        dn = [f"{self.X(x):.1f},{self.Y(y):.1f}" for x, y in zip(xs[::-1], yb[::-1])]
        self.el.append(f'<polygon points="{" ".join(up + dn)}" fill="{color}" fill-opacity="{op}"/>')

    def dot(self, x, y, color, r=5):
        self.el.append(f'<circle cx="{self.X(x)}" cy="{self.Y(y)}" r="{r}" fill="{color}" stroke="{PAPER}" stroke-width="2.5"/>')

    def label(self, x, y, s, color, dx=10, dy=6, size=18, anchor="start", weight=800):
        self.el.append(f'<text x="{self.X(x) + dx}" y="{self.Y(y) + dy}" text-anchor="{anchor}" font-size="{size}" '
                       f'font-weight="{weight}" fill="{color}">{s}</text>')

    def svg(self):
        return f'<svg width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">{"".join(self.el)}</svg>'


def cards(D):
    F = D["F"]; a, h = F["away"], F["home"]; T = F["teams"]
    ca, ch = build.team_inks(a, h); ink = {a: ca, h: ch}
    nm = {t: T[t]["name"] for t in (a, h)}
    eb = "NHL preview · Thu Dec 10"
    out = {}

    # A: every simulated final
    G = D["grid"]; n = F["sim"]["n"]; M = 7
    cell = 50; gx, gy = 70, 26
    sh, sa = map(int, F["sim"].get("pick_final", F["sim"]["most_common"]).split("-"))
    el = []
    mx = max(G.get(j, {}).get(i, 0) for i in range(M + 1) for j in range(M + 1))
    for i in range(M + 1):          # rows: home goals, top = most
        for j in range(M + 1):      # cols: away goals
            c = G.get(j, {}).get(M - i, 0) if (M - i) != j else 0
            x, y = gx + j * cell, gy + i * cell
            if c:
                op = .08 + .92 * (c / mx) ** .8
                win = ink[h] if (M - i) > j else ink[a]
                el.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cell - 2}" height="{cell - 2}" rx="4" fill="{win}" fill-opacity="{op:.2f}"/>')
                pct = 100 * c / n
                if pct >= 3:
                    el.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 6}" text-anchor="middle" font-size="16" font-weight="800" '
                              f'fill="{PAPER if op > .55 else INK}">{pct:.0f}%</text>')
            if (M - i) == sh and j == sa:
                el.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="5" fill="none" stroke="{RED}" stroke-width="3"/>')
        el.append(f'<text x="{gx - 10}" y="{gy + i * cell + cell / 2 + 6}" text-anchor="end" font-size="16" font-weight="600" fill="{MUTE}">{M - i}</text>')
    for j in range(M + 1):
        el.append(f'<text x="{gx + j * cell + cell / 2}" y="{gy - 10}" text-anchor="middle" font-size="16" font-weight="600" fill="{MUTE}">{j}</text>')
    el.append(f'<text x="{gx + 4 * cell}" y="{gy + 8 * cell + 24}" text-anchor="middle" font-size="16" font-weight="800" fill="{ink[a]}">{esc(nm[a])} goals →</text>')
    el.append(f'<text transform="translate(26,{gy + 4 * cell}) rotate(-90)" text-anchor="middle" font-size="16" font-weight="800" fill="{ink[h]}">{esc(nm[h])} goals →</text>')
    svg = f'<svg width="{W}" height="{gy + 8 * cell + 30}" viewBox="0 0 {W} {gy + 8 * cell + 30}">{"".join(el)}</svg>'
    pw = 100 * F["sim"]["model_home_win"]
    out["A_score_grid"] = shell("hockey", f'<h1>Tampa Bay wins 63 of every 100</h1>'
        f'<div class="deck">Every final in 10,000 simulated games. Darker means more often. Boxed: our projected final, {nm[h]} {sh}, {nm[a]} {sa}.</div>{svg}',
        eyebrow=eb, source=f"Fine Print model · {nm[h]} wins {pw:.0f}% · shading in each team's color", css=CSS)

    # B: goals vs chances, Tampa Bay running totals
    t = h; S = D["teams"][t]; g = len(S["gf"]); xs = list(range(1, g + 1))
    top = max(S["gf"][-1], S["xf"][-1]) * 1.06
    p = Plot(W, 400, 1, g, 0, top, pad=(10, 112, 28, 40))
    p.hgrid([0, 25, 50, 75, 100])
    p.area(xs, S["xf"], S["gf"], ink[t], .13)
    p.line(xs, S["xf"], MUTE, 2.5, dash="7 5"); p.line(xs, S["gf"], ink[t], 3)
    p.dot(g, S["xf"][-1], MUTE); p.dot(g, S["gf"][-1], ink[t])
    p.label(g, S["xf"][-1], f"{S['xf'][-1]:.1f} expected", MUTE, dy=-4)
    p.label(g, S["gf"][-1], f"{S['gf'][-1]:.0f} scored", ink[t], dy=16)
    p.xlabel(1, "Game 1", "start"); p.xlabel(g, f"Game {g}", "end")
    out["B_goals_vs_chances"] = shell("hockey", f'<h1>Tampa Bay\'s chances stopped going in</h1>'
        f'<div class="deck">Running totals this season: goals scored against the goals its chances usually produce.</div>{p.svg()}'
        f'<div class="line">Ten games ago Tampa Bay was {S["gf"][-11] - S["xf"][-11]:+.1f} against its chances. It is {S["gf"][-1] - S["xf"][-1]:+.1f} now.</div>',
        eyebrow=eb, source="Expected goals: Fine Print model · all situations · shootouts left out", css=CSS)

    # C: rolling 5v5 chance share
    ys = {t: D["teams"][t]["roll"] for t in (a, h)}
    g = max(len(v) for v in ys.values())
    vals = [v for t in ys for v in ys[t] if v == v]
    lo, hi = min(40, np.floor(min(vals) / 5) * 5), max(60, np.ceil(max(vals) / 5) * 5)
    p = Plot(W, 400, 1, g, lo, hi, pad=(10, 140, 28, 46))
    p.hgrid(list(range(int(lo), int(hi) + 1, 5)), "{:g}%", ref=50)
    for t in (a, h):
        xs = list(range(1, len(ys[t]) + 1)); p.line(xs, ys[t], ink[t], 3)
        last = ys[t][-1]; p.dot(len(ys[t]), last, ink[t])
        p.label(len(ys[t]), last, f"{esc(nm[t])} {last:.0f}%", ink[t], dy=6 + (-12 if last > ys[a if t == h else h][-1] else 12))
    p.xlabel(10, "Game 10", "start"); p.xlabel(g, f"Game {g}", "end")
    out["C_rolling_share"] = shell("hockey", f'<h1>Tampa Bay has owned the puck all season</h1>'
        f'<div class="deck">Share of 5-on-5 chances over each 10-game stretch. Above the dashed line means more than the other team.</div>{p.svg()}',
        eyebrow=eb, source="Expected goals share, 5-on-5 · rolling 10 games · Fine Print model", css=CSS)

    # D: special teams slope
    mA, mH = T[a]["metrics"], T[h]["metrics"]
    rows = [(f"{nm[a]} power play", mA["pp"], ink[a]), (f"{nm[h]} penalty kill", mH["pk"], ink[h])]
    p = Plot(W, 380, 0, 1, 0, 100, pad=(16, 180, 34, 90))
    for v in (0, 50, 100):
        p.el.append(f'<line x1="{p.X(0)}" x2="{p.X(1)}" y1="{p.Y(v)}" y2="{p.Y(v)}" stroke="{GRID}" stroke-width="1"/>')
        p.el.append(f'<text x="{p.X(1) + 172}" y="{p.Y(v) + 6}" text-anchor="end" font-size="16" fill="{MUTE}" font-weight="600">{v}%</text>')
    for lbl, m, c in rows:
        p.line([0, 1], [m["season"], m["last10"]], c, 3)
        p.dot(0, m["season"], c); p.dot(1, m["last10"], c)
        p.label(1, m["last10"], f"{m['last10']:.0f}%", c, dx=12, dy=7, size=22)
        who, what = lbl.rsplit(" ", 2)[0], " ".join(lbl.split(" ")[-2:])
        p.label(1, m["last10"], esc(who), c, dx=12, dy=27, size=16, weight=700)
        p.label(1, m["last10"], esc(what), c, dx=12, dy=46, size=16, weight=700)
        p.label(0, m["season"], f"{m['season']:.0f}%", c, dx=-12, dy=7, size=18, anchor="end", weight=700)
    p.xlabel(0, "Season"); p.xlabel(1, "Last 10")
    out["D_special_teams_slope"] = shell("hockey", f'<h1>Boston\'s hot power play meets a 95% kill</h1>'
        f'<div class="deck">Over the last 10 games Boston has scored on {mA["pp"]["last10"]:.0f}% of its power plays. Tampa Bay has killed {mH["pk"]["last10"]:.0f}% of its penalties.</div>{p.svg()}',
        eyebrow=eb, source="Power play and penalty kill % · Data: NHL", css=CSS)

    # E: goalies running total
    gs = D["goalies"]; g = max(len(v) for v in gs.values())
    vals = [v for t in gs for v in gs[t]] + [0]
    lo, hi = np.floor(min(vals) / 5) * 5, np.ceil(max(vals) / 5) * 5
    p = Plot(W, 400, 1, g, lo, hi, pad=(10, 150, 28, 40))
    p.hgrid(list(range(int(lo), int(hi) + 1, 5)), "{:+g}", ref=0)
    for t in (a, h):
        xs = list(range(1, len(gs[t]) + 1)); p.line(xs, gs[t], ink[t], 3); p.dot(len(gs[t]), gs[t][-1], ink[t])
        other = gs[h if t == a else a][-1]
        p.label(len(gs[t]), gs[t][-1], f"{esc(F['goalies'][t]['name'].split()[-1])} {gs[t][-1]:+.1f}", ink[t],
                dy=6 + (-12 if gs[t][-1] > other else 12))
    p.xlabel(1, "Start 1", "start"); p.xlabel(g, f"Start {g}", "end")
    out["E_goalie_running"] = shell("hockey", f'<h1>Vasilevskiy is heating up. Swayman cooled off.</h1>'
        f'<div class="deck">Goals saved compared with an average goalie facing the same shots, added up start by start.</div>{p.svg()}',
        eyebrow=eb, source="Expected starters, not confirmed · Fine Print model · empty nets left out", css=CSS)

    # F: rank ladder
    keys = [("gf", "Goals for"), ("ga", "Goals against"), ("pp", "Power play"), ("pk", "Penalty kill"),
            ("xg5", "5-on-5 chance share"), ("xf", "Chances made"), ("xa", "Chances allowed")]
    rh = 52; top = 40; lx = 190; rx = W - 18
    X = lambda r: lx + (r - 1) / 31 * (rx - lx)
    el = [f'<text x="{lx}" y="20" font-size="16" font-weight="700" fill="{MUTE}">1st</text>',
          f'<text x="{rx}" y="20" text-anchor="end" font-size="16" font-weight="700" fill="{MUTE}">32nd</text>',
          f'<text x="{(lx + rx) / 2}" y="20" text-anchor="middle" font-size="16" font-weight="700" fill="{MUTE}">← better      worse →</text>']
    for i, (k, lbl) in enumerate(keys):
        y = top + i * rh + 20
        el.append(f'<text x="0" y="{y + 6}" font-size="18" font-weight="700" fill="{INK}">{lbl}</text>')
        el.append(f'<line x1="{lx}" x2="{rx}" y1="{y}" y2="{y}" stroke="{GRID}" stroke-width="1"/>')
        ra, rh_ = mA[k]["rank"], mH[k]["rank"]
        el.append(f'<line x1="{X(ra)}" x2="{X(rh_)}" y1="{y}" y2="{y}" stroke="{MUTE}" stroke-width="2"/>')
        for r, c, up in ((ra, ink[a], ra < rh_), (rh_, ink[h], rh_ <= ra)):
            el.append(f'<circle cx="{X(r)}" cy="{y}" r="8" fill="{c}" stroke="{PAPER}" stroke-width="2.5"/>')
            el.append(f'<text x="{X(r)}" y="{y - 13}" text-anchor="middle" font-size="16" font-weight="800" fill="{c}">{r}</text>')
    hh = top + len(keys) * rh + 6
    el.append(f'<circle cx="{lx + 6}" cy="{hh}" r="7" fill="{ink[a]}"/><text x="{lx + 20}" y="{hh + 6}" font-size="17" font-weight="800" fill="{ink[a]}">{esc(nm[a])}</text>')
    el.append(f'<circle cx="{lx + 140}" cy="{hh}" r="7" fill="{ink[h]}"/><text x="{lx + 154}" y="{hh + 6}" font-size="17" font-weight="800" fill="{ink[h]}">{esc(nm[h])}</text>')
    svg = f'<svg width="{W}" height="{hh + 16}" viewBox="0 0 {W} {hh + 16}">{"".join(el)}</svg>'
    out["F_rank_ladder"] = shell("hockey", f'<h1>Where they stand among 32 teams</h1>'
        f'<div class="deck">League rank this season. The closer to the left, the better.</div>{svg}',
        eyebrow=eb, source="Rank of 32 · chances: Fine Print expected goals model · Data: NHL", css=CSS)
    return out


def main(argv=None):
    folder = pathlib.Path((argv or sys.argv[1:])[0])
    C = cards(series(folder))
    outdir = folder / "charts"
    for name, page in C.items():
        for p in render([page], outdir / name):
            print("wrote", p)


if __name__ == "__main__":
    main()
