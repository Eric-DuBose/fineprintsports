"""NHL single-game preview (prototype): one full-detail image plus phone-first cards, from nhl/game/preview.py facts.

    python3 -m visual.phone.nhl_preview out/preview/2026-12-10_BOS_at_TBL/facts.json --copy <copy.json>

copy.json holds the hand-written lines (headline, storyline, time/TV, standings stakes); every number comes from facts.
Full detail: 1200x1500 CSS px at 2x (2400x3000, the house 4:5). Cards: 540x675 at 2x (visual/cards.py, 16 px floor).
One typeface (Inter); the logo wordmark is part of the logo. No charts: numbers, league ranks and last-10 arrows.
Prototype: not wired into posting.
"""
import argparse, html, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD   # noqa: E402

build.PANEL_BG = "#F4EFE6"
FULL = {"w": 1200, "h": 1500, "scale": 2, "min_font": 18}
MUTE, UP, DN = "#4A4239", "#1D7A3A", "#B4361B"
ARROW = {"up": ("▲", UP), "down": ("▼", DN), "flat": ("▬", MUTE)}


def ordinal(r):
    return f"{r}{'th' if 10 <= r % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(r % 10, 'th')}"


def esc(s):
    return html.escape(str(s))


class P:
    def __init__(self, F, C):
        self.F, self.C = F, C
        self.a, self.h = F["away"], F["home"]
        ca, ch = build.team_inks(self.a, self.h)
        self.ink = {self.a: ca, self.h: ch}
        self.T, self.G, self.S = F["teams"], F["goalies"], F["sim"]
        ph = self.S["model_home_win"]
        self.w = self.h if ph >= .5 else self.a
        self.wp = 100 * max(ph, 1 - ph)
        # Eric, Dec 13: the projected final is one seeded draw from the sims the modeled winner wins, not the modal score
        if "pick_final" in self.S:
            sh, sa = map(int, self.S["pick_final"].split("-"))
        else:   # facts files from before the draw: the modeled winner's most common score
            sh, sa = map(int, self.S["most_common"].split("-"))
            if (sh > sa) != (self.w == self.h):
                sh, sa = map(int, self.S["winner_top"].split("-"))
        self.final = (sh, sa)

    def nm(self, t):
        return esc(self.T[t]["name"])

    def col(self, t, s):
        return f'<span style="color:{self.ink[t]}">{s}</span>'

    def final_line(self):
        sh, sa = self.final
        hi, lo = (self.h, sh), (self.a, sa)
        if sa > sh: hi, lo = lo, hi
        return f'{self.col(hi[0], f"{self.nm(hi[0])} {hi[1]}")}, {self.col(lo[0], f"{self.nm(lo[0])} {lo[1]}")}'

    def h2h(self):
        """(this season's meetings, last season's, streak length, streak team). Seasons from facts["season"]."""
        cur = self.F.get("season") or max(x["season"] for x in self.F["h2h"])
        this = [g for g in self.F["h2h"] if g["season"] == cur]
        last = [g for g in self.F["h2h"] if g["season"] == cur - 10001]
        streak, t0 = 0, None
        for g in reversed(self.F["h2h"]):
            if t0 is None: t0 = g["winner"]
            if g["winner"] != t0: break
            streak += 1
        return this, last, streak, t0

    def h2h_lead(self):
        this, last, streak, team = self.h2h()
        first = "<b>First meeting this season.</b> " if not this else ""
        if streak >= 2:
            return f"{first}{esc(self.T[team]['name'])} has won the last {streak}."
        return first.strip()

    def score_line(self, g):
        T = self.T
        return (f'{esc(T[g["away"]]["name"])} {g["ag"]} at {esc(T[g["home"]]["name"])} {g["hg"]}'
                + (f' ({g["decision"]})' if g["decision"] != "REG" else ""))

    def metric_cell(self, t, k, size):
        m = self.T[t]["metrics"][k]
        # the arrow shows which way the number moved; the colour shows whether that is good (green) or bad (red)
        c = ARROW[m["trend"]][1]
        ar = "▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼")
        f = m["fmt"]
        return (f'<b style="color:{self.ink[t]}">{f.format(m["season"])}</b><span class="rk">{ordinal(m["rank"])}</span>'
                f'<br><span class="l10" style="color:{c}">{ar} {f.format(m["last10"])} last 10</span>')


CSS_FULL = """
body{font-size:20px}
.card{padding:34px 56px 24px}
.mh .wm{font-size:30px}.mh .eb{font-size:22px}
.src,.ft{font-size:20px}
h1{font:800 46px/1.06 Inter;letter-spacing:-.02em;margin:18px 0 8px}
.k{font:800 20px Inter;letter-spacing:.08em;text-transform:uppercase;color:#B4361B}
.top{display:grid;grid-template-columns:1fr 1fr;gap:36px;margin-top:6px}
.team{font:800 38px/1.05 Inter;letter-spacing:-.02em}
.team small{display:block;font:600 22px/1.4 Inter;color:#4A4239;letter-spacing:0;margin-top:4px}
.fp{border-top:2px solid #1A1612;border-bottom:1px solid #1A161244;padding:10px 0;margin:12px 0 6px;font:500 23px/1.35 Inter}
.fp .k{margin-right:10px}
.pick{display:grid;grid-template-columns:1fr 1fr;gap:36px;padding:10px 0 14px;border-bottom:2px solid #1A1612}
.pick .v{font:800 30px/1.15 Inter;margin-top:2px}
.pick .n{font:500 19px/1.3 Inter;color:#4A4239;margin-top:4px}
table.st{width:100%;border-collapse:collapse;margin-top:12px}
.st th{font:800 20px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:6px 0;border-bottom:2px solid #1A1612}
.st th:first-child{text-align:left;color:#B4361B}
.st td{font:600 22px/1.12 Inter;text-align:right;padding:3px 0;border-bottom:1px solid #1A161233;vertical-align:top}
.st td:first-child{text-align:left;font-weight:700}
.st td b{font-weight:800;font-size:25px}
.rk{font:600 20px Inter;color:#4A4239;margin-left:8px}
.l10{font:700 19px Inter}
.two{display:grid;grid-template-columns:1.15fr 1fr;gap:40px;margin-top:14px}
.gl{font:500 20px/1.35 Inter}
.gl .nm{font:800 25px Inter}
.gl div{margin-bottom:8px}
.hh{font:500 20px/1.4 Inter}
.hh b{font-weight:800}
"""

CSS_CARD = """
.team{font:800 34px/1.05 Inter;letter-spacing:-.02em}
.team small{display:block;font:600 18px/1.35 Inter;color:#4A4239;letter-spacing:0;margin-top:2px}
.at{font:600 18px Inter;color:#4A4239;margin:4px 0}
.big{font:800 30px/1.15 Inter;margin:2px 0 4px}
.line{font:500 20px/1.35 Inter;margin-top:10px}
.line b{font-weight:800}
.box{border-top:2px solid #1A1612;padding-top:10px;margin-top:14px}
table.st{width:100%;border-collapse:collapse;margin-top:6px}
.st th{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:4px 0;border-bottom:2px solid #1A1612}
.st th:first-child{text-align:left;color:#B4361B}
.st td{font:600 20px/1.2 Inter;text-align:right;padding:6px 0;border-bottom:1px solid #1A161233;vertical-align:top}
.st td:first-child{text-align:left;font-weight:700}
.st td b{font-weight:800;font-size:22px}
.rk{font:600 16px Inter;color:#4A4239;margin-left:5px}
.l10{font:700 16px Inter}
.st td+td{white-space:nowrap;padding-left:10px}
.gk{padding:10px 0;border-bottom:1px solid #1A161233}
.gk .nm{font:800 26px Inter}
.gk .row{font:500 20px/1.4 Inter}
.sc{display:grid;grid-template-columns:1fr auto;font:600 26px Inter;padding:12px 0;border-bottom:1px solid #1A161233}
.line.roomy{font-size:24px;margin-top:22px}
tr.roomy td{font-size:24px;padding:16px 0}
tr.roomy td b{font-size:34px}
tr.roomy .l10{font-size:20px}
tr.roomy .rk{font-size:20px}
.gk{padding:18px 0}
.gk .nm{font-size:30px}
.gk .row{font-size:22px;margin-top:4px}
"""

STAT_ROWS = [("gf", "Goals for / game"), ("ga", "Goals against / game"), ("pp", "Power play %"), ("pk", "Penalty kill %"),
             ("xg5", "5-on-5 expected goals share %"), ("gf5", "5-on-5 goal share %"), ("xf", "Expected goals made / game"),
             ("xa", "Expected goals allowed / game")]


def full(p):
    F, C, a, h, S = p.F, p.C, p.a, p.h, p.S
    T = p.T
    sub = lambda t: (f'{T[t]["record"]} · {T[t]["pts"]} pts · {ordinal(T[t]["div_rank"])} in {T[t]["division"]}'
                     f'<br>Last 10: {T[t]["last10"]}')
    rows = "".join(f'<tr><td>{lbl}</td><td>{p.metric_cell(a, k, 0)}</td><td>{p.metric_cell(h, k, 0)}</td></tr>'
                   for k, lbl in STAT_ROWS)
    gk = ""
    for t in (a, h):
        g = p.G[t]
        gk += (f'<div><span class="nm" style="color:{p.ink[t]}">{esc(g["name"])}</span><br>'
               f'Goals saved above expected: <b>{g["gsax"]:+.1f}</b> ({ordinal(g["rank"]) + " of " + str(g["of"]) if g["rank"] else "unranked, under 8 games"})<br>'
               f'Last 10 starts: <b style="color:{UP if g["last10_gsax"] > 0 else DN}">{g["last10_gsax"]:+.1f}</b> · '
               f'save % {f'{g["sv"]:.3f}'.lstrip('0')} · {g["gp"]} games</div>')
    this, last, _, _ = p.h2h()
    last = last[:max(0, 4 - len(this))] if len(this) < 3 else []   # at most 4 score lines: the box must fit the page
    ls = ""
    if this: ls += "<b>This season</b><br>" + "<br>".join(p.score_line(g) for g in this) + "<br>"
    if last: ls += "<b>Last season</b><br>" + "<br>".join(p.score_line(g) for g in last)
    body = f"""
<h1>{C["headline"]}</h1>
<div class="k">{esc(C["when"])}</div>
<div class="top" style="margin-top:12px">
  <div class="team" style="color:{p.ink[a]}">{p.nm(a)}<small>{sub(a)}</small></div>
  <div class="team" style="color:{p.ink[h]}">{p.nm(h)}<small>{sub(h)}</small></div>
</div>
<div class="fp"><span class="k">The Fine Print</span>{C["storyline"]}</div>
<div class="pick">
  <div><div class="k">Modeled winner</div><div class="v">{p.col(p.w, f"{p.nm(p.w)} {p.wp:.0f}%")}</div>
       <div class="n">{C["stakes"]}</div></div>
  <div><div class="k">Projected final</div><div class="v">{p.final_line()}</div>
       <div class="n">Most common score where our pick wins, in 10,000 simulated games. Overtime in {100 * S["ot_share"]:.0f}% of them.</div></div>
</div>
<table class="st"><tr><th>This season</th><th style="color:{p.ink[a]}">{p.nm(a)}</th><th style="color:{p.ink[h]}">{p.nm(h)}</th></tr>{rows}</table>
<div class="two">
  <div class="gl"><div class="k" style="margin-bottom:8px">In net (likely starters)</div>{gk}</div>
  <div class="hh"><div class="k" style="margin-bottom:8px">Head to head</div>
    {p.h2h_lead()}<br>{ls}</div>
</div>"""
    src = f"Rank of 32 teams · ▲▼ last 10 vs. season · Expected goals: Fine Print model · Data: NHL through Dec {C['through_day']}"
    return shell("hockey", body, eyebrow=f"NHL game preview · {esc(C['day'])}", source=src, size=FULL, css=CSS_FULL)


def cards(p):
    F, C, a, h, S, T = p.F, p.C, p.a, p.h, p.S, p.T
    eb = f"NHL preview · {esc(C['day'])}"
    sub = lambda t: f'{T[t]["record"]} · {T[t]["pts"]} pts · last 10: {T[t]["last10"]}'
    c1 = shell("hockey", f"""
<h1 style="font-size:34px">{C["headline_card"]}</h1>
<div class="k">{esc(C["when"])}</div>
<div style="margin-top:10px"><div class="team" style="color:{p.ink[a]}">{p.nm(a)}<small>{sub(a)}</small></div>
<div class="at">at</div><div class="team" style="color:{p.ink[h]}">{p.nm(h)}<small>{sub(h)}</small></div></div>
<div class="box"><div class="k">Modeled winner</div><div class="big">{p.col(p.w, f"{p.nm(p.w)} {p.wp:.0f}%")}</div>
<div class="k" style="margin-top:6px">Projected final</div><div class="big">{p.final_line()}</div></div>
<div class="line">{C["storyline_card"]}</div>""", eyebrow=eb,
               source=f"Projected final: most common score where our pick wins, in 10,000 simulated games",
               css=CSS_CARD)

    def table(keys, title, roomy=False):
        rows = "".join(f'<tr{" class=roomy" if roomy else ""}><td>{lbl}</td><td>{p.metric_cell(a, k, 1)}</td><td>{p.metric_cell(h, k, 1)}</td></tr>'
                       for k, lbl in keys)
        return (f'<h1 style="font-size:32px">{title}</h1><table class="st"><tr><th>This season</th>'
                f'<th style="color:{p.ink[a]}">{p.nm(a)}</th><th style="color:{p.ink[h]}">{p.nm(h)}</th></tr>{rows}</table>')
    c2 = shell("hockey", table([("pp", "Power play %"), ("pk", "Penalty kill %")], C["card2_title"], roomy=True)
               + f'<div class="line roomy">{C["card2_line"]}</div>',
               eyebrow=eb, source="Rank of 32 · ▲▼ last 10 vs. season", css=CSS_CARD)
    c3 = shell("hockey", table([("xg5", "5-on-5 expected goals share %"), ("gf5", "5-on-5 goal share %"),
                                ("xf", "Expected goals made"), ("xa", "Expected goals allowed")], C["card3_title"])
               + f'<div class="line">{C["card3_line"]}</div>',
               eyebrow=eb, source="Rank of 32 · ▲▼ last 10 vs. season · Fine Print model", css=CSS_CARD)
    gk = ""
    for t in (a, h):
        g = p.G[t]
        gk += (f'<div class="gk"><div class="nm" style="color:{p.ink[t]}">{esc(g["name"])}</div>'
               f'<div class="row">Saved <b>{g["gsax"]:+.1f}</b> goals vs. expected · {ordinal(g["rank"]) + " of " + str(g["of"]) if g["rank"] else str(g["gp"]) + " games"}</div>'
               f'<div class="row">Last 10 starts: <b style="color:{UP if g["last10_gsax"] > 0 else DN}">{g["last10_gsax"]:+.1f}</b> · save % {f'{g["sv"]:.3f}'.lstrip('0')}</div></div>')
    c4 = shell("hockey", f'<h1 style="font-size:32px">{C["card4_title"]}</h1>{gk}<div class="line roomy">{C["card4_line"]}</div>',
               eyebrow=eb, source="Likely starters, not confirmed · goalies with 8+ games", css=CSS_CARD)
    this, last, _, _ = p.h2h()
    sc = ""
    for lbl, gs in (("This season", this), ("Last season", last[:max(0, 5 - len(this))])):
        if gs:
            sc += f'<div class="k" style="margin-top:8px">{lbl}</div>' + "".join(f'<div class="sc"><span>{p.score_line(g)}</span><span></span></div>' for g in gs)
    c5 = shell("hockey", f'<h1 style="font-size:32px">{C["card5_title"]}</h1>{sc}<div class="line roomy">{C["card5_line"]}</div>',
               eyebrow=eb, source="Data: NHL", css=CSS_CARD)
    named = {"hook": c1, "special": c2, "play": c3, "goalies": c4, "h2h": c5}
    return [named[k] for k in C.get("order", ["hook", "h2h", "special", "play", "goalies"])]



def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("facts"); ap.add_argument("--copy", required=True); ap.add_argument("--out")
    ap.add_argument('--loose', action='store_true')
    x = ap.parse_args(argv)
    F = json.loads(pathlib.Path(x.facts).read_text()); C = json.loads(pathlib.Path(x.copy).read_text())
    p = P(F, C)
    out = pathlib.Path(x.out or pathlib.Path(x.facts).parent)
    outs = render([full(p)], out / "full", size=FULL, strict=not x.loose) + render(cards(p), out / "phone", strict=not x.loose)
    for o in outs: print("wrote", o)


if __name__ == "__main__":
    main()
