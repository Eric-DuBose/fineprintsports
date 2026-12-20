"""NFL single-game preview, phone-first: 4 cards (3:4) from Eric's standard full-page game preview (Bears at Bills v37).

    python3 -m visual.phone.nfl_game_preview --out out/visual/nfl_game_preview_CHI_BUF

Card 1 the pick: matchup, kickoff, the Math, Eric and the market, and the one-line stakes.
Card 2 the matchups: each offense against the other defense by league rank (the radar's numbers as rows).
Card 3 form and the hidden edge: season rank vs last 4 games, and the three widest rank gaps.
Card 4 what is on the line and who is missing.
The score grid, the 32-team scoring chart and the game log stay on the full page (website).
Numbers are transcribed from the approved full page (/mnt/project-files/nfl-bills-bears-2026-12-19/). Beta, not wired into posting.
"""
import argparse, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual.phone.nfl import card, nick, CSS   # noqa: E402
from visual.phone import nfl as _nfl   # noqa: E402

# The full page's colors: Bears orange beside Bills blue (alternate color when the two navies clash),
# and cut-out logos (no square fill), as Eric set them on Dec 19.
INKS = {"CHI": "#C83803", "BUF": "#00338D"}
def ink(t): return INKS.get(t) or _nfl.ink(t)
def logo(t, h=24):
    f = ROOT / "assets/logos/nfl_cut" / f"{t}.png"
    if not f.exists(): return _nfl.logo(t, h)
    return f'<img src="{f.as_uri()}" alt="" style="height:{h}px;width:auto;vertical-align:middle;flex:none">'

A, H = "CHI", "BUF"
G = {
    "week": 15, "kick": "Sat, Dec 19 · 8:20 PM ET · CBS", "wx": "Cloudy, 30°F, feels 21°",
    "rec": {A: "11-2", H: "11-2"},
    "math": (H, 27, A, 24), "math_pct": 58, "eric": (H, 38, A, 34), "market": "Bills by 3", "total": 56.5,
    # (stat, Bears rank, Bills rank): away team always on the left
    "buf_ball": [("EPA per play", 5, 4), ("Passing", 4, 3), ("Running", 11, 5), ("Third downs", 1, 3), ("Red zone", 14, 9)],
    "chi_ball": [("EPA per play", 11, 15), ("Passing", 13, 13), ("Running", 12, 21), ("Third downs", 5, 6), ("Red zone", 23, 11)],
    # (unit, season rank, last 4 rank)
    "hot": {A: [("Offense", 11, 13), ("Defense", 5, 8), ("Special teams", 16, 24)],
            H: [("Offense", 4, 12), ("Defense", 15, 18), ("Special teams", 2, 2)]},
    "gaps": [("Special teams", 16, 2), ("Bears red zone offense vs Bills red zone defense", 23, 11),
             ("Bears running vs Bills run defense", 12, 21)],
    "line": {A: ("NFC North title", 36, 47, 62), H: ("AFC No. 1 seed", 56, 69, 78)},
    "line_sb": {A: (7, 8, 9), H: (15, 16, 17)},
    "inj": {A: [("Colston Loveland", "TE, out", -1.0), ("Cam Lewis", "S, out", -0.9)],
            H: [("Greg Rousseau", "pass rusher, questionable", -1.2), ("Keleki Latu", "TE, out", -0.3)]},
}

XCSS = CSS + """
.mu{display:flex;align-items:center;gap:10px;font:800 30px/1.1 Inter;letter-spacing:-.02em;margin:12px 0 2px}
.mu small{font:600 18px Inter;color:#1A1612;letter-spacing:0}
.kk{font:600 18px Inter;color:#1A1612;margin-bottom:8px}
.picks{display:grid;grid-template-columns:1fr 1fr 1fr;margin-top:10px;border-top:2px solid #1A1612;border-bottom:2px solid #1A1612;padding:10px 0}
.pc{padding:0 10px}.pc:first-child{padding-left:0}.pc+.pc{border-left:2px solid #1A1612}
.pc .k{display:block;margin-bottom:6px}.pc .s{font:800 22px/1.2 Inter}.pc .s2{font:600 16px/1.3 Inter;color:#1A1612;margin-top:6px}
.rk{border-bottom:0 !important;padding:6px 0 !important}
.rk{display:grid;grid-template-columns:1fr 72px 72px;align-items:baseline;padding:5px 0;border-bottom:1px solid #1A161226;font:600 20px Inter}
.rk b{text-align:right;font-weight:800}
.rk span.o{text-align:right;font-weight:800}
.rh{display:grid;grid-template-columns:1fr 72px 72px;font:700 16px Inter;color:#1A1612;padding:4px 0 2px}
.rh span{text-align:right}
"""


def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def c(body, src): return card(body.replace("{X}", ""), f"NFL · week {G['week']} game preview", src).replace("</style>", XCSS.replace(CSS, "") + "</style>", 1)


def cards():
    m, e = G["math"], G["eric"]
    def cell(k, x, sub):
        x = x if x[0] == A else (x[2], x[3], x[0], x[1])   # away team first
        return (f'<div class="pc"><span class="k">{k}</span><div class="s" style="color:{ink(x[0])}">{nick(x[0])} {x[1]}</div>'
                f'<div class="s" style="color:{ink(x[2])}">{nick(x[2])} {x[3]}</div><div class="s2">{sub}</div></div>')
    c1 = c(f'<h1>Two 11-2 teams, one field goal apart</h1>'
           f'<div class="mu">{logo(A, 40)}<span style="color:{ink(A)}">{nick(A)}</span><small>at</small>'
           f'<span style="color:{ink(H)}">{nick(H)}</span>{logo(H, 40)}</div>'
           f'<div class="kk">{G["kick"]}<br>{G["wx"]}</div>'
           f'<div class="picks">{cell("Model Pick", m, f"{nick(m[0])} win {G["math_pct"]}% of sims")}'
           f'{cell("Eric\'s Pick", e, "72 points: a shootout")}'
           f'<div class="pc"><span class="k">The Betting Market</span><div class="s">{G["market"]}</div>'
           f'<div class="s2">Total {G["total"]}</div></div></div>'
           f'<div class="note">Same winner, very different games. The Math sees a grind. Eric sees a shootout.</div>'
           f'<div class="sec">What a win is worth</div>'
           f'<div class="note" style="margin-top:6px">A Bears win lifts their NFC North title chances from 47% to 62%. '
           f'A Bills win lifts their chances at the AFC No. 1 seed from 69% to 78%.</div>',
           "The Fine Print is not a betting service · More on fineprintsports.com")

    def side(rows, lab):
        out = [f'<div class="rh"><span></span><span style="color:{ink(A)}">{nick(A)} {lab[0]}</span><span style="color:{ink(H)}">{nick(H)} {lab[1]}</span></div>']
        for st, a, h in rows:
            out.append(f'<div class="rk"><span>{st}</span><b style="color:{ink(A) if a < h else "#1A1612"}">{ordn(a)}</b>'
                       f'<span class="o" style="color:{ink(H) if h < a else "#1A1612"}">{ordn(h)}</span></div>')
        return "".join(out)
    c2 = c(f'<h1 style="font-size:30px">Where the game is won</h1>'
           f'<div class="deck" style="margin:0">League rank, 1st is best. The top rank in each row is in team color.</div>'
           f'<div class="sec">When Chicago has the ball</div>{side(G["chi_ball"], ("O", "D"))}'
           f'<div class="sec">When Buffalo has the ball</div>{side(G["buf_ball"], ("D", "O"))}',
           "Data: nflverse through Week 14 · More on fineprintsports.com")

    def hot(t):
        rows = "".join(f'<div class="rk"><span>{u}</span><b style="color:{ink(t)}">{ordn(s)}</b><span class="o" style="font-weight:500">{ordn(l)}</span></div>'
                       for u, s, l in G["hot"][t])
        return f'<div class="rh"><span style="text-align:left;color:{ink(t)};font-weight:800">{nick(t)}</span><span>Season</span><span>Last 4</span></div>{rows}'
    gaps = "".join(f'<div class="rk" style="grid-template-columns:1fr 60px 60px"><span style="font-size:18px">{s}</span>'
                   f'<b style="color:{ink(A) if a < b else "#1A1612"}">{ordn(a)}</b><span class="o" style="color:{ink(H) if b < a else "#1A1612"}">{ordn(b)}</span></div>'
                   for s, a, b in G["gaps"])
    c3 = c(f'<h1 style="font-size:30px">Who is hot, and the hidden edge</h1>{hot(A)}{hot(H)}'
           f'<div class="sec">Widest gaps tonight</div>'
           f'<div class="rh" style="grid-template-columns:1fr 60px 60px"><span></span><span style="color:{ink(A)}">CHI</span><span style="color:{ink(H)}">BUF</span></div>{gaps}',
           "League rank. Last 4 = rank over each team's last four games")

    def line(t):
        what, lo, now, win = G["line"][t]
        sl, sn, sw = G["line_sb"][t]
        r = lambda lab, a, b, w: (f'<div class="rk" style="grid-template-columns:1fr 64px 70px 64px"><span>{lab}</span><span class="o" style="color:#1A1612">{a}%</span>'
                                  f'<b style="color:{ink(t)}">{b}%</b><span class="o" style="color:#1A1612">{w}%</span></div>')
        return (f'<div class="rh" style="grid-template-columns:1fr 64px 70px 64px"><span style="text-align:left;color:{ink(t)};font-weight:800">{nick(t)}</span>'
                f'<span>Loss</span><span>Now</span><span>Win</span></div>{r(what, lo, now, win)}{r("Super Bowl", sl, sn, sw)}')
    inj = "".join(f'<div class="rk" style="grid-template-columns:1fr 70px"><span><b style="color:{ink(t)};text-align:left">{n}</b> <span style="color:#1A1612;font-size:18px">{p}</span></span>'
                  f'<b>{v:+.1f}</b></div>' for t in (A, H) for n, p, v in G["inj"][t])
    c4 = c(f'<h1 style="font-size:30px">What is on the line</h1>'
           f'<div class="deck" style="margin:0">Each team\'s chances today, and where they go with a loss or a win.</div>'
           f'{line(A)}{line(H)}<div class="sec">Who moves the needle</div>'
           f'<div class="deck" style="margin:4px 0 0;font-size:18px">Points of win chance his team loses without him.</div>{inj}',
           "10,000 season simulations · More on fineprintsports.com")
    return [c1, c2, c3, c4]


def main(argv=None):
    from visual.cards import render
    from visual.platforms import CARD_TALL
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    for o in render(cards(), pathlib.Path(a.out) / "phone", size=CARD_TALL):
        print("wrote", o)


if __name__ == "__main__":
    main()
