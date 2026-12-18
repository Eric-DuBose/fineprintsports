"""NBA recap, phone-first: lead cards built from the recap's facts file, posted ahead of the full graphic.

    python3 -m visual.phone.nba_recap "graphics/nba/2026-12-08/401937080.json" --out out/visual/nba_recap_SA_MEM

Card 1 the story: final score (home team on the bottom), quarter by quarter, records, and the recap's own deck.
Card 2 deserved to win: final score next to the points each team's shots were worth, plus the biggest runs.
The full graphic stays as the last image for anyone who wants every detail.
Prototype: not wired into posting.
"""
import argparse, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nba"))
from teams import team_inks   # noqa: E402
from visual.cards import shell, render   # noqa: E402

CSS = """
.sc{margin:14px 0 6px}
.row{display:grid;grid-template-columns:1fr repeat(4,40px) 80px;align-items:baseline;padding:4px 0;border-bottom:1px solid #1A161226}
.row.h{border-bottom:2px solid #1A1612;font:700 16px Inter;color:#4A4239;padding:0 0 4px}
.row.h span{text-align:right}
.nm{font:800 34px/1.1 Inter;letter-spacing:-.02em}
.nm small{display:block;font:600 16px Inter;color:#4A4239;letter-spacing:0}
.q{font:600 20px Inter;text-align:right;color:#4A4239}
.f{font:800 40px Inter;text-align:right}
.deck{font:500 21px/1.35 Inter;margin-top:14px}
.tb{width:100%;border-collapse:collapse;margin:10px 0 4px}
.tb th{font:700 16px Inter;color:#4A4239;text-align:right;border-bottom:2px solid #1A1612;padding:4px 0}
.tb th:first-child{text-align:left}
.tb td{font:800 30px Inter;text-align:right;padding:8px 0;border-bottom:1px solid #1A161226}
.tb td:first-child{text-align:left;font-size:24px}
.v{font:800 26px/1.2 Inter;margin-top:12px}
.sub{font:500 19px/1.35 Inter;margin-top:6px}
.runs{margin-top:6px}
.run{display:grid;grid-template-columns:70px 1fr;font:600 20px Inter;padding:6px 0;border-bottom:1px solid #1A161226}
.run b{font-weight:800}
"""


def teams_from(d):
    m = re.search(r"Recap (\w+) at (\w+)", d.get("png", ""))
    return m.group(1), m.group(2)


def build_cards(d):
    f = d["facts"]
    a, h = teams_from(d)
    ca, ch = team_inks(a, h)
    col = {a: ca, h: ch}
    nick = f["nick"]
    qa, qh = f["line_scores"][a].split("|"), f["line_scores"][h].split("|")
    nq = len(qa)
    qlab = [f"Q{i}" if i <= 4 else f"OT{i - 4 if i > 5 else ''}" for i in range(1, nq + 1)]
    cols = f"1fr repeat({nq},40px) 80px"
    hdr = f'<div class="row h" style="grid-template-columns:{cols}"><span></span>' + "".join(f"<span>{q}</span>" for q in qlab) + "<span>F</span></div>"
    line = lambda t, qs: (f'<div class="row" style="grid-template-columns:{cols}"><span class="nm" style="color:{col[t]}">{html.escape(nick[t])}'
                          f'<small>{f["records"][t]}</small></span>' + "".join(f'<span class="q">{q}</span>' for q in qs) +
                          f'<span class="f" style="color:{col[t]}">{f["score"][t]}</span></div>')
    kick = "Game of the Night" if f.get("gotn") else "NBA final"
    w, l = f["win"], f["lose"]
    b1 = (f'<h1 style="font-size:30px">{html.escape(f["kicker"])}</h1>'
          f'<div class="sc">{hdr}{line(a, qa)}{line(h, qh)}</div>'
          f'<div class="deck">{html.escape(f["deck"])}</div>')
    date = f["date"]
    c1 = shell("basketball", b1, eyebrow=f"{kick} · {_md(date)}", source="Data: ESPN · Every shot and the win-chance swings: fineprintsports.com", css=CSS)

    ex = f["expected_points"]
    dw = max(ex, key=ex.get)
    margin = abs(ex[a] - ex[h])
    verdict = (f'On the shots they took, the {html.escape(nick[dw])} by {margin:.0f}.' if margin >= 1
               else "On the shots they took, a dead heat.")
    sub = (f'The {html.escape(nick[w])} won and their shots earned it.' if dw == w else
           f'The {html.escape(nick[l])} took the better shots and still lost.')
    tr = lambda t: (f'<tr><td style="color:{col[t]}">{html.escape(nick[t])}</td><td style="color:{col[t]}">{f["score"][t]}</td>'
                    f'<td>{ex[t]:.1f}</td></tr>')
    runs = []
    for r in f.get("biggest_runs", [])[:3]:
        m = re.match(r"(\S+) (\w+) (Q\d|OT\d?) (\S+) to (Q\d|OT\d?) (\S+)", r)
        if m:
            sc, t, q1, t1, q2, t2 = m.groups()
            when = f"{q1} {t1} to {t2}" if q1 == q2 else f"{q1} {t1} to {q2} {t2}"
            runs.append(f'<div class="run"><b>{sc}</b><span><b style="color:{col.get(t, "#1A1612")}">{html.escape(nick.get(t, t))}</b> · {when}</span></div>')
    b2 = (f'<h1 style="font-size:30px">Did the winner deserve it?</h1>'
          f'<table class="tb"><tr><th></th><th>Final</th><th>What their shots were worth</th></tr>{tr(a)}{tr(h)}</table>'
          f'<div class="v">{verdict}</div><div class="sub">{sub} Each shot is valued at what shots of its type '
          f'and distance scored this season.</div>'
          f'<div class="k" style="margin-top:16px">Biggest runs</div><div class="runs">{"".join(runs)}</div>')
    c2 = shell("basketball", b2, eyebrow=f"{kick} · {_md(date)}", source="Model: The Fine Print · Data: ESPN play-by-play · More: fineprintsports.com", css=CSS)
    return [c1, c2]


def _md(iso):
    import datetime as dt
    d = dt.date.fromisoformat(iso)
    return f"{d:%b} {d.day}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("facts")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    d = json.load(open(a.facts))
    outs = render(build_cards(d), pathlib.Path(a.out) / "phone")
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
