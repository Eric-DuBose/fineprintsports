"""NHL Tonight, phone-first: a 3-card set built from the same day config as the full graphic.

    python3 -m visual.phone.nhl_tonight configs/tonight_2026-12-10.py --out out/visual/nhl_tonight_2026-12-10
    (--published "MTL=62.1,..." pins the modeled-winner numbers to the ones already posted, for a fair before/after)

Card 1 the slate: every game on one line, modeled winner in its team color.
Card 2 Game of the Night: the two teams stacked (home on the bottom), modeled winner, four stats with league rank
       and last-10 trend, and the standings line from the config.
Card 3 the night's three numbers (the strip on the full graphic).
Prototype: not wired into posting.
"""
import argparse, html, importlib.util, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual.cards import shell, render   # noqa: E402

CSS = """
.slate{margin-top:4px}
.g{display:grid;grid-template-columns:62px 1fr auto;align-items:baseline;padding:8px 0;border-bottom:1px solid #1A161233;font:500 20px Inter}
.g .t{font-weight:700}
.g .m b{font-weight:700}
.g .w{font-weight:800;text-align:right}
.g.gotn{background:#E9E1D2;margin:0 -8px;padding:6px 8px}
.leg{display:flex;justify-content:space-between;font:700 16px Inter;color:#4A4239;padding:6px 0 2px;border-bottom:2px solid #1A1612}
.teams{margin:8px 0 2px}
.tm{display:flex;align-items:baseline;justify-content:space-between;font:800 32px/1.05 Inter;letter-spacing:-.02em}
.tm small{font:600 18px Inter;color:#4A4239;letter-spacing:0}
.at{font:600 16px/1 Inter;color:#4A4239;margin:0}
.mw{font:800 22px Inter;margin:8px 0 4px;display:flex;justify-content:space-between;align-items:baseline}
.st{width:100%;border-collapse:collapse;margin-top:4px}
.st th{font:700 16px Inter;color:#4A4239;text-align:right;padding:4px 0;border-bottom:2px solid #1A1612}
.st th:first-child{text-align:left}
.st td{font:600 20px Inter;text-align:right;padding:5px 0;border-bottom:1px solid #1A161233}
.st td:first-child{text-align:left;font-weight:700}
.st td b{font-weight:800}
.st .rk{font-weight:600;color:#4A4239;font-size:16px;margin-left:4px}
.up{color:#1D7A3A}.dn{color:#B4361B}.fl{color:#4A4239}
.line{font:500 18px/1.3 Inter;margin-top:8px}
.line b{font-weight:800}
.big3{display:flex;flex-direction:column;gap:18px;margin-top:22px}
.n{display:grid;grid-template-columns:130px 1fr;align-items:center;gap:16px}
.n b{font:800 84px/1 Inter;color:#B4361B;letter-spacing:-.03em;text-align:center}
.n span{font:500 24px/1.25 Inter}
.n span strong{font-weight:800}
"""


def load(cfg):
    spec = importlib.util.spec_from_file_location("tonight_cfg", cfg)
    m = importlib.util.module_from_spec(spec)
    src = pathlib.Path(cfg).read_text().replace("pathlib.Path(__file__).parent", f'pathlib.Path("{ROOT}")')
    exec(compile(src.split('\nif __name__ == "__main__":')[0], str(cfg), "exec"), m.__dict__)
    return m


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def ordinal(r):
    return f"{r}{'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def build_cards(m, published=None):
    G = [list(g) for g in m.GAMES]
    if published:
        for g in G:
            if g[1] in published:
                g[4] = published[g[1]]
    teams, inks = m.teams, m.inks
    name = lambda a: html.escape(teams[a]["name"])
    date_long = m.DATE_LONG

    def winner(g):
        a, h, hp = g[0], g[1], g[4]
        if hp is None:
            return None, None
        w, p = (h, hp) if hp >= 50 else (a, 100 - hp)
        return w, p

    # --- card 1: slate
    rows = []
    for g in G:
        a, h, tm = g[0], g[1], g[2]
        w, p = winner(g)
        ca, ch = inks(a, h); col = {a: ca, h: ch}
        wtxt = f'<span style="color:{col[w]}">{name(w)} {p:.0f}%</span>' if w else "n/a"
        cls = "g gotn" if f"{a}@{h}" in m.GOTN else "g"
        rows.append(f'<div class="{cls}"><span class="t">{tm}</span><span class="m">{name(a)} at <b>{name(h)}</b></span>'
                    f'<span class="w">{wtxt}</span></div>')
    head = strip_tags(m.HEADLINE)
    c1 = shell("hockey", f'<h1>{html.escape(head)}</h1>'
                         f'<div class="leg"><span>{len(G)} games · times ET</span><span>Modeled winner</span></div>'
                         f'<div class="slate">{"".join(rows)}</div>',
               eyebrow=f"NHL tonight · {date_long.split(',')[0]}", source="Win chance: Fine Print model", css=CSS)

    # --- card 2: Game of the Night
    key = sorted(m.GOTN)[0]; a, h = key.split("@")
    g = next(x for x in G if x[0] == a and x[1] == h)
    ca, ch = inks(a, h)
    w, p = winner(g)
    sub = lambda t: f'{teams[t]["pts"]} pts · {ordinal(teams[t]["rank"])} in {teams[t]["division"]}'
    stats = [("gf", "Goals for / gm", "{:.2f}", False), ("ga", "Goals against / gm", "{:.2f}", True),
             ("pp", "Power play %", "{:.1f}", False), ("pk", "Penalty kill %", "{:.1f}", False)]

    def cell(k, fmt, low, t, c):
        cls, arrow = m.trend(k, t, low)
        cls = {"up": "up", "down": "dn"}.get(cls, "fl")
        return (f'<b style="color:{c}">{fmt.format(m._ST[t][k][0])}</b><span class="rk">{ordinal(m.rank(k, t, low))}</span>'
                f'<br><span class="{cls}" style="font-size:16px;font-weight:700">{arrow} {fmt.format(m._ST[t][k][1])} last 10</span>')
    trs = "".join(f'<tr><td>{lbl}</td><td>{cell(k, f, lo, a, ca)}</td><td>{cell(k, f, lo, h, ch)}</td></tr>'
                  for k, lbl, f, lo in stats)
    ifs = g[5] if isinstance(g[5], list) else [g[5]]
    note = g[7]
    body2 = (f'<div class="k" style="margin-top:14px">Game of the Night · {g[2]} ET · {g[3]}</div>'
             f'<div class="teams"><div class="tm" style="color:{ca}">{name(a)}<small>{sub(a)}</small></div>'
             f'<div class="at">at</div><div class="tm" style="color:{ch}">{name(h)}<small>{sub(h)}</small></div></div>'
             f'<div class="mw"><span class="k">Modeled winner</span><span style="color:{ca if w == a else ch}">{name(w)} {p:.0f}%</span></div>'
             f'<table class="st"><tr><th>This season</th><th style="color:{ca}">{name(a)}</th><th style="color:{ch}">{name(h)}</th></tr>{trs}</table>'
             f'<div class="line">{note}</div>')
    c2 = shell("hockey", body2, eyebrow=f"NHL tonight · {date_long.split(',')[0]}",
               source="Rank of 32 teams · ▲▼ last 10 vs. season", css=CSS)

    # --- card 3: the night in three numbers
    n3 = "".join(f'<div class="n"><b>{n}</b><span>{t}</span></div>' for n, t in m.STATS)
    c3 = shell("hockey", f'<h1>Tonight in three numbers</h1><div class="big3">{n3}</div>',
               eyebrow=f"NHL tonight · {date_long.split(',')[0]}", source="Data: NHL", css=CSS)
    return [c1, c2, c3]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--out", required=True)
    ap.add_argument("--published", help="HOME=pct,... home win chances exactly as posted")
    a = ap.parse_args(argv)
    pub = dict((k, float(v)) for k, v in (x.split("=") for x in a.published.split(","))) if a.published else None
    m = load(a.config)
    outs = render(build_cards(m, pub), pathlib.Path(a.out) / "phone")
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
