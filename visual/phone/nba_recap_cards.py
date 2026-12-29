"""The four phone cards of an NBA recap post, picked by Eric Dec 22 2026, in his order: score and story, where the points came from,
the biggest swings, Deserved to win. nba/recap.py draws them (--cards) from the same run as the full page, so the numbers always agree.
"""
import datetime as dt, html, math, re

from visual.cards import shell
from visual.phone.live import logo, team, CSS as BASE, PAPER, MUTE, INK
from visual.platforms import CARD_TALL

esc = lambda s: html.escape(str(s))
plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", str(s).replace("<br>", ". "))).replace("\u2011", "-").replace(" · ", ". ").strip()
CSS = BASE + """
.hd0{display:flex;align-items:center;gap:12px;font:800 21px Inter;margin:10px 0 2px;white-space:nowrap}.hd0 span.s{display:flex;align-items:center;gap:7px}
.d{font:500 18px/1.3 Inter;margin:0 0 6px}h1{margin:8px 0 4px;font-size:32px}.src{margin-top:4px}
.sw{width:100%;border-collapse:collapse;flex:1}.sw th{font:700 16px Inter;color:#4A4239;text-align:right;padding-bottom:3px}
.sw td{font:600 18px/1.2 Inter;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap}.sw th:first-child,.sw td:first-child,.sw .l{text-align:left}.sw b{font-weight:800}.sw .w{white-space:normal}
.ax{font:700 16px Inter;fill:#4A4239}.side,.lowl{font:800 16px Inter;paint-order:stroke;stroke:#F4EFE6;stroke-width:4px}
"""
ZONES = ("At the rim", "Other twos", "Corner threes", "Other threes", "Threes, spot not listed", "Free throws")
QUARTERS = ((6, "Q1"), (18, "Q2"), (30, "Q3"), (42, "Q4"))


def line_chart(pts, ct, cb, nt, nb, end, h, w=488):
    """Win chance for the winner, who is on top, filled in the color of whoever was favored."""
    X = lambda m: w * m / end; Y = lambda v: 6 + (h - 30) * (1 - v); mid = Y(.5)
    area = lambda f, c: f'<path d="M0,{mid:.1f} ' + " ".join(f"L{X(m):.1f},{Y(f(v, .5)):.1f}" for m, v in pts) + f' L{X(pts[-1][0]):.1f},{mid:.1f}Z" fill="{c}" fill-opacity=".28"/>'
    o = area(max, ct) + area(min, cb) + f'<line x1="0" x2="{w}" y1="{mid}" y2="{mid}" stroke="{INK}" stroke-opacity=".5"/>'
    o += '<polyline points="' + " ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in pts) + f'" fill="none" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round"/>'
    for m, lab in QUARTERS + (((48 + end) / 2, "OT"),) * (end > 48): o += f'<text x="{X(m):.1f}" y="{h - 3}" font-size="16" font-weight="700" fill="{MUTE}" text-anchor="middle">{lab}</text>'
    for y, n, c in ((20, nt, ct), (h - 30, nb, cb)): o += f'<text x="4" y="{y}" font-size="17" font-weight="800" fill="{c}" stroke="{PAPER}" stroke-width="4" paint-order="stroke">{esc(n)}</text>'
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">{o}</svg>'


def court(R, W, L):
    """Both halves of the floor, darker where more points came from, and each team's points by zone: (svg, {team: [(made, taken, points)]})."""
    COL, SHG = R["COL"], R["SHG"]; k = 488 / 100; hoop = 5.25; hh = 50 * k; o = ""; zs = {}
    for t, sd in ((W, 1), (L, -1)):
        S = SHG[SHG.team == t].copy(); S["spot"] = R["spot"](S)
        px = (lambda f: 3 * k + f * k) if sd == 1 else (lambda f: 97 * k - f * k); py = (lambda f: f * k) if sd == 1 else (lambda f: hh - f * k)
        o += f'<image href="data:image/png;base64,{R["heat"](S, COL[t], sd)}" x="{min(px(0), px(47)):.1f}" y="0" width="{47 * k:.1f}" height="{hh:.1f}" preserveAspectRatio="none"/>'
        ln = f'fill="none" stroke="{INK}" stroke-opacity=".55" stroke-width="1.4"'; xa = hoop + math.sqrt(23.75 ** 2 - 22 ** 2); r3 = 23.75 * k
        o += f'<path d="M{px(0):.1f},{py(3):.1f}L{px(xa):.1f},{py(3):.1f}A{r3:.1f},{r3:.1f} 0 0 1 {px(xa):.1f},{py(47):.1f}L{px(0):.1f},{py(47):.1f}" {ln}/><rect x="{min(px(0), px(19)):.1f}" y="{17 * k:.1f}" width="{19 * k:.1f}" height="{16 * k:.1f}" {ln}/>'
        box = R["pb"][R["pb"].team == t]; f = lambda *z: S[S.spot.isin(z)]; ft = int(box.ftm.sum())
        zs[t] = [(int(q.made.sum()), len(q), int((q.made * q.pts_att).sum())) for q in (f("rim"), f("two"), f("cl", "cr"), f("wl", "wr", "top"), f("unk"))] + [(ft, int(box.fta.sum()), ft)]
        if sum(z[2] for z in zs[t]) != R["SC"][t]:
            raise ValueError(f"{t}: points by zone {zs[t]} do not add up to {R['SC'][t]}")
    o += f'<rect x="{3 * k:.1f}" y="1" width="{94 * k:.1f}" height="{hh - 2:.1f}" fill="none" stroke="{INK}" stroke-width="2"/><line x1="244" x2="244" y1="0" y2="{hh:.1f}" stroke="{INK}" stroke-width="2"/>'
    return f'<svg width="488" height="{hh:.0f}" viewBox="0 0 488 {hh:.0f}" style="display:block">{o}</svg>', zs


def cards(R):
    """[(key, page, alt)] in posting order. R: the names in nba/recap.py after it has built the page."""
    W, L, COL, NICK, SC, CH, pct = (R[k] for k in "WIN LOSE COL NICK SC CH pct".split())
    D = dt.date.fromisoformat(str(R["DATE"])[:10]); day = f"NBA · {D:%b} {D.day}"; home = W == R["H"]
    n_ot = int(R["P"].period.max()) - 4; tag = f"{n_ot if n_ot > 1 else ''}OT" if n_ot > 0 else ""
    final = f"{NICK[W]} {SC[W]}, {NICK[L]} {SC[L]}" + (f" ({tag})" if tag else "")
    head = '<div class="hd0">' + "".join(f'<span class="s" style="color:{COL[t]}">{logo("nba", t, 34, 27)}{NICK[t]} {SC[t]}</span>' for t in (W, L)) + (f"<span>({tag})</span>" if tag else "") + "</div>"
    mk = lambda b, src: shell("basketball", b, eyebrow=day, css=CSS, size=CARD_TALL, source=src)
    v = CH.hwp if home else 1 - CH.hwp; end = float(max(48, CH.mins.max()))
    pts = [(0.0, R["pre_h"] if home else 1 - R["pre_h"])] + list(zip(CH.mins, v)); pts[-1] = (end, 1.0)
    chart = lambda h: line_chart(pts, COL[W], COL[L], NICK[W], NICK[L], end, h)
    big, sub = R["dtw_line"](); low = pct(R["low_w"]); deck = R["STORY"].get("deck") or ""; out = []

    big_score = '<div style="margin-top:10px">' + "".join(
        f'<div class="sc" style="color:{COL[t]}">{logo("nba", t, 58, 44)}<span>{esc(NICK[t])}{f" <small style=font-size:20px>({tag})</small>" if tag and t == W else ""}</span><span>{SC[t]}</span></div>' for t in (W, L)) + "</div>"
    best = R["pb"].sort_values("gs", ascending=False).head(3 if len(deck) < 150 else 2)
    line = lambda r: f"{int(r.PTS)} pts, {int(r.REB)} reb, {int(r.AST)} ast"
    rows = "".join(f'<tr><td style="color:{COL[r.team]}">{esc(r["name"])}</td><td style="text-align:right;font-weight:600">{line(r)}</td></tr>' for _, r in best.iterrows())
    out.append(("score", mk(
        big_score + (f'<div class="p" style="margin-top:8px">{deck}</div>' if deck else "")
        + f'<div class="sec">Win chance<i>{NICK[W]} low: {low}</i></div>{chart(118)}'
        + '<div class="sec">Deserved to win</div><div class="tm" style="gap:14px;margin-top:5px">' + (f'<span class="big">{big}</span>' if big else "")
        + f'<span class="p" style="white-space:normal;font-size:17px">{sub.split(" · Final")[0]}</span></div>'
        + f'<div class="sec">Best games</div><table class="sch" style="flex:1">{rows}</table>', "Best games ranked by Game Score"),
        f"{final}. {plain(deck)} Win chance by minute, {NICK[W]} low {low}. Deserved to win: {plain(big)} {plain(sub)}. Best games: "
        + "; ".join(f'{r["name"]} {line(r)}' for _, r in best.iterrows()) + "."))

    svg, zs = court(R, W, L)
    keep = [i for i in range(len(ZONES)) if i != 4 or zs[W][4][1] + zs[L][4][1]]   # the no-spot row only in a game that needs it
    zones, zs = [ZONES[i] for i in keep], {t: [z[i] for i in keep] for t, z in zs.items()}
    taken = lambda t, i, z: f"{z[0]} of {z[1]}" if R["TRIES_OK"][t] or zones[i] == "Free throws" else f"{z[0]}"
    cell = lambda t, i: f'<td style="text-align:right;color:{COL[t]};font-size:22px;font-weight:800">{zs[t][i][2]}</td><td style="text-align:right;font-weight:600;font-size:17px;width:92px">{taken(t, i, zs[t][i])}</td>'
    rows = "".join(f"<tr><td>{lab}</td>{cell(W, i)}{cell(L, i)}</tr>" for i, lab in enumerate(zones))
    out.append(("points", mk(
        f'{head}<div class="sec f">Where the points came from<i>darker = more points</i></div><div style="display:flex;justify-content:space-between;margin:3px 14px">{team("nba", W, NICK[W], COL[W], 21)}{team("nba", L, NICK[L], COL[L], 21)}</div>{svg}'
        f'<table class="sch" style="flex:1;margin-top:6px"><tr><td></td><td colspan="2" style="text-align:right;color:{COL[W]}">{NICK[W]}</td><td colspan="2" style="text-align:right;color:{COL[L]}">{NICK[L]}</td></tr>{rows}</table>',
        "Points, then shots made of shots taken"),
        f"{final}. Court map of where the points came from. " + " ".join(f"{NICK[t]}: " + ", ".join(f"{lab.lower()} {z[2]}" for lab, z in zip(zones, zs[t])) + "." for t in (W, L))))

    rows, said = "", []
    for _, r in R["swings"].iterrows():
        b, a = r.hwp - r.dwp, r.hwp
        if not home: b, a = 1 - b, 1 - a
        play = R["short"](r.text).replace(" makes ", " makes a ", 1)
        rows += f'<tr><td>{R["clock"](r)}</td><td class="l w"><b>{play}</b></td><td>{pct(b)} to <b style="color:{COL[W] if a > b else COL[L]}">{pct(a)}</b></td></tr>'
        said.append(f'{R["clock"](r)}, {plain(play)}, {plain(pct(b))} to {plain(pct(a))}')
    out.append(("swings", mk(
        f'{head}<h1>The biggest swings</h1><div class="d">The four plays that moved the win chance the most.</div>{chart(160)}'
        f'<table class="sw" style="margin-top:8px"><tr><th style="width:92px">Time</th><th class="l">Play</th><th style="width:130px">{NICK[W]}</th></tr>{rows}</table>', f"{NICK[W]} low: {low}"),
        f"{final}. The four biggest swings, with the {NICK[W]} win chance before and after: " + "; ".join(said) + "."))

    E = R["EXP"]; swing = f'<b>{abs(R["luck_g"]):.0f}-point</b> shooting swing to the {NICK[W] if R["luck_g"] > 0 else NICK[L]}, {R["luck_txt"]}.'
    rows = "".join(f'<tr><td style="color:{COL[t]}"><b>{NICK[t]}</b></td><td><b>{E[t]["xpts"]:.0f}</b></td><td><b>{SC[t]}</b></td><td>{100 * R["FG"][t]:.0f}%</td><td>{100 * E[t]["xfg"]:.0f}%</td></tr>' for t in (W, L))
    out.append(("deserved", mk(
        f'{head}<div class="sec">Deserved to win</div><div class="tm" style="gap:14px;margin:6px 0">' + (f'<span class="big" style="font-size:60px">{big}</span>' if big else "")
        + f'<span class="p" style="white-space:normal">{sub.replace(" · Final", "<br>Final")}</span></div>{R["replay_curve"](488, 210)}'
        f'<table class="sw" style="margin-top:6px"><tr><th></th><th>Expected</th><th>Final</th><th>FG%</th><th>Exp. FG%</th></tr>{rows}</table><div class="d" style="margin:8px 0 0">{swing}</div>', "Expected: the same shots at average shooting"),
        f"{final}. Deserved to win: {plain(big)} {plain(sub)}. Expected points: {NICK[W]} {E[W]['xpts']:.0f}, {NICK[L]} {E[L]['xpts']:.0f}. {plain(swing)}"))
    return out
