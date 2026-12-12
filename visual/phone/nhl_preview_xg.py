"""NHL single-game preview, expected-goals edition (prototype, Dec 12 2026, PIT at TBL). Posts nothing.

    OMP_NUM_THREADS=1 python3 -m visual.phone.nhl_preview_xg out/preview/2026-12-12_PIT_at_TBL

Two deliverables from one facts.json + copy.json:
  full.png        one big image (1200x1500 CSS px at 2x): pick + score grid, goals vs. expected goals, rank ladder
  x_thread/       phone cards (540x675 at 2x) grouped into a four-post X thread (copy "x_thread": [[card keys], ...])
New card "xg": goals against expected goals, for and against, season and last 10, each with league rank.
Everything else reuses visual/phone/nhl_preview_v2.py (pick, finish, funnel, ladder, special, little, goalies).
Goalies appear only when both starters are confirmed (Eric's rule). No bar, pie or donut charts. One typeface (Inter).
"""
import argparse, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
from visual.cards import shell, render   # noqa: E402
from visual.phone import nhl_preview, nhl_preview_v2 as v2   # noqa: E402
from visual.phone.nhl_preview import ordinal, esc, UP, DN, MUTE, FULL, CSS_FULL   # noqa: E402
from visual.phone.nhl_preview_charts import W, PAPER, INK, GRID, RED   # noqa: E402

CSS_XG = """
.xg{width:100%;border-collapse:collapse;margin-top:6px}
.xg th{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:4px 0;border-bottom:2px solid #1A1612;color:#4A4239}
.xg th:first-child{text-align:left}
.xg td{font:600 17px/1.15 Inter;text-align:right;padding:4px 0 4px 8px;border-bottom:1px solid #1A161233;vertical-align:top;white-space:nowrap}
.xg td:first-child{text-align:left;padding-left:0;font-weight:700}
.xg td b{font:800 22px Inter}
.xg .tm td{font:800 20px Inter;padding-top:8px;border-bottom:none}
.xg .rk{font:600 16px Inter;color:#4A4239;margin-left:4px}
.xg .l10{font:700 16px Inter;display:block}
.xg .gap b{font-size:22px}
.line{font:500 19px/1.32 Inter;margin-top:10px}
"""


def gap_color(side, g):
    """Scored more than the chances (for) or allowed fewer (against) is good."""
    good = g > 0 if side == "for" else g < 0
    return UP if good else DN if abs(g) >= .05 else MUTE


def xg_rows(p, big=False):
    """Goals vs. expected goals table rows for both teams: number, league rank, last-10 trend, and the gap."""
    out, l10 = "", ("" if big else " last 10")
    for t in (p.a, p.h):
        M = p.T[t]["metrics"]
        out += f'<tr class="tm"><td colspan="4" style="color:{p.ink[t]}">{p.nm(t)}</td></tr>'
        for side, gk, xk, lbl in (("for", "gf", "xf", "Scored / game"), ("against", "ga", "xa", "Allowed / game")):
            g, x = M[gk], M[xk]
            cell = lambda m: (f'<b style="color:{p.ink[t]}">{m["season"]:.2f}</b><span class="rk">{ordinal(m["rank"])}</span>'
                              f'<span class="l10" style="color:{nhl_preview.ARROW[m["trend"]][1]}">'
                              f'{"▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼")} {m["last10"]:.2f}{l10}</span>')
            gs, gl = g["season"] - x["season"], g["last10"] - x["last10"]
            gap = (f'<b style="color:{gap_color(side, gs)}">{gs:+.2f}</b>'
                   f'<span class="l10" style="color:{gap_color(side, gl)}">{gl:+.2f}{l10}</span>')
            out += f'<tr><td>{lbl}</td><td>{cell(g)}</td><td>{cell(x)}</td><td class="gap">{gap}</td></tr>'
    return out


def xg_card(p, C, eb):
    body = (f'<h1 style="font-size:29px">{C["xg_title"]}</h1>'
            f'<table class="xg"><tr><th>Per game</th><th>Goals</th><th>Expected</th><th>Gap</th></tr>{xg_rows(p)}</table>'
            f'<div class="line">{C["xg_line"]}</div>')
    return shell("hockey", body, eyebrow=eb, css=v2.CSS2 + CSS_XG,
                 source="Expected goals: Fine Print model, all situations · rank of 32 · gap = goals minus expected")


CSS_BIG = CSS_FULL + CSS_XG + """
.xg th{font-size:18px}.xg td{font-size:21px;padding:5px 0 5px 10px}.xg td b{font-size:26px}
.xg .tm td{font-size:22px;padding:6px 0 0}.xg .rk,.xg .l10{font-size:18px}
.xg .l10{display:inline-block;min-width:92px;text-align:right;margin-left:12px}
h1{font-size:42px;margin:14px 0 6px}
.team{font-size:34px}.team small{font-size:20px}
.fp{font-size:21px;padding:8px 0;margin:10px 0 4px}
.side .v{font-size:28px;margin:2px 0 10px}.side .n{font-size:19px}
.sec{margin-top:8px;padding-top:6px}
.cols{display:grid;grid-template-columns:auto 1fr;gap:28px;align-items:start;margin-top:10px}
.side .v{font:800 30px/1.15 Inter;margin:2px 0 12px}
.side .n{font:500 20px/1.35 Inter;color:#4A4239}
.sec{border-top:2px solid #1A1612;margin-top:12px;padding-top:8px}
svg text{font-family:Inter}
"""


def ladder_svg(p, keys, width, rh=36):
    """Compact rank ladder (the v2 design): both teams on a 1-32 line per stat, season values on the right."""
    a, h, T, ink = p.a, p.h, p.T, p.ink
    lx, rx, top = 250, width - 230, 30
    X = lambda r: lx + (r - 1) / 31 * (rx - lx)
    pct = lambda k, v: f"{v:.1f}%"
    el = [f'<text x="{lx}" y="18" font-size="18" font-weight="700" fill="{MUTE}">1st, best</text>',
          f'<text x="{rx}" y="18" text-anchor="end" font-size="18" font-weight="700" fill="{MUTE}">32nd</text>',
          f'<text x="{width - 120}" y="18" text-anchor="end" font-size="18" font-weight="800" fill="{ink[a]}">{a}</text>',
          f'<text x="{width}" y="18" text-anchor="end" font-size="18" font-weight="800" fill="{ink[h]}">{h}</text>']
    for i, (k, lbl) in enumerate(keys):
        y = top + i * rh + 16
        ma, mh = T[a]["metrics"][k], T[h]["metrics"][k]
        ra, rb = ma["rank"], mh["rank"]
        el += [f'<text x="0" y="{y + 7}" font-size="21" font-weight="700" fill="{INK}">{lbl}</text>',
               f'<line x1="{lx}" x2="{rx}" y1="{y}" y2="{y}" stroke="{GRID}" stroke-width="1"/>',
               f'<line x1="{X(ra)}" x2="{X(rb)}" y1="{y}" y2="{y}" stroke="{MUTE}" stroke-width="2"/>']
        close = abs(ra - rb) < 4
        for r, c, other in ((ra, ink[a], rb), (rb, ink[h], ra)):
            dx = 0 if not close else (-10 if r < other or (r == other and c == ink[a]) else 10)
            anc = "middle" if not close else ("end" if dx < 0 else "start")
            el += [f'<circle cx="{X(r)}" cy="{y}" r="9" fill="{c}" stroke="{PAPER}" stroke-width="2.5"/>',
                   f'<text x="{X(r) + dx}" y="{y - 13}" text-anchor="{anc}" font-size="18" font-weight="800" fill="{c}">{r}</text>']
        for m, x, c in ((ma, width - 120, ink[a]), (mh, width, ink[h])):
            ar = "▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼")
            el += [f'<text x="{x - 26}" y="{y + 7}" text-anchor="end" font-size="21" font-weight="700" fill="{c}">{pct(k, m["season"])}</text>',
                   f'<text x="{x}" y="{y + 7}" text-anchor="end" font-size="18" font-weight="700" fill="{nhl_preview.ARROW[m["trend"]][1]}">{ar}</text>']
    hgt = top + len(keys) * rh
    return f'<svg width="{width}" height="{hgt}" viewBox="0 0 {width} {hgt}">{"".join(el)}</svg>'


def big(p, D, C):
    a, h, T, S = p.a, p.h, p.T, p.S
    sub = lambda t: f'{T[t]["record"]} · {T[t]["pts"]} pts · {ordinal(T[t]["div_rank"])} {T[t]["division"].replace("Metropolitan", "Metro")} · last 10: {T[t]["last10"]}'
    grid = v2_grid(p, D, cell=37)
    keys = [("ff5", "5-on-5 shot share"), ("xg5", "5-on-5 xG share"), ("hq5", "High-quality shot share"),
            ("gf5", "5-on-5 goal share"), ("pp", "Power play"), ("pk", "Penalty kill")]
    body = f"""
<h1>{C["headline"]}</h1>
<div class="k">{esc(C["when"])}</div>
<div class="top" style="margin-top:10px">
  <div class="team" style="color:{p.ink[a]}">{p.nm(a)}<small>{sub(a)}</small></div>
  <div class="team" style="color:{p.ink[h]}">{p.nm(h)}<small>{sub(h)}</small></div>
</div>
<div class="fp"><span class="k">The Fine Print</span>{C["storyline"]}</div>
<div class="cols">
  <div>{grid}</div>
  <div class="side"><div class="k">Modeled winner</div><div class="v">{p.col(p.w, f"{p.nm(p.w)} {p.wp:.0f}%")}</div>
    <div class="k">Projected final</div><div class="v">{p.final_line()}</div>
    <div class="n">Every final in 10,000 simulated games, shaded in the winner's color. Boxed: the most common, about 1 game in {round(100 / S["most_common_pct"])}. Overtime in {100 * S["ot_share"]:.0f}%.</div>
    <div class="n" style="margin-top:12px;color:#1A1612">{C["stakes"]}</div></div>
</div>
<div class="sec"><div class="k">Goals vs. expected goals, per game</div>
<table class="xg"><tr><th>Season, rank, last 10</th><th>Goals</th><th>Expected goals</th><th>Gap</th></tr>{xg_rows(p, big=True)}</table></div>
<div class="sec"><div class="k" style="margin-bottom:6px">Where they rank among 32 teams</div>{ladder_svg(p, keys, 1088, rh=37)}</div>"""
    src = f"Rank of 32 · ▲▼ last 10 vs. season, green good · xG: Fine Print model · NHL data through Dec {C['through_day']}"
    return shell("hockey", body, eyebrow=f"NHL game preview · {esc(C['day'])}", source=src, size=FULL, css=CSS_BIG)


def v2_grid(p, D, cell):
    """The score grid from the v2 pick slide, at a bigger cell size for the full image."""
    G, S, M = D["grid"], p.S, 7
    a, h, ink, n = p.a, p.h, p.ink, S["n"]
    sh, sa = p.final
    gx, gy = 70, 28
    el = []
    mx = max(G.get(j, {}).get(i, 0) for i in range(M + 1) for j in range(M + 1) if i != j)
    for i in range(M + 1):
        for j in range(M + 1):
            hg = M - i; c = G.get(j, {}).get(hg, 0) if hg != j else 0
            x, y = gx + j * cell, gy + i * cell
            if c:
                op = .08 + .92 * (c / mx) ** .8
                el.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cell - 2}" height="{cell - 2}" rx="4" fill="{ink[h] if hg > j else ink[a]}" fill-opacity="{op:.2f}"/>')
                if 100 * c / n >= 3:
                    el.append(f'<text x="{x + cell / 2}" y="{y + cell / 2 + 7}" text-anchor="middle" font-size="18" font-weight="800" fill="{PAPER if op > .55 else INK}">{100 * c / n:.0f}%</text>')
            if hg == sh and j == sa:
                el.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="5" fill="none" stroke="{RED}" stroke-width="3"/>')
        el.append(f'<text x="{gx - 10}" y="{gy + i * cell + cell / 2 + 7}" text-anchor="end" font-size="18" font-weight="600" fill="{MUTE}">{M - i}</text>')
    for j in range(M + 1):
        el.append(f'<text x="{gx + j * cell + cell / 2}" y="{gy - 10}" text-anchor="middle" font-size="18" font-weight="600" fill="{MUTE}">{j}</text>')
    el.append(f'<text x="{gx + 4 * cell}" y="{gy + 8 * cell + 26}" text-anchor="middle" font-size="18" font-weight="800" fill="{ink[a]}">{p.nm(a)} goals →</text>')
    el.append(f'<text transform="translate({gx - 44},{gy + 4 * cell}) rotate(-90)" text-anchor="middle" font-size="18" font-weight="800" fill="{ink[h]}">{p.nm(h)} goals →</text>')
    wd, ht = gx + 8 * cell + 4, gy + 8 * cell + 34
    return f'<svg width="{wd}" height="{ht}" viewBox="0 0 {wd} {ht}">{"".join(el)}</svg>'


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--loose", action="store_true")
    x = ap.parse_args(argv)
    folder = pathlib.Path(x.folder); C = json.loads((folder / "copy.json").read_text())
    D = v2.series(folder)
    p = nhl_preview.P(D["F"], C)
    S = v2.slides(D, C)
    S["xg"] = xg_card(p, C, f"NHL preview · {C.get('day', '')}")
    from PIL import Image
    big_png = render([big(p, D, C)], folder / "_full", size=FULL, strict=not x.loose)[0]
    Image.open(big_png).convert("RGB").save(folder / "full.png")
    out = folder / "x_thread"; out.mkdir(exist_ok=True)
    for f in out.glob("*"): f.unlink()
    for i, post in enumerate(C["x_thread"], 1):
        for j, k in enumerate(post, 1):
            if not S.get(k):
                print("skipped", k, "(goalies need both starters confirmed)" if k == "goalies" else ""); continue
            src = render([S[k]], out / f"_{k}")[0]
            Image.open(src).convert("RGB").save(out / f"post{i}_card{j}_{k}.png")
            print("post", i, "card", j, k)
    for f in out.glob("_*"): f.unlink()


if __name__ == "__main__":
    main()
