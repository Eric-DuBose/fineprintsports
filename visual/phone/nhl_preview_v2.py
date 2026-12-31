"""NHL single-game preview v2 (prototype): a chart carousel that tells one story across every slide. Posts nothing.

    OMP_NUM_THREADS=1 python3 -m visual.phone.nhl_preview_v2 out/preview/2026-12-10_BOS_at_TBL

Slides (Eric's Dec 10 picks): hook + prediction, every simulated final (A), goals vs. chances for both teams (B),
shots -> chances -> goals at 5-on-5 (C), power play vs. kill both ways (D), goalies with confirmed starters only (E),
the little things (situational records), rank ladder (F), then the full image. copy.json carries the order ("carousel")
and each slide's headline and line (v2_<slide>_title / _line); the Storyteller writes them as one story.
The goalie slide is left out unless both starters are confirmed, unless --show-unconfirmed (prototype review only).
"""
import argparse, json, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
import build   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.phone.nhl_preview_charts import Plot, CSS, W, PAPER, INK, MUTE, GRID, RED, esc   # noqa: E402
from visual.phone import nhl_preview   # noqa: E402

ORDER = ["pick", "ladder", "finish", "special", "little"]   # default five; copy.json "carousel" picks per game
INVENTORY = ["pick", "ladder", "finish", "funnel", "special", "goalies", "little", "h2h", "hook", "grid", "full"]
CSS2 = CSS + """
.tbl{width:100%;border-collapse:collapse;margin-top:8px}
.tbl th{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:6px 0;border-bottom:2px solid #1A1612}
.tbl th:first-child{text-align:left;color:#B4361B}
.tbl td{font:700 19px/1.15 Inter;text-align:right;padding:6px 0 6px 8px;border-bottom:1px solid #1A161233;white-space:nowrap}
.tbl td:first-child{text-align:left;font-weight:600;white-space:normal;padding-left:0;font-size:19px}
.tbl td b{font-weight:800;font-size:22px}
.gk{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:4px}
.gk div{font:500 17px/1.35 Inter}
.gk .nm{font:800 22px Inter;display:block;margin-bottom:2px}
.gk b{font-weight:800}
.tag{font:700 16px Inter;color:#B4361B}
"""


def series(folder):
    import preview, pregame
    F = json.loads((folder / "facts.json").read_text())
    X = preview.context(); TG, sh = X["TG"], X["sh"]
    out = {"F": F, "teams": {}, "goalies": {}}
    for t in (F["away"], F["home"]):
        g = TG[TG.team == t].sort_values("gid")
        out["teams"][t] = dict(diff=(g.gf.cumsum() - g.xf.cumsum()).tolist())
    s = sh[(sh.season == pregame.SEASON) & ~sh.empty_net & sh.goalie_id.notna() & (sh.period_type != "SO")]
    for t, gk in F["goalies"].items():
        if not gk: out["goalies"][t] = []; continue   # no goalie to show: the card is left out
        gg = s[s.goalie_id == gk["pid"]].groupby("game_id").agg(xga=("xg", "sum"), ga=("goal", "sum")).sort_index()
        out["goalies"][t] = (gg.xga - gg.ga).cumsum().tolist()
    S = F["sim"]
    en = {int(k): {int(a): b for a, b in v.items()} for k, v in S["en_by_margin"].items()}
    hg, ag, hw, dec = preview.sim(S["lam_home"], S["lam_away"], S["n"], np.random.default_rng(S["seed"]), S["tie_infl"], en)
    out["grid"] = pd.crosstab(pd.Series(hg, name="h"), pd.Series(ag, name="a")).to_dict()
    return out


def end_labels(p, items):
    """Direct labels at line ends, pushed apart so they never overlap (items: (x, y, text, color))."""
    items = sorted(items, key=lambda i: -i[1])
    ys = [p.Y(i[1]) for i in items]
    for k in range(1, len(ys)):
        if ys[k] - ys[k - 1] < 24: ys[k] = ys[k - 1] + 24
    for (x, y, s, c), yy in zip(items, ys):
        p.el.append(f'<text x="{p.X(x) + 10}" y="{yy + 6}" font-size="18" font-weight="800" fill="{c}">{s}</text>')


def slides(D, C, show_unconfirmed=False):
    F = D["F"]; a, h = F["away"], F["home"]; T = F["teams"]
    ca, ch = build.team_inks(a, h); ink = {a: ca, h: ch}
    nm = {t: T[t]["name"] for t in (a, h)}
    eb = C.get("eyebrow_html") or f"NHL preview · {C.get('day', '')}"
    txt = lambda k, d: (C.get(f"v2_{k}_title", d[0]), C.get(f"v2_{k}_line", d[1]))
    page = lambda k, d, body, src: shell("hockey", f'<h1>{txt(k, d)[0]}</h1><div class="deck">{txt(k, d)[1]}</div>{body}',
                                         eyebrow=eb, source=src, css=CSS2)
    out = {}
    P = nhl_preview.P(F, C)
    classic = dict(zip(C.get("order", ["hook", "h2h", "special", "play", "goalies"]), nhl_preview.cards(P)))
    out["hook"] = classic.get("hook")
    S = F["sim"]; mA, mH = T[a]["metrics"], T[h]["metrics"]

    # A: every simulated final (also on the combined pick slide)
    G = D["grid"]; n = S["n"]; M = 7
    sh, sa = P.final

    def grid_svg(cell, gx=70, gy=26, fs=16):
        el = []
        mx = max(G.get(j, {}).get(i, 0) for i in range(M + 1) for j in range(M + 1) if i != j)
        for i in range(M + 1):
            for j in range(M + 1):
                hgoals = M - i; c = G.get(j, {}).get(hgoals, 0) if hgoals != j else 0
                x, y = gx + j * cell, gy + i * cell
                if c:
                    op = .08 + .92 * (c / mx) ** .8
                    el.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cell - 2}" height="{cell - 2}" rx="4" fill="{ink[h] if hgoals > j else ink[a]}" fill-opacity="{op:.2f}"/>')
                    if 100 * c / n >= 3:
                        el.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 6}" text-anchor="middle" font-size="{fs}" font-weight="800" fill="{PAPER if op > .55 else INK}">{100 * c / n:.0f}%</text>')
                if hgoals == sh and j == sa:
                    el.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="5" fill="none" stroke="{RED}" stroke-width="3"/>')
            pk = M - i == sh   # the projected final score pops on the axis
            el.append(f'<text x="{gx - 10}" y="{gy + i * cell + cell / 2 + 6}" text-anchor="end" font-size="{20 if pk else 16}" font-weight="{800 if pk else 600}" fill="{ink[h] if pk else MUTE}">{M - i}</text>')
        for j in range(M + 1):
            pk = j == sa
            el.append(f'<text x="{gx + j * cell + cell / 2}" y="{gy - 10}" text-anchor="middle" font-size="{20 if pk else 16}" font-weight="{800 if pk else 600}" fill="{ink[a] if pk else MUTE}">{j}</text>')
        el.append(f'<text x="{gx + 4 * cell}" y="{gy + 8 * cell + 22}" text-anchor="middle" font-size="16" font-weight="800" fill="{ink[a]}">{esc(nm[a])} goals →</text>')
        el.append(f'<text transform="translate({gx - 40},{gy + 4 * cell}) rotate(-90)" text-anchor="middle" font-size="16" font-weight="800" fill="{ink[h]}">{esc(nm[h])} goals →</text>')
        wd = gx + 8 * cell + 4
        return f'<svg width="{wd}" height="{gy + 8 * cell + 28}" viewBox="0 0 {wd} {gy + 8 * cell + 28}">{"".join(el)}</svg>'

    pw = round(100 * max(S["model_home_win"], 1 - S["model_home_win"]))
    out["grid"] = page("grid", (f"{esc(nm[P.w])} wins {pw} of every 100",
                                f"Every final in 10,000 simulated games. Darker means more often. Boxed: our projected final, {P.final_line()}."),
                       grid_svg(50), f"Fine Print model · {esc(nm[P.w])} wins {P.wp:.0f}% · shading in the winner's color")
    # hook + grid on one slide: the story headline, the pick, and every simulated final
    rec = lambda t: f'{esc(nm[t])} {T[t]["record"]}'
    side = (f'<div style="flex:1;padding-left:6px"><div class="k">Our pick</div>'
            f'<div style="font:800 23px/1.15 Inter;color:{ink[P.w]}">{esc(nm[P.w])}<br>{P.wp:.0f}%</div>'
            f'<div class="k" style="margin-top:34px">Projected final score</div>'
            f'<div style="font:800 21px/1.25 Inter;white-space:nowrap">{P.final_line().replace(", ", "<br>")}</div>'
            f'</div>')
    out["pick"] = shell("hockey", f'<h1 style="font-size:29px;margin-top:10px">{C.get("headline_card", "")}</h1><div class="k">{rec(a)} at {rec(h)} · {esc(C.get("when", "").split(" · ")[1] if " · " in C.get("when", "") else "")}</div>'
                        f'<div class="deck" style="margin-top:4px;font-size:18px;line-height:1.25">{C.get("v2_pick_line", C.get("storyline_card", ""))}</div>'
                        f'<div style="display:flex;align-items:flex-start;margin-top:2px">{grid_svg(36, gx=62, gy=24, fs=16)}{side}</div>',
                        eyebrow=eb, source="Every final in 10,000 simulated games · boxed: projected final · shaded in the winner's color", css=CSS2)

    # B: goals minus expected goals, running, both teams
    ds = {t: D["teams"][t]["diff"] for t in (a, h)}
    g = max(len(v) for v in ds.values()); vals = [v for t in ds for v in ds[t]] + [0]
    lo, hi = np.floor(min(vals) / 5) * 5, np.ceil(max(vals) / 5) * 5
    p = Plot(W, 380, 1, g, lo, hi, pad=(10, 172, 28, 46))
    p.hgrid(list(range(int(lo), int(hi) + 1, 5)), "{:+g}", ref=0)
    for t in (a, h):
        xs = list(range(1, len(ds[t]) + 1)); p.line(xs, ds[t], ink[t], 3); p.dot(len(ds[t]), ds[t][-1], ink[t])
    end_labels(p, [(len(ds[t]), ds[t][-1], f"{esc(nm[t])} {ds[t][-1]:+.1f}", ink[t]) for t in (a, h)])
    p.xlabel(1, "Game 1", "start"); p.xlabel(g, f"Game {g}", "end")
    out["finish"] = page("finish", ("Who turns chances into goals", "Goals scored minus the goals their chances usually produce, added up game by game. Above zero means finishing better than the chances."),
                         p.svg(), "Expected goals: Fine Print model · all situations · shootouts left out")

    # C: shots -> chances -> goals, 5-on-5 share
    keys = [("ff5", "Shots"), ("xg5", "Chances"), ("gf5", "Goals")]
    vals = [T[t]["metrics"][k]["season"] for t in (a, h) for k, _ in keys]
    lo, hi = min(40, np.floor(min(vals) / 5) * 5), max(60, np.ceil(max(vals) / 5) * 5)
    p = Plot(W, 360, -.3, 2.3, lo, hi, pad=(14, 10, 30, 46))
    p.hgrid(list(range(int(lo), int(hi) + 1, 5)), "{:g}%", ref=50)
    for t in (a, h):
        ys = [T[t]["metrics"][k]["season"] for k, _ in keys]
        p.line([0, 1, 2], ys, ink[t], 3)
        other = [T[a if t == h else h]["metrics"][k]["season"] for k, _ in keys]
        for x, y, o in zip([0, 1, 2], ys, other):
            p.dot(x, y, ink[t]); p.label(x, y, f"{y:.0f}%", ink[t], dx=0, dy=(-12 if y >= o else 26), size=17, anchor="middle")
    legend = "".join(f'<span style="color:{ink[t]};font:800 18px Inter;margin-right:18px">● {esc(nm[t])}</span>' for t in (a, h))
    for x, (_, lbl) in enumerate(keys): p.xlabel(x, lbl)
    out["funnel"] = page("funnel", ("From the puck to the net", "5-on-5 share of shot attempts, of scoring chances, and of goals. Holding the puck only matters if it turns into chances, and chances into goals."),
                         f'<div>{legend}</div>' + p.svg(), "5-on-5 · unblocked shot attempts · chances: Fine Print expected goals · ranks on the ladder slide")

    # D: power play vs kill, both ways
    def mini(att, dfn, x0):
        pp, pk = T[att]["metrics"]["pp"], T[dfn]["metrics"]["pk"]
        q = Plot(232, 330, 0, 1, 0, 100, pad=(40, 54, 30, 50))
        for v in (0, 50, 100):
            q.el.append(f'<line x1="{q.X(0)}" x2="{q.X(1)}" y1="{q.Y(v)}" y2="{q.Y(v)}" stroke="{GRID}" stroke-width="1"/>')
        for m, c in ((pp, ink[att]), (pk, ink[dfn])):
            q.line([0, 1], [m["season"], m["last10"]], c, 3); q.dot(0, m["season"], c); q.dot(1, m["last10"], c)
            q.label(0, m["season"], f"{m['season']:.0f}%", c, dx=-8, dy=6, size=16, anchor="end", weight=700)
            q.label(1, m["last10"], f"{m['last10']:.0f}%", c, dx=8, dy=7, size=19)
        q.el.append(f'<text x="0" y="16" font-size="16" font-weight="800" fill="{ink[att]}">{att} PP</text>')
        q.el.append(f'<text x="232" y="16" text-anchor="end" font-size="16" font-weight="800" fill="{ink[dfn]}">vs. {dfn} PK</text>')
        q.xlabel(0, "Season"); q.xlabel(1, "Last 10")
        return f'<g transform="translate({x0},0)">{"".join(q.el)}</g>'
    svg = f'<svg width="{W}" height="330" viewBox="0 0 {W} 330">{mini(a, h, 0)}{mini(h, a, 256)}</svg>'
    out["special"] = page("special", ("Power play vs. penalty kill, both ways", "Each side's power play against the kill it meets tonight, season and last 10 games."),
                          svg, "PP: power play % · PK: penalty kill % · Data: NHL")

    # E: goalies, confirmed starters only
    gk = F["goalies"]
    if all(gk.get(t) for t in (a, h)):   # Eric (Dec 12): expected starters are fine, labeled "Expected starter"
        gs = D["goalies"]; g = max(len(v) for v in gs.values()); vals = [v for t in gs for v in gs[t]] + [0]
        lo, hi = np.floor(min(vals) / 5) * 5, np.ceil(max(vals) / 5) * 5
        p = Plot(W, 270, 1, g, lo, hi, pad=(10, 172, 28, 46))
        p.hgrid(list(range(int(lo), int(hi) + 1, 5)), "{:+g}", ref=0)
        for t in (a, h):
            xs = list(range(1, len(gs[t]) + 1)); p.line(xs, gs[t], ink[t], 3); p.dot(len(gs[t]), gs[t][-1], ink[t])
        end_labels(p, [(len(gs[t]), gs[t][-1], f"{esc(gk[t]['name'].split()[-1])} {gs[t][-1]:+.1f}", ink[t]) for t in (a, h)])
        p.xlabel(1, "Start 1", "start"); p.xlabel(g, f"Start {g}", "end")
        rows = "".join(
            f'<div><span class="nm" style="color:{ink[t]}">{esc(gk[t]["name"])}</span>'
            f'{gk[t]["ga"]} goals allowed in {gk[t]["gp"]} games<br>Save % <b>{gk[t]["sv"]:.3f}</b>'.replace("0.", ".", 1)
            + f'<br>Saved <b>{gk[t]["gsax"]:+.1f}</b> vs. expected'
            + (f'<br><span class="tag">Expected starter</span>' if not gk[t].get("confirmed") else "") + '</div>'
            for t in (a, h))
        out["goalies"] = page("goalies", ("The goalies", "Goals saved compared with an average goalie facing the same shots, added up start by start."),
                              p.svg() + f'<div class="gk">{rows}</div>', "Fine Print expected goals model · empty nets and shootouts left out")
    else:
        out["goalies"] = None

    # little things: the rows where one team is extreme or the two are far apart (copy "little_keys" overrides)
    LA, LH = T[a]["little"], T[h]["little"]
    def interest(k):
        ra, rb = LA[k]["rank"] or 16, LH[k]["rank"] or 16
        return max(abs(ra - 16.5), abs(rb - 16.5)) + abs(ra - rb) / 2
    pool = [k for k in LA if k not in ("home", "road")]
    drop = {"trail_pct": "lead_pct", "win_allowing_first": "win_scoring_first"}
    ranked = sorted(pool, key=interest, reverse=True)
    pickk = C.get("little_keys") or [k for k in ranked if not (k in drop and ranked.index(drop[k]) < ranked.index(k))][:7]
    od = lambda r: "" if r is None else f'<span style="font:600 16px Inter;color:{MUTE}"> {r}{"th" if 10 <= r % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(r % 10, "th")}</span>'
    fmt = lambda k, v: v["disp"].replace("-0-", "-", 1) if k == "past_reg" and v["disp"].split("-")[1] == "0" else v["disp"]
    tb = "".join(f'<tr><td>{LA[k]["label"]}</td><td style="color:{ink[a]}"><b>{fmt(k, LA[k])}</b>{od(LA[k]["rank"])}</td>'
                 f'<td style="color:{ink[h]}"><b>{fmt(k, LH[k])}</b>{od(LH[k]["rank"])}</td></tr>' for k in pickk)
    out["little"] = page("little", ("The little things", "Numbers from this season you won't find in the standings."),
                         f'<table class="tbl"><tr><th>This season</th><th style="color:{ink[a]}">{esc(nm[a])}</th><th style="color:{ink[h]}">{esc(nm[h])}</th></tr>{tb}</table>',
                         "League rank beside each number · records are W-L-OTL · Data: NHL")
    out["h2h"] = classic.get("h2h")

    # F: rank ladder
    keys = [tuple(k) for k in C["ladder_keys"]] if C.get("ladder_keys") else [("gf", "Goals for / gm"), ("ga", "Goals against / gm"), ("xf", "xG for / gm"), ("xa", "xG against / gm"),
            ("ff5", "5-on-5 shot share"), ("xg5", "5-on-5 xG share"), ("hq5", "HQ shot share"),
            ("pp", "Power play"), ("pk", "Penalty kill")]
    vals = C.get("ladder_values", True)   # value columns at the right edge: the number beside the rank, no clutter on the ladder
    rh = C.get("ladder_rh", 40); top = 40; lx = 172; rx = W - (160 if vals else 18)
    fmtv = lambda k, v: (f"{v:+.1f}" if k == "gsax" else f"{v:.1f}" if k in ("pp", "pk", "ff5", "xg5", "hq5", "gf5") else f"{v:.2f}")
    X = lambda r: lx + (r - 1) / 31 * (rx - lx)
    el = [f'<text x="{lx}" y="20" font-size="16" font-weight="700" fill="{MUTE}">Best</text>',
          f'<text x="{rx}" y="20" text-anchor="end" font-size="16" font-weight="700" fill="{MUTE}">Worst</text>',
          ]
    if vals:   # rule between the ladder and the value columns
        el.append(f'<line x1="{rx + 20}" x2="{rx + 20}" y1="4" y2="{top + (len(keys) - 1) * rh + 34}" stroke="{MUTE}" stroke-opacity=".45" stroke-width="1.5"/>')
    if vals:
        el += [f'<text x="{W - 72}" y="20" text-anchor="end" font-size="16" font-weight="800" fill="{ink[a]}">{a}</text>',
               f'<text x="{W}" y="20" text-anchor="end" font-size="16" font-weight="800" fill="{ink[h]}">{h}</text>']
    for i, (k, lbl) in enumerate(keys):
        y = top + i * rh + 18; ra, rb = mA[k]["rank"], mH[k]["rank"]
        el += [f'<text x="0" y="{y + 6}" font-size="18" font-weight="700" fill="{INK}">{lbl}</text>',
               f'<line x1="{lx}" x2="{rx}" y1="{y}" y2="{y}" stroke="{GRID}" stroke-width="1"/>',
               f'<line x1="{X(ra)}" x2="{X(rb)}" y1="{y}" y2="{y}" stroke="{MUTE}" stroke-width="2"/>']
        close = abs(ra - rb) < 4
        for r, c, other in ((ra, ink[a], rb), (rb, ink[h], ra)):
            dx = 0 if not close else (-9 if r < other or (r == other and c == ink[a]) else 9)
            anc = "middle" if not close else ("end" if dx < 0 else "start")
            el += [f'<circle cx="{X(r)}" cy="{y}" r="8" fill="{c}" stroke="{PAPER}" stroke-width="2.5"/>',
                   f'<text x="{X(r) + dx}" y="{y - 13}" text-anchor="{anc}" font-size="16" font-weight="800" fill="{c}">{r}</text>']
        if vals:
            sfx = "%" if k in ("pp", "pk", "ff5", "xg5", "hq5", "gf5") else ""
            el += [f'<text x="{W - 72}" y="{y + 6}" text-anchor="end" font-size="18" font-weight="700" fill="{ink[a]}">{fmtv(k, mA[k]["season"])}{sfx}</text>',
                   f'<text x="{W}" y="{y + 6}" text-anchor="end" font-size="18" font-weight="700" fill="{ink[h]}">{fmtv(k, mH[k]["season"])}{sfx}</text>']
    hh = top + len(keys) * rh + 4
    el += [f'<circle cx="{lx + 6}" cy="{hh}" r="7" fill="{ink[a]}"/><text x="{lx + 20}" y="{hh + 6}" font-size="17" font-weight="800" fill="{ink[a]}">{esc(nm[a])}</text>',
           f'<circle cx="{lx + 140}" cy="{hh}" r="7" fill="{ink[h]}"/><text x="{lx + 154}" y="{hh + 6}" font-size="17" font-weight="800" fill="{ink[h]}">{esc(nm[h])}</text>']
    out["ladder"] = page("ladder", ("Where they stand among 32 teams", "League rank this season. The closer to the left, the better."),
                         f'<svg style="flex-shrink:0" width="{W}" height="{hh + 16}" viewBox="0 0 {W} {hh + 16}">{"".join(el)}</svg>',
                         "xG: expected goals (Fine Print model) · HQ: 5-on-5 shots with a 15%+ chance")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--show-unconfirmed", action="store_true")
    x = ap.parse_args(argv)
    folder = pathlib.Path(x.folder); C = json.loads((folder / "copy.json").read_text())
    S = slides(series(folder), C, x.show_unconfirmed)
    outdir = folder / "v2"; outdir.mkdir(exist_ok=True)
    for f in outdir.glob("*"): f.unlink()
    from PIL import Image
    n = 0
    for k in C.get("carousel", ORDER):
        if k == "full":
            src = folder / "full_1.png"
        elif S.get(k):
            src = render([S[k]], outdir / f"_{k}")[0]
        else:
            print("skipped", k); continue
        n += 1
        Image.open(src).convert("RGB").resize((1080, 1350), Image.LANCZOS).save(outdir / f"slide_{n}_{k}.jpg", quality=90)
        print("slide", n, k)


if __name__ == "__main__":
    main()
