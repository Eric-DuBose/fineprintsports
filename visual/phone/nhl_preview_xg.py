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

LOGOS = ROOT / "assets/logos/nhl"


def logo(abbr, h=26):
    """Team logo from assets/logos/nhl/<ABBR>.svg (or .png), inline as a data URI; empty when the file isn't there yet."""
    import base64
    for ext, mime in (("svg", "image/svg+xml"), ("png", "image/png")):
        f = LOGOS / f"{abbr}.{ext}"
        if f.exists():
            return (f'<img src="data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}" '
                    f'style="height:{h}px;width:auto;vertical-align:middle">')
    return ""


def eyebrow(p, C, big=False):
    """Masthead eyebrow with both teams' logos (away, then home) when the files exist."""
    la, lh = logo(p.a, 30 if big else 24), logo(p.h, 30 if big else 24)
    day = esc(C.get("day", ""))
    if la and lh:
        return f'{la}<span style="margin:0 6px">at</span>{lh}<span style="margin-left:8px">{day}</span>'
    return f"NHL {'game ' if big else ''}preview · {day}"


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
.xg tr > :first-child{width:100%}
.xg tr:not(.tm) > :nth-child(n+2){padding-left:11px;padding-right:11px}
.xg tr:not(.tm) > :last-child{padding-right:0}
.xg tr:not(.tm) > :nth-child(3), .xg tr:not(.tm) > :nth-child(4){border-left:1.5px solid #1A161255}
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


CSS_FLOW = """
.flow{margin-top:10px}
.flow .tm{font:800 22px Inter;margin:14px 0 4px}
.flow .row{display:grid;grid-template-columns:1fr 20px 1fr 20px 1fr 20px 1fr;align-items:center;border-top:2px solid #1A1612;padding-top:8px}
.flow .st{text-align:center}
.flow .lb{font:800 16px Inter;letter-spacing:.03em;white-space:nowrap;text-transform:uppercase;color:#4A4239}
.flow .n{font:800 30px/1.05 Inter;letter-spacing:-.02em}
.flow .rk{font:600 16px Inter;color:#4A4239}
.flow .l10{font:700 16px Inter}
.flow .ar{font:800 22px Inter;text-align:center;color:#7A7064}
.flow .l10{display:block;white-space:nowrap}
"""


FLOW_STEPS = [  # key, label, format, per-game value from a block of team games
    ("att", "Shot attempts", "{:.1f}", lambda g: g.ff5.mean()),
    ("hqp", "HQ share", "{:.0f}%", lambda g: 100 * g.hq5.sum() / max(g.ff5.sum(), 1)),
    ("hq", "HQ shots", "{:.1f}", lambda g: g.hq5.mean()),
    ("gl", "Goals", "{:.2f}", lambda g: g.gf5.mean()),
]


def flow_stats(teams):
    """Shots-to-goals chain at 5-on-5 for every team: season value, league rank (1 = most) and last 10."""
    import preview
    TG = preview.context()["TG"]
    out = {}
    for k, _, _, f in FLOW_STEPS:
        season = {t: f(g) for t, g in TG.groupby("team")}
        order = sorted(season, key=season.get, reverse=True)
        for t in teams:
            g = TG[TG.team == t]
            s10 = f(g.tail(10)); v = season[t]
            out.setdefault(t, {})[k] = dict(season=v, last10=s10, rank=order.index(t) + 1,
                                            trend="flat" if abs(s10 - v) <= .05 * max(abs(v), .01) else "up" if s10 > v else "down")
    return out


def flow_card(p, C, eb):
    """How each team turns the choice to shoot into goals at 5-on-5, in the order it happens: shot attempts a game,
    the share of them that are high-quality, high-quality shots a game, then goals a game. Rank and last 10 under each."""
    S = flow_stats((p.a, p.h)); body = ""
    for t in (p.a, p.h):
        cells = []
        for i, (k, lbl, fmt, _) in enumerate(FLOW_STEPS):
            m = S[t][k]
            if i:
                cells.append('<div class="ar">→</div>')
            ar, col = nhl_preview.ARROW[m["trend"]]
            cells.append(f'<div class="st"><div class="lb">{lbl}</div><div class="n" style="color:{p.ink[t]}">{fmt.format(m["season"])}</div>'
                         f'<div class="rk">{ordinal(m["rank"])} of 32</div>'
                         f'<div class="l10" style="color:{col}">{ar} {fmt.format(m["last10"])} L10</div></div>')
        body += (f'<div class="tm" style="color:{p.ink[t]}">{logo(t, 24)} {p.nm(t)}</div>'
                 f'<div class="row">{"".join(cells)}</div>')
    return shell("hockey", f'<h1>{C["v2_funnel_title"]}</h1><div class="deck">{C["v2_funnel_line"]}</div><div class="flow">{body}</div>',
                 eyebrow=eb, css=v2.CSS2 + CSS_FLOW,
                 source="5-on-5, per game · HQ: a shot with a 15%+ chance of scoring · rank 1 = most · L10: last 10 games")


CSS_ST = """
.mu{border-top:2px solid #1A1612;margin-top:12px;padding-top:6px}
.mu .hd{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#B4361B;margin-bottom:4px}
.mu .row{display:grid;grid-template-columns:1fr 44px 1fr;align-items:center}
.mu .st{text-align:center}
.mu .lb{font:800 18px Inter}
.mu .n{font:800 46px/1.05 Inter;letter-spacing:-.02em}
.mu .rk{font:600 16px Inter;color:#4A4239}
.mu .l10{font:700 17px Inter}
.mu .vs{font:700 18px Inter;color:#4A4239;text-align:center}
.mo{width:100%;border-collapse:collapse;margin-top:10px}
.mo th{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:6px 0;border-bottom:2px solid #1A1612}
.mo th:first-child{text-align:left;color:#B4361B}
.mo td{text-align:right;padding:5px 0;border-bottom:1px solid #1A161233;vertical-align:middle}
.mo td:first-child{text-align:left;font:700 20px Inter}
.mo td b{font:800 28px/1.1 Inter;display:block}
.mo td span{font:500 16px Inter;color:#4A4239}
.mo tr.tot td{border-top:2px solid #1A1612;border-bottom:none}
"""


def stat_block(p, t, k, lbl):
    m = p.T[t]["metrics"][k]
    ar = "▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼")
    return (f'<div class="st"><div class="lb" style="color:{p.ink[t]}">{lbl}</div>'
            f'<div class="n" style="color:{p.ink[t]}">{m["season"]:.0f}%</div><div class="rk">{ordinal(m["rank"])} of 32</div>'
            f'<div class="l10" style="color:{nhl_preview.ARROW[m["trend"]][1]}">{ar} {m["last10"]:.0f}% last 10</div></div>')


def kde(vals, xs, bw):
    import numpy as np
    v = np.asarray(vals)[:, None]
    return (np.exp(-.5 * ((xs[None, :] - v) / bw) ** 2)).sum(0) / (len(vals) * bw * 2.5066)


def special_card(p, C, eb):
    """Power play vs. the kill it meets, both ways, as numbers; then the league picture: how often a power play scores
    (every team's PP%) overlapping how often a kill gives one up (100 - PK%), with both teams placed on each curve."""
    import numpy as np
    a, h, T, ink = p.a, p.h, p.T, p.ink
    rows = ""
    for att, dfn in ((a, h), (h, a)):
        pp, pk = T[att]["metrics"]["pp"], T[dfn]["metrics"]["pk"]
        arr = lambda m: ("▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼"), nhl_preview.ARROW[m["trend"]][1])
        (a1, c1), (a2, c2) = arr(pp), arr(pk)
        rows += (f'<tr><td><span style="color:{ink[att]}">{p.nm(att)} PP</span></td>'
                 f'<td><b style="color:{ink[att]}">{pp["season"]:.1f}%</b><i>{ordinal(pp["rank"])}</i><span class="l" style="color:{c1}">{a1} {pp["last10"]:.0f}% L10</span></td>'
                 f'<td class="vs">vs.</td><td><span style="color:{ink[dfn]}">{p.nm(dfn)} PK</span></td>'
                 f'<td><b style="color:{ink[dfn]}">{pk["season"]:.1f}%</b><i>{ordinal(pk["rank"])}</i><span class="l" style="color:{c2}">{a2} {pk["last10"]:.0f}% L10</span></td></tr>')
    L = p.F.get("league") or {}
    svg = ""
    if L:
        ppv, pka = list(L["pp"].values()), [100 - v for v in L["pk"].values()]
        lo, hi = 8, 36; Wd, Ht, top, bot = W, 196, 26, 40
        xs = np.linspace(lo, hi, 200)
        d1, d2 = kde(ppv, xs, 1.6), kde(pka, xs, 1.6); mx = max(d1.max(), d2.max())
        X = lambda v: (v - lo) / (hi - lo) * Wd
        Y = lambda d: top + (1 - d / mx) * (Ht - top - bot)
        path = lambda d: "M" + " L".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, d))
        area = lambda d: path(d) + f" L{X(hi):.1f},{Y(0):.1f} L{X(lo):.1f},{Y(0):.1f} Z"
        el = [f'<path d="{area(d1)}" fill="{INK}" fill-opacity=".10"/>', f'<path d="{path(d1)}" fill="none" stroke="{INK}" stroke-width="2"/>',
              f'<path d="{area(d2)}" fill="{RED}" fill-opacity=".10"/>', f'<path d="{path(d2)}" fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="5 4"/>',
              f'<line x1="0" x2="{Wd}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="{GRID}"/>']
        for v in range(10, 36, 5):
            el.append(f'<text x="{X(v):.1f}" y="{Ht - 4}" text-anchor="middle" font-size="16" font-weight="600" fill="{MUTE}">{v}%</text>')
        el.append(f'<text x="0" y="16" font-size="16" font-weight="800" fill="{INK}">Solid: power plays that score</text>')
        el.append(f'<text x="{Wd}" y="16" text-anchor="end" font-size="16" font-weight="800" fill="{RED}">Dashed: kills that give one up</text>')
        marks = [(T[a]["metrics"]["pp"]["season"], d1, a, "PP"), (T[h]["metrics"]["pp"]["season"], d1, h, "PP"),
                 (100 - T[a]["metrics"]["pk"]["season"], d2, a, "PK"), (100 - T[h]["metrics"]["pk"]["season"], d2, h, "PK")]
        for v, d, t, kind in marks:
            yy = Y(np.interp(v, xs, d))
            el.append(f'<circle cx="{X(v):.1f}" cy="{yy:.1f}" r="7" fill="{ink[t]}" stroke="{PAPER}" stroke-width="2.5"/>')
        # labels beside their dots: power plays to the left, kills to the right, stacked so a close pair never touches
        for kind, side in (("PP", -1), ("PK", 1)):
            pair = sorted([(X(v), Y(np.interp(v, xs, d)), t) for v, d, t, k in marks if k == kind], key=lambda m: m[1])
            for i, (x0, y0, t) in enumerate(pair):
                yy = min(y0 for _, y0, _ in pair) - 6 + i * 20
                el.append(f'<text x="{x0 + side * 14:.1f}" y="{yy:.1f}" text-anchor="{"end" if side < 0 else "start"}" font-size="16" font-weight="800" fill="{ink[t]}">{t} {kind}</text>')
        svg = (f'<div class="k" style="margin-top:12px">How often a power play scores, all 32 teams</div>'
               f'<svg width="{Wd}" height="{Ht}" viewBox="0 0 {Wd} {Ht}">{"".join(el)}</svg>')
    body = (f'<h1>{C["v2_special_title"]}</h1><div class="deck">{C["v2_special_line"]}</div>'
            f'<table class="sp">{rows}</table>{svg}')
    return shell("hockey", body, eyebrow=eb, css=v2.CSS2 + CSS_SP,
                 source="PP: power-play goal rate · PK: kill rate; the kill curve shows 100 minus it · L10: last 10 · Data: NHL")


CSS_SP = """
.sp{width:100%;border-collapse:collapse;margin-top:4px}
.sp td{font:700 17px/1.15 Inter;padding:6px 0;border-bottom:1px solid #1A161233;white-space:nowrap;vertical-align:top}
.sp td b{font:800 26px Inter;display:block}
.sp td i{font:500 16px Inter;font-style:normal;color:#7A7064;margin-left:0}
.sp td .l{font:700 16px Inter;display:block}
.sp td.vs{color:#4A4239;font-weight:600;text-align:center;padding:14px 6px 0;vertical-align:top}
.sp td:nth-child(2),.sp td:nth-child(5){text-align:right;padding-right:6px}
"""


def months_card(p, C, eb):
    """Goals minus expected goals by month, both teams: who is finishing above or below their chances."""
    import preview, pandas as pd
    TG = preview.context()["TG"]
    G = pd.read_csv(ROOT / f"nhl/game/data/games_{p.F['season']}.csv", usecols=["game_id", "date"]).set_index("game_id").date
    rows, tot = {}, {}
    for t in (p.a, p.h):
        g = TG[TG.team == t].copy(); dt = pd.to_datetime(g.gid.map(G)); dt = dt.where(dt.dt.month != 9, dt + pd.offsets.MonthBegin(1))   # 1 Sept game joins October
        g["mon"] = dt.dt.strftime("%B"); g["ord"] = dt.dt.to_period("M")
        for (o, mon), x in g.groupby(["ord", "mon"]):
            rows.setdefault((o, mon), {})[t] = (int(x.gf.sum()), float(x.xf.sum()), len(x))
        tot[t] = (int(g.gf.sum()), float(g.xf.sum()), len(g))
    cell = lambda v: ('<td></td>' if v is None else
                      f'<td><b style="color:{UP if v[0] - v[1] >= .5 else DN if v[0] - v[1] <= -.5 else MUTE}">{v[0] - v[1]:+.1f}</b>'
                      f'<span>{v[0]} goals, {v[1]:.1f} xG</span></td>')
    tr = "".join(f'<tr><td>{mon}</td>{cell(d.get(p.a))}{cell(d.get(p.h))}</tr>' for (o, mon), d in sorted(rows.items()))
    tr += f'<tr class="tot"><td>Season</td>{cell(tot[p.a])}{cell(tot[p.h])}</tr>'
    tbl = (f'<table class="mo"><tr><th>Goals vs. chances</th><th style="color:{p.ink[p.a]}">{p.nm(p.a)}</th>'
           f'<th style="color:{p.ink[p.h]}">{p.nm(p.h)}</th></tr>{tr}</table>')
    return shell("hockey", f'<h1>{C["v2_finish_title"]}</h1><div class="deck">{C["v2_finish_line"]}</div>{tbl}',
                 eyebrow=eb, css=v2.CSS2 + CSS_ST,
                 source="Goals minus expected goals (Fine Print model) · all situations · green: scoring above the chances")


CSS_LT = """
.lt{width:100%;border-collapse:collapse;margin-top:8px}
.lt th{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;text-align:right;padding:6px 0;border-bottom:2px solid #1A1612;white-space:nowrap}
.lt th:first-child{text-align:left;color:#B4361B}
.lt td{font:600 18px Inter;text-align:right;padding:7px 0 7px 6px;border-bottom:1px solid #1A161233;white-space:nowrap}
.lt td:first-child{text-align:left;padding-left:0}
.lt td b{font:800 22px Inter}
.lt td i{font:500 16px Inter;font-style:normal;color:#7A7064;display:inline-block;width:38px;text-align:left;margin-left:5px}
"""

LITTLE_LABELS = {"blown_leads": "Losses after leading", "win_scoring_first": "Record scoring first",
                 "lead_pct": "Time spent leading", "pen_diff": "Net power plays drawn", "after_loss": "Record after a loss",
                 "p3_diff": "3rd-period goal margin", "extra_attacker_for": "Goals with goalie pulled",
                 "first5_diff": "Margin, first 5 minutes", "shg_against": "Shorthanded goals allowed",
                 "en_against": "Empty-net goals allowed", "comeback_wins": "Wins after trailing",
                 "trail_pct": "Time spent trailing", "first_goal_pct": "Games scoring first", "win_allowing_first": "Record allowing first",
                 "led_after_2": "Record leading after 2", "trailed_after_2": "Record trailing after 2", "p1_diff": "1st-period goal margin",
                 "past_reg": "Record in OT and shootouts", "one_goal": "Record in one-goal games", "shg_for": "Shorthanded goals",
                 "home": "Home record", "road": "Road record"}


def little_card(p, C, eb):
    """The little things: one line per stat, number then a quieter rank."""
    od = lambda r: "" if r is None else f"<i>{ordinal(r)}</i>"
    a, h = p.a, p.h; LA, LH = p.T[a]["little"], p.T[h]["little"]
    tb = "".join(f'<tr><td>{LITTLE_LABELS.get(k, LA[k]["label"])}</td>'
                 f'<td><b style="color:{p.ink[a]}">{LA[k]["disp"]}</b>{od(LA[k]["rank"])}</td>'
                 f'<td><b style="color:{p.ink[h]}">{LH[k]["disp"]}</b>{od(LH[k]["rank"])}</td></tr>' for k in C["little_keys"])
    return shell("hockey", f'<h1>{C["v2_little_title"]}</h1><div class="deck">{C["v2_little_line"]}</div>'
                 f'<table class="lt"><tr><th>This season</th><th style="color:{p.ink[a]}">{a}</th><th style="color:{p.ink[h]}">{h}</th></tr>{tb}</table>',
                 eyebrow=eb, css=v2.CSS2 + CSS_LT, source="League rank beside each number · records are W-L-OTL · Data: NHL")


CSS_BIG = CSS_FULL + CSS_XG + """
.xg th{font-size:18px}.xg td{font-size:21px;padding:5px 0 5px 10px}.xg td b{font-size:26px}
.xg .tm td{font-size:22px;padding:6px 0 0}.xg .rk,.xg .l10{font-size:18px}
.xg .l10{display:inline-block;min-width:92px;text-align:right;margin-left:12px}
h1{font-size:42px;margin:14px 0 6px}
.team{font-size:34px}.team small{font-size:20px}
.fp{font-size:21px;padding:8px 0;margin:10px 0 4px}
.side .v{font-size:28px;margin:2px 0 10px}.side .n{font-size:19px}
.ctx{color:#1A1612 !important;font-size:20px !important;line-height:1.35 !important;margin-top:4px}
.ctx p{margin:0 0 8px}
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
    lx, rx, top = 250, width - 270, 40
    X = lambda r: lx + (r - 1) / 31 * (rx - lx)
    pct = lambda k, v: f"{v:+.1f}" if k == "gsax" else f"{v:.1f}%"
    el = [f'<text x="{lx}" y="18" font-size="18" font-weight="700" fill="{MUTE}">Best</text>',
          f'<text x="{rx}" y="18" text-anchor="end" font-size="18" font-weight="700" fill="{MUTE}">Worst</text>',
          f'<line x1="{rx + 24}" x2="{rx + 24}" y1="4" y2="{top + len(keys) * rh}" stroke="{MUTE}" stroke-opacity=".45" stroke-width="1.5"/>',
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
            ar = m.get("arrow") or ("▬" if m["trend"] == "flat" else ("▲" if m["last10"] > m["season"] else "▼"))
            el += [f'<text x="{x - 26}" y="{y + 7}" text-anchor="end" font-size="21" font-weight="700" fill="{c}">{pct(k, m["season"])}</text>',
                   f'<text x="{x}" y="{y + 7}" text-anchor="end" font-size="18" font-weight="700" fill="{nhl_preview.ARROW[m["trend"]][1]}">{ar}</text>']
    hgt = top + len(keys) * rh - 6
    return f'<svg width="{width}" height="{hgt}" viewBox="0 0 {width} {hgt}">{"".join(el)}</svg>'


def big(p, D, C):
    a, h, T, S = p.a, p.h, p.T, p.S
    sub = lambda t: f'{T[t]["record"]} · {T[t]["pts"]} pts · {ordinal(T[t]["div_rank"])} {T[t]["division"].replace("Metropolitan", "Metro")} · Last 10: {T[t]["last10"]}'
    grid = v2_grid(p, D, cell=32)
    keys = [("ff5", "5-on-5 shot share"), ("xg5", "5-on-5 xG share"), ("gf5", "5-on-5 goal share"),
            ("hq5", "High-quality shot share"), ("pp", "Power play"), ("pk", "Penalty kill"), ("gsax", "Saves vs. expected")]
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
  <div class="side"><div class="k">Our pick</div><div class="v">{p.col(p.w, f"{p.nm(p.w)} {p.wp:.0f}%")}</div>
    <div class="k" style="margin-top:22px">Projected final score</div><div class="v">{p.final_line()}</div>
    <div class="k">What's riding on it</div>
    <div class="n ctx">{C["context"]}</div></div>
</div>
<div class="sec"><div class="k">Goals vs. expected goals, per game</div>
<table class="xg"><tr><th>Season, rank, last 10</th><th>Goals</th><th>Expected goals</th><th>Gap</th></tr>{xg_rows(p, big=True)}</table></div>
<div class="sec"><div class="k" style="margin-bottom:6px">Where they rank among 32 teams</div>{ladder_svg(p, keys, 1088, rh=39)}</div>"""
    src = f"Grid: 10,000 simulated games · ranks of 32 · ▲▼ last 10 · xG: Fine Print model · NHL data, Dec {C['through_day']}"
    return shell("hockey", body, eyebrow=eyebrow(p, C, big=True), source=src, size=FULL, css=CSS_BIG)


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
        pk = M - i == sh
        el.append(f'<text x="{gx - 10}" y="{gy + i * cell + cell / 2 + 7}" text-anchor="end" font-size="{22 if pk else 18}" font-weight="{800 if pk else 600}" fill="{ink[h] if pk else MUTE}">{M - i}</text>')
    for j in range(M + 1):
        pk = j == sa
        el.append(f'<text x="{gx + j * cell + cell / 2}" y="{gy - 10}" text-anchor="middle" font-size="{22 if pk else 18}" font-weight="{800 if pk else 600}" fill="{ink[a] if pk else MUTE}">{j}</text>')
    el.append(f'<text x="{gx + 4 * cell}" y="{gy + 8 * cell + 26}" text-anchor="middle" font-size="18" font-weight="800" fill="{ink[a]}">{p.nm(a)} goals →</text>')
    el.append(f'<text transform="translate({gx - 44},{gy + 4 * cell}) rotate(-90)" text-anchor="middle" font-size="18" font-weight="800" fill="{ink[h]}">{p.nm(h)} goals →</text>')
    wd, ht = gx + 8 * cell + 4, gy + 8 * cell + 34
    return f'<svg width="{wd}" height="{ht}" viewBox="0 0 {wd} {ht}">{"".join(el)}</svg>'


def add_team_gsax(F):
    """Team goals saved above expected: opponents' expected goals minus goals, empty nets and shootouts left out.
    Season total, last-10 total, league rank (1 = most saved), trend from per-game rate (last 10 vs. season)."""
    import preview, pregame
    sh = preview.context()["sh"]
    s = sh[(sh.season == pregame.SEASON) & ~sh.empty_net & (sh.period_type != "SO")]
    rows = []
    for gid, g in s.groupby("game_id"):
        for tm in (int(g.home_id.iloc[0]), int(g.away_id.iloc[0])):
            o = g[g.team_id != tm]
            rows.append((pregame.ID[tm], gid, o.xg.sum() - o.goal.sum()))
    import pandas as pd
    R = pd.DataFrame(rows, columns=["team", "gid", "sv"]).sort_values("gid")
    season = R.groupby("team").sv.sum(); last = R.groupby("team").tail(10).groupby("team").sv.sum()
    pg_s, pg_l = R.groupby("team").sv.mean(), R.groupby("team").tail(10).groupby("team").sv.mean()
    rank = season.rank(ascending=False, method="min").astype(int)
    for t in (F["away"], F["home"]):
        d = pg_l[t] - pg_s[t]
        F["teams"][t]["metrics"]["gsax"] = dict(label="Team goals saved above expected", season=round(float(season[t]), 1),
                                                 last10=round(float(last[t]), 1), rank=int(rank[t]), fmt="{:+.1f}",
                                                 trend="up" if d > .1 else "down" if d < -.1 else "flat",
                                                 arrow="▲" if d > .1 else "▼" if d < -.1 else "▬")


# Eric's inventory (Dec 12). Default thread: pick, xg, ladder, little. Rotate in finish, funnel, special, goalies by story.
INVENTORY = ["pick", "xg", "finish", "funnel", "ladder", "special", "goalies", "little"]
DEFAULT_THREAD = ["pick", "xg", "ladder", "little"]
ROTATING = ["finish", "funnel", "special", "goalies"]
LADDER_KEYS = [["ff5", "5-on-5 shot share"], ["xg5", "5-on-5 xG share"], ["gf5", "5-on-5 goal share"], ["hq5", "HQ shot share"],
               ["pp", "Power play"], ["pk", "Penalty kill"], ["gsax", "Saves vs. expected"]]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("folder"); ap.add_argument("--loose", action="store_true")
    ap.add_argument("--inventory", action="store_true", help="also render every card in the inventory to inventory/ with a contact sheet")
    x = ap.parse_args(argv)
    folder = pathlib.Path(x.folder); C = json.loads((folder / "copy.json").read_text())
    C.setdefault("ladder_keys", LADDER_KEYS); C.setdefault("ladder_rh", 46)
    D = v2.series(folder)
    p0 = nhl_preview.P(D["F"], C); C["eyebrow_html"] = eyebrow(p0, C)
    if "gsax" not in D["F"]["teams"][D["F"]["away"]]["metrics"]:
        add_team_gsax(D["F"])   # facts built before preview.py carried it
    p = nhl_preview.P(D["F"], C)
    S = v2.slides(D, C, show_unconfirmed=x.inventory)
    S["xg"] = xg_card(p, C, C["eyebrow_html"])
    eb = C["eyebrow_html"]
    S["funnel"] = flow_card(p, C, eb)
    S["special"] = special_card(p, C, eb)
    S["finish"] = months_card(p, C, eb)
    S["little"] = little_card(p, C, eb)
    from PIL import Image
    big_png = render([big(p, D, C)], folder / "_full", size=FULL, strict=not x.loose)[0]
    Image.open(big_png).convert("RGB").save(folder / "full.png")
    out = folder / "x_thread"; out.mkdir(exist_ok=True)
    for f in out.glob("*"): f.unlink()
    for i, post in enumerate(C["x_thread"], 1):
        for j, k in enumerate(post, 1):
            if not S.get(k):
                print("skipped", k, "(goalies need both starters confirmed)" if k == "goalies" else ""); continue
            src = render_fit(S[k], out / f"_{k}")
            Image.open(src).convert("RGB").save(out / f"post{i}_card{j}_{k}.png")
            print("post", i, "card", j, k)
    for f in out.glob("_*"): f.unlink()
    if x.inventory:
        inv = folder / "inventory"; inv.mkdir(exist_ok=True)
        for f in inv.glob("*"): f.unlink()
        names = []
        for k in INVENTORY:
            if not S.get(k): continue
            src = render_fit(S[k], inv / f"_{k}")
            Image.open(src).convert("RGB").save(inv / f"{len(names) + 1:02d}_{k}.png"); names.append(k)
        for f in inv.glob("_*"): f.unlink()
        ims = sorted(inv.glob("*.png")); cols = 4; rows = -(-len(ims) // cols)
        sheet = Image.new("RGB", (cols * 540, rows * 700), "white")
        from PIL import ImageDraw
        dr = ImageDraw.Draw(sheet)
        for i, f in enumerate(ims):
            sheet.paste(Image.open(f).resize((540, 675)), ((i % cols) * 540, (i // cols) * 700 + 25))
            dr.text(((i % cols) * 540 + 8, (i // cols) * 700 + 6), f.stem, fill="black")
        sheet.save(inv / "inventory_sheet.png")
        print("inventory", names)
        pairs(inv, folder / "x_pairs", names)


FIT_CSS = ["h1{font-size:32px}.deck{font-size:18px;line-height:1.25}",
           "h1{font-size:28px;margin-top:8px}.deck{font-size:16px;line-height:1.2;margin-bottom:6px}"]


def render_fit(page, stem):
    """Render one card strictly; if text spills off the card (a long headline or deck), tighten the title and deck and
    try again, so a wordy caption never blocks a post. Still fails loudly if the tightest version spills."""
    try:
        return render([page], stem)[0]
    except (Exception, SystemExit) as e:
        last = e
    for css in FIT_CSS:
        try:
            out = render([page.replace("</style>", css + "</style>", 1)], stem)[0]
            print(f"fit: {stem.name} rendered with tighter title/deck")
            return out
        except (Exception, SystemExit) as e:
            last = e
    raise last


PAIRS = [("pick", "little"), ("ladder", "special"), ("xg", "funnel"), ("finish", "goalies")]   # Eric, Dec 12
GAP, RULE = 48, 6   # paper gap between the two cards, and the ink rule down its middle


def pairs(inv, out, names):
    """X version: two inventory cards side by side in one image, split by a solid ink rule."""
    from PIL import Image
    out.mkdir(exist_ok=True)
    for f in out.glob("*"): f.unlink()
    have = {k: inv / f"{i + 1:02d}_{k}.png" for i, k in enumerate(names)}
    n = 0
    for a, b in PAIRS:
        if a not in have or b not in have: continue
        A, B = Image.open(have[a]).convert("RGB"), Image.open(have[b]).convert("RGB")
        w, h = A.size
        bg = A.getpixel((4, h // 2))
        im = Image.new("RGB", (2 * w + GAP, h), bg)
        im.paste(A, (0, 0)); im.paste(B, (w + GAP, 0))
        from PIL import ImageDraw
        ImageDraw.Draw(im).rectangle([w + (GAP - RULE) // 2, 40, w + (GAP + RULE) // 2 - 1, h - 41], fill="#1A1612")
        n += 1; im.save(out / f"post{n}_{a}_{b}.png"); print("pair", n, a, b)


if __name__ == "__main__":
    main()
