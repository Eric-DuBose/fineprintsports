"""NFL single-game preview, phone-first: 5 story cards (3:4) from Eric's standard full-page game preview.

    python3 -m visual.phone.nfl_game_preview --out out/visual/nfl_game_preview

Each card opens with one bold story sentence in team color (the style of Eric's "How they play a game" page), then
the numbers or one small line chart that prove it. Away team first everywhere.
  1 The pick: matchup, kickoff and weather, Model Pick / Eric's Pick / The Betting Market split by bars.
  2 How they got here: margin of every game as a line, one per team.
  (3 How they play a game: shelved with that page, Dec 22; the code stays for reference.)
  4 Where the game is won: each offense against the other defense by league rank.
  5 Who is hot and the hidden edge.
  6 What is on the line (loss / now / win, with an arrow from loss to win) and who is missing.
Numbers are transcribed from the approved pages in /mnt/project-files/nfl-bills-bears-2026-12-19/
(v38 full page, how-they-play v1). Beta, not wired into posting.
"""
import argparse, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual.phone.nfl import card, nick   # noqa: E402
from visual.phone import nfl as _nfl   # noqa: E402

A, H = "CHI", "BUF"
INK, PAPER = "#1A1612", "#F4EFE6"
sys.path.insert(0, str(ROOT / "nfl"))
from inks import game_inks   # noqa: E402  (the one clash rule for two-team NFL graphics)
INKS = dict(zip((A, H), game_inks(A, H)))
def ink(t): return INKS.get(t) or _nfl.ink(t)


def logo(t, h=24):
    f = ROOT / "assets/logos/nfl_cut" / f"{t}.png"   # cut-out logos, no square fill
    if not f.exists():
        return _nfl.logo(t, h)
    return f'<img src="{f.as_uri()}" alt="" style="height:{h}px;width:auto;vertical-align:middle;flex:none">'


G = {
    "week": 15, "rec": {A: "11-2", H: "11-2"},
    "when": "Sat, Dec 19 · 8:20 PM ET · CBS", "sky": "Cloudy, 30°F, feels 21°",
    "math": {A: 24, H: 27}, "math_pct": (H, 58), "eric": {A: 34, H: 38}, "market": "Bills by 3", "total": 56.5,
    # margin by week, None = bye
    "log": {A: [22, -6, 20, 11, -24, 8, 6, 17, 3, None, 8, 4, 18, 6],
            H: [5, 10, 8, -3, 3, 3, None, 26, 17, 19, 17, 3, -2, 3]},
    # offense rank (EPA per play) by quarter, and how they finish (How they play a game, v1)
    "q_off": {A: [4, 22, 9, 23], H: [20, 7, 2, 1]},
    "finish": [("Led after three quarters", "10-0", "8-0"), ("Trailed after three quarters", "1-2", "3-2"),
               ("Won after trailing in the 4th", "1 of 3", "5 of 7")],
    # (stat, Bears rank, Bills rank) for each possession, away team's possession first
    "chi_ball": [("EPA per play", 11, 15), ("Passing", 13, 13), ("Running", 12, 21), ("Third downs", 5, 6), ("Red zone", 23, 11)],
    "buf_ball": [("EPA per play", 5, 4), ("Passing", 4, 3), ("Running", 11, 5), ("Third downs", 1, 3), ("Red zone", 14, 9)],
    "hot": {A: [("Offense", 11, 13), ("Defense", 5, 8), ("Special", 16, 24)],
            H: [("Offense", 4, 12), ("Defense", 15, 18), ("Special", 2, 2)]},
    "line": {A: [("NFC North title", 36, 47, 62), ("Super Bowl", 7, 8, 9)],
             H: [("AFC No. 1 seed", 56, 69, 78), ("Super Bowl", 15, 16, 17)]},
    "inj": {A: [("Colston Loveland", "TE, out", -1.0), ("Cam Lewis", "S, out", -0.9)],
            H: [("Greg Rousseau", "edge, questionable", -1.2), ("Keleki Latu", "TE, out", -0.3)]},
    "qb_change": {A: None, H: None},   # points the Model Pick takes off for a new starting QB; other positions get no number
}

CSS = """
h1{font:800 30px/1.08 Inter;letter-spacing:-.02em;margin:12px 0 6px}
.story{font:500 19px/1.38 Inter;margin:0 0 4px}
.story b{font-weight:800}
.lab{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#B4361B;margin-top:14px}
.sub{font:500 16px/1.3 Inter;margin:2px 0 6px}
.hd{display:flex;align-items:center;gap:10px;font:800 30px/1.05 Inter;letter-spacing:-.02em;margin:14px 0 4px}
.meta{font:600 18px/1.35 Inter;margin-bottom:12px}
.picks{display:grid;grid-template-columns:1fr 1fr 1fr;border-top:2px solid #1A1612;border-bottom:2px solid #1A1612;padding:12px 0}
.pc{padding:0 10px}.pc:first-child{padding-left:0}.pc+.pc{border-left:2px solid #1A1612}
.pc .k{display:block;font:800 16px Inter;letter-spacing:.04em;text-transform:uppercase;margin-bottom:6px}
.pc .s{font:800 21px/1.2 Inter}.pc .s2{font:500 16px/1.3 Inter;margin-top:6px}
.g{display:grid;align-items:baseline;padding:7px 0;font:600 19px Inter}
.g .r{text-align:right;font-weight:800}
.g .t{text-align:right;font-weight:500}
.gh{display:grid;align-items:center;font:800 16px Inter;padding:4px 0 0}
.gh span{text-align:right}
.half{display:grid;grid-template-columns:1fr 1fr;gap:0;margin-top:6px}
.half>div{padding:0 12px}.half>div:first-child{padding-left:0}.half>div+div{border-left:2px solid #1A1612;padding-right:0}
svg text{font-family:Inter,sans-serif}
"""


def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def tc(t, s=None): return f'<span style="color:{ink(t)}">{s or nick(t)}</span>'
def c(body, src): return card(body, f"NFL · week {G['week']} game preview", src).replace("</style>", CSS + "</style>", 1)


# ---------------------------------------------------------------- small line charts (SVG, 16 px text floor)
def margins_svg():
    W, Hh, L, R, T, B = 488, 330, 44, 12, 14, 30
    lo, hi = -30, 30
    x = lambda i: L + i * (W - L - R) / 13
    y = lambda v: T + (hi - v) * (Hh - T - B) / (hi - lo)
    out = [f'<svg width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}">']
    for v in (-20, 0, 20):
        lab = "0" if v == 0 else f"{v:+d}"
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-width="{1.5 if v == 0 else .5}" '
                   f'{"" if v == 0 else "stroke-dasharray=\"3,4\""}/>'
                   f'<text x="{L - 8}" y="{y(v) + 6}" text-anchor="end" font-size="16" font-weight="600" fill="{INK}">{lab}</text>')
    for i in (0, 4, 8, 13):
        anc = "start" if i == 0 else "end" if i == 13 else "middle"
        out.append(f'<text x="{x(i) - (6 if i == 0 else -6 if i == 13 else 0)}" y="{Hh - 6}" text-anchor="{anc}" font-size="16" font-weight="600" fill="{INK}">WK {i + 1}</text>')
    for t in (A, H):
        vs = [(i, v) for i, v in enumerate(G["log"][t]) if v is not None]
        out.append(f'<polyline fill="none" stroke="{ink(t)}" stroke-width="3" stroke-linejoin="round" '
                   f'points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in vs)}"/>')
        for i, v in vs:
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="5" fill="{ink(t) if v > 0 else PAPER}" stroke="{ink(t)}" stroke-width="2.5"/>')
    out.append("</svg>")
    return "".join(out)


def quarters_svg():
    W, Hh, L, R, T, B = 488, 236, 52, 52, 30, 30
    x = lambda i: L + i * (W - L - R) / 3
    y = lambda r: T + (r - 1) * (Hh - T - B) / 31
    out = [f'<svg width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}">']
    for r in (1, 16, 32):
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{y(r)}" y2="{y(r)}" stroke="{INK}" stroke-width=".5" stroke-dasharray="3,4"/>'
                   f'<text x="{L - 10}" y="{y(r) + 6}" text-anchor="end" font-size="16" font-weight="600" fill="{INK}">{ordn(r)}</text>')
    for i in range(4):
        out.append(f'<text x="{x(i)}" y="{Hh - 6}" text-anchor="middle" font-size="16" font-weight="700" fill="{INK}">Q{i + 1}</text>')
    for t in (A, H):
        rs = G["q_off"][t]
        out.append(f'<polyline fill="none" stroke="{ink(t)}" stroke-width="3" points="{" ".join(f"{x(i):.1f},{y(r):.1f}" for i, r in enumerate(rs))}"/>')
        for i, r in enumerate(rs):
            other = G["q_off"][H if t == A else A][i]
            dy = -10 if r <= other else 24
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(r):.1f}" r="5.5" fill="{ink(t)}"/>'
                       f'<text x="{x(i) + (16 if i < 3 else -12):.1f}" y="{y(r) + dy:.1f}" text-anchor="{"start" if i < 3 else "end"}" '
                       f'font-size="17" font-weight="800" fill="{ink(t)}">{ordn(r)}</text>')
    out.append("</svg>")
    return "".join(out)


def stakes_svg(rows):
    """One arrow per stake on a 0-100% scale: open dot = with a loss, filled dot = now, arrowhead = with a win."""
    W, RH = 488, 58
    x = lambda p: 8 + p * (W - 60) / 100
    Hh = RH * len(rows) + 4
    out = [f'<svg width="{W}" height="{Hh}" viewBox="0 0 {W} {Hh}"><defs>'
           + "".join(f'<marker id="a{t}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
                     f'<path d="M0,0 L10,5 L0,10 z" fill="{ink(t)}"/></marker>' for t in (A, H)) + "</defs>"]
    for j, (t, what, lo, now, win) in enumerate(rows):
        yy = 22 + j * RH
        out.append(f'<text x="0" y="{yy - 6}" font-size="17" font-weight="800" fill="{ink(t)}">{nick(t)} · {what} · now {now}%</text>'
                   f'<line x1="{x(lo)}" x2="{x(win) + 4}" y1="{yy + 14}" y2="{yy + 14}" stroke="{ink(t)}" stroke-width="3" marker-end="url(#a{t})"/>'
                   f'<circle cx="{x(lo)}" cy="{yy + 14}" r="5" fill="{PAPER}" stroke="{ink(t)}" stroke-width="2.5"/>'
                   f'<circle cx="{x(now)}" cy="{yy + 14}" r="7" fill="{ink(t)}"/>'
                   f'<text x="{x(lo) - 9}" y="{yy + 20}" text-anchor="end" font-size="16" font-weight="500" fill="{INK}">{lo}%</text>'
                   f'<text x="{x(win) + 14}" y="{yy + 20}" font-size="16" font-weight="500" fill="{INK}">{win}%</text>'
                   f'<text x="{x(now)}" y="{yy + 1}" text-anchor="middle" font-size="16" font-weight="800" fill="{ink(t)}"></text>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- cards
def cards():
    m, e = G["math"], G["eric"]
    def pick(d):   # the picked winner's score goes first (Eric, Dec 20)
        w, l = sorted(d, key=lambda t: -d[t])
        return f'<div class="s">{tc(w, f"{nick(w)} {d[w]},")}</div><div class="s">{tc(l, f"{nick(l)} {d[l]}")}</div>'
    c1 = c(f'<div class="hd">{logo(A, 44)}{tc(A)}<span style="font-weight:600;font-size:20px">at</span>{tc(H)}{logo(H, 44)}</div>'
           f'<div class="meta">{G["rec"][A]} at {G["rec"][H]} · {G["when"]}<br>{G["sky"]}</div>'
           f'<p class="story"><b>Two 11-2 teams, and everybody has Buffalo.</b> My model and the betting market both have the '
           f'Bills by about a field goal. Where we split is how many points get scored.</p>'
           f'<div class="picks" style="margin-top:12px"><div class="pc"><span class="k">Model Pick</span>{pick(m)}'
           f'<div class="s2">{nick(G["math_pct"][0])} win {G["math_pct"][1]}% of 10,000 sims</div></div>'
           f'<div class="pc"><span class="k">Eric\'s Pick</span>{pick(e)}<div class="s2">72 points: a shootout</div></div>'
           f'<div class="pc"><span class="k">The Betting Market</span><div class="s">{G["market"]}</div>'
           f'<div class="s2">Total {G["total"]}</div></div></div>'
           f'<div class="lab">Swipe for the story</div>'
           f'<div class="g" style="grid-template-columns:1fr;padding:3px 0"><span><b style="color:{ink(A)}">The Bears</b> have won eight straight.</span></div>'
           f'<div class="g" style="grid-template-columns:1fr;padding:3px 0"><span><b style="color:{ink(H)}">The Bills</b> have the No. 1 seed in reach: 78% with a win.</span></div>'
           f'<div class="g" style="grid-template-columns:1fr;padding:3px 0"><span><b>The widest gap</b> is special teams, 2nd vs 16th.</span></div>',
           "The Fine Print is not a betting service · Full preview on fineprintsports.com")

    c2 = c(f'<h1>How they got here</h1>'
           f'<p class="story"><b style="color:{ink(A)}">The Bears haven\'t lost since a 24-point loss in Green Bay.</b> '
           f'That\'s eight straight. <b style="color:{ink(H)}">The Bills lost twice, by 3 and by 2,</b> both to New England.</p>'
           f'<div class="lab">Margin of every game</div><div class="sub">Filled dot: win. Open dot: loss.</div>{margins_svg()}',
           "Weeks 1-14 · Data: nflverse")

    fin = "".join(f'<div class="g" style="grid-template-columns:1fr 78px 78px;padding:4px 0"><span>{lab}</span>'
                  f'<span class="r" style="color:{ink(A)}">{a}</span><span class="r" style="color:{ink(H)}">{h}</span></div>'
                  for lab, a, h in G["finish"])
    c3 = c(f'<h1>How they play a game</h1>'
           f'<p class="story"><b style="color:{ink(A)}">The Bears start fast and sit on it.</b> '
           f'<b style="color:{ink(H)}">The Bills get better as the game goes.</b></p>'
           f'<div class="lab">Offense by quarter</div><div class="sub">League rank in EPA per play. 1st is best.</div>{quarters_svg()}'
           f'<div class="gh" style="grid-template-columns:1fr 78px 78px;margin-top:2px"><span></span><span>{logo(A, 26)}</span><span>{logo(H, 26)}</span></div>{fin}',
           "Regular season through Week 14 · Data: nflverse play by play")

    def side(rows, lab):
        out = [f'<div class="gh" style="grid-template-columns:1fr 92px 92px"><span></span>'
               f'<span style="color:{ink(A)}">Bears {lab[0]}</span><span style="color:{ink(H)}">Bills {lab[1]}</span></div>']
        for st, a, h in rows:
            out.append(f'<div class="g" style="grid-template-columns:1fr 92px 92px;padding:4px 0"><span>{st}</span>'
                       f'<span class="r" style="color:{ink(A) if a < h else INK}">{ordn(a)}</span>'
                       f'<span class="r" style="color:{ink(H) if h < a else INK}">{ordn(h)}</span></div>')
        return "".join(out)
    c4 = c(f'<h1>Where the game is won</h1>'
           f'<p class="story"><b style="color:{ink(H)}">Buffalo\'s offense ranks top 5 on every play type but the red zone.</b> '
           f'Chicago\'s answer: the NFL\'s top third-down defense.</p>'
           f'<div class="lab">When Chicago has the ball</div>{side(G["chi_ball"], ("O", "D"))}'
           f'<div class="lab">When Buffalo has the ball</div>{side(G["buf_ball"], ("D", "O"))}',
           "League rank, 1st is best; each row's top rank in team color · Data: nflverse")

    def hot(t):
        rows = "".join(f'<div class="g" style="grid-template-columns:1fr 70px 64px;padding:5px 0"><span style="font-size:17px">{u}</span>'
                       f'<span class="r" style="color:{ink(t)}">{ordn(s)}</span><span class="t" style="font-size:17px">{ordn(l)}</span></div>'
                       for u, s, l in G["hot"][t])
        return (f'<div><div class="gh" style="grid-template-columns:1fr 70px 64px"><span style="text-align:left">{logo(t, 26)}</span>'
                f'<span>SEASON</span><span>LAST 4</span></div>{rows}</div>')
    c5 = c(f'<h1>Who is hot, and the hidden edge</h1>'
           f'<p class="story"><b style="color:{ink(H)}">Buffalo\'s offense has cooled:</b> 4th on the season, 12th over the last four games. '
           f'<b>The widest gap tonight is special teams.</b> '
           f'<span style="color:{ink(H)};font-weight:800">Bills 2nd</span>, '
           f'<span style="color:{ink(A)};font-weight:800">Bears 16th</span> and 24th lately.</p>'
           f'<div class="lab">Season rank, then the last 4 games</div><div class="half">{hot(A)}{hot(H)}</div>'
           f'<div class="lab">Two more gaps</div>'
           f'<div class="gh" style="grid-template-columns:1fr 64px 64px"><span></span><span>{logo(A, 24)}</span><span>{logo(H, 24)}</span></div>'
           f'<div class="g" style="grid-template-columns:1fr 64px 64px;padding:4px 0"><span>Red zone: Bears O, Bills D</span><span class="r" style="color:{INK}">23rd</span><span class="r" style="color:{ink(H)}">11th</span></div>'
           f'<div class="g" style="grid-template-columns:1fr 64px 64px;padding:4px 0"><span>Running: Bears O, Bills D</span><span class="r" style="color:{ink(A)}">12th</span><span class="r" style="color:{INK}">21st</span></div>',
           "League rank, 1st is best · Data: nflverse")

    rows = [(t, w, lo, now, win) for t in (A, H) for (w, lo, now, win) in G["line"][t]]
    labels = "".join(f'<div class="g" style="grid-template-columns:1fr 62px 62px 62px;padding:3px 0"><span style="color:{ink(t)};font-weight:800">{w}</span>'
                     f'<span class="t">{lo}%</span><span class="r" style="color:{ink(t)}">{now}%</span><span class="t">{win}%</span></div>'
                     for t, w, lo, now, win in rows)
    inj = "".join(f'<div class="g" style="grid-template-columns:1fr;padding:3px 0"><span><b style="color:{ink(t)}">{n}</b> '
                  f'<span style="font-size:17px">{p}</span></span></div>' for t in (A, H) for n, p, _ in G["inj"][t])
    qb = [t for t in (A, H) if G["qb_change"][t]]
    inj += (f'<div class="sub" style="margin-top:4px">{" ".join(f"New {nick(t)} starting QB: the Model Pick takes off {G["qb_change"][t]} points." for t in qb)}</div>' if qb
            else '<div class="sub" style="margin-top:4px">Both starting quarterbacks play, so the injury report doesn\'t move the Model Pick.</div>')
    c6 = c(f'<h1>What is on the line</h1>'
           f'<p class="story"><b style="color:{ink(A)}">This game swings the NFC North.</b> A Bears win lifts their title chances '
           f'from 47% to 62%. A loss drops them to 36%.</p>'
           f'<div class="sub" style="margin-top:8px">Open dot: with a loss tonight. Filled dot: now. Arrow: with a win.</div>'
           f'{stakes_svg([r for r in rows if r[1] != "Super Bowl"])}'
           f'<div class="g" style="grid-template-columns:1fr;padding:2px 0"><span><b>Super Bowl</b> with a loss, now, with a win: '
           f'{tc(A, "Bears 7%, 8%, 9%")}. {tc(H, "Bills 15%, 16%, 17%")}.</span></div>'
           f'<div class="lab" style="margin-top:4px">Injury report</div>{inj}',
           "10,000 season simulations · Full preview on fineprintsports.com")
    return [c1, c2, c4, c5, c6]   # c3 (How they play a game) is shelved with that page (Eric, Dec 22)


def main(argv=None):
    from visual.cards import render
    from visual.platforms import CARD_TALL
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    for o in render(cards(), pathlib.Path(a.out) / "phone", size=CARD_TALL, strict=False):
        print("wrote", o)


if __name__ == "__main__":
    main()
