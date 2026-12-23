"""The four phone cards of an NHL recap post, picked by Eric Dec 22 2026, in his order: Deserve to win, where they scored, the
chances, every shot in order. nhl/game/recap.py draws them (--cards) from the same run as the full page, so the numbers always agree.
"""
import html, re

from visual.cards import shell
from visual.phone.live import logo, CSS as BASE, PAPER, MUTE, INK
from visual.platforms import CARD_TALL

esc = lambda s: html.escape(str(s))
CSS = BASE + """
.hd0{display:flex;align-items:center;gap:10px;font:800 21px Inter;margin:10px 0 2px;white-space:nowrap}.hd0 span.s{display:flex;align-items:center;gap:7px}
h1{margin:8px 0 6px;font-size:32px}
.src{margin-top:auto;padding-top:4px}.sw{width:100%;border-collapse:collapse;margin-top:4px}.sw th{font:700 16px Inter;color:#4A4239;text-align:right;padding-bottom:3px}
.sw td{font:600 18px/1.1 Inter;padding:0;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap}.sw th:nth-child(-n+2),.sw td:nth-child(-n+2){text-align:left}.sw b{font-weight:800}
"""
CHANCES = """
.cx{flex:1;display:flex;flex-direction:column;justify-content:space-between;padding-bottom:6px}.ch{display:grid;grid-template-columns:66px 74px 1fr 74px 66px;align-items:center;font:600 17px Inter;height:32px}.ch b{text-align:center;font-weight:800;white-space:nowrap;letter-spacing:-.02em}.ch span{text-align:center;white-space:nowrap;letter-spacing:-.02em}.ch i{font:700 17px/26px Inter;text-align:center;border-radius:4px}
.hd2{height:24px}.hd2 span{font-size:16px;color:#4A4239}.gt{font:800 16px Inter;text-align:center;margin-top:3px}.cg{border-top:2px solid #1A1612;padding-top:2px}.r-fo{grid-template-columns:66px 94px 1fr 94px 66px}.r-imp{letter-spacing:-.03em}
.hd2 span:first-child,.hd2 span:last-child{letter-spacing:-.04em}.hd2 span:last-child{justify-self:end}
"""
SHORT = {"Faceoff win impact": "Faceoff impact", "High-quality chances": "Best chances", "Off. zone time (est.)": "Offensive zone"}


def shots(R, pitch=72):
    """Every shot in order: one lane per period, away team above the line and home team below."""
    F, A, H, AC, HC = (R[k] for k in "F A H AC HC".split())
    x0, x1, y, o, off = 40, 488, 4, "", 14
    for lab, a, b in [("1st", 0, 20), ("2nd", 20, 40), ("3rd", 40, 60)] + ([("OT", 60, 65)] if F["ot"] else []):
        yc = y + pitch / 2; X = lambda m: min(x0 + (x1 - x0) * (m - a) / 20, x1 - 9)   # a shot at the horn stays whole
        for s, t, e in R["PPS"]:
            lo, hi = max(s, a), min(e, b)
            if hi > lo: o += f'<rect x="{X(lo):.1f}" y="{yc-28}" width="{X(hi)-X(lo)+9*(hi == b != 65):.1f}" height="56" fill="{HC if t == H else AC}" fill-opacity=".12"/>'
        o += (f'<line x1="0" x2="488" y1="{y}" y2="{y}" stroke="{INK}" stroke-opacity=".4"/>' if a else "") + f'<text x="0" y="{yc+6}" font-size="17" font-weight="800" fill="{INK}">{lab}</text><line x1="{x0}" x2="{x1 if b != 65 else X(b):.1f}" y1="{yc}" y2="{yc}" stroke="{INK}" stroke-opacity=".25"/>'
        for sh, c, tm, dy in ((R["SA"], AC, A, -off), (R["SH"], HC, H, off)):
            goals = R["GOAL_SHOT"][tm]; gx = [X(g) for g in goals if a <= g < b or (lab == "OT" and g >= 60)]
            for t, d, an, x in sh:
                if not (a <= t < b or (lab == "3rd" and t == 60)) or any(abs(t - g) < .012 for g in goals) or any(abs(X(t) - q) < 13 for q in gx): continue
                o += (f'<polygon points="{X(t):.1f},{yc+dy-7} {X(t)-7:.1f},{yc+dy+6} {X(t)+7:.1f},{yc+dy+6}" fill="{c}"/>' if x >= .15 else f'<circle cx="{X(t):.1f}" cy="{yc+dy}" r="3.6" fill="{c}" fill-opacity=".55"/>')
            for q in gx: o += f'<text x="{q:.1f}" y="{yc+dy+9}" text-anchor="middle" font-size="25" font-weight="900" fill="{c}" stroke="{PAPER}" stroke-width="5" paint-order="stroke">G</text>'
        y += pitch
    return f'<svg width="488" height="{y+4}" viewBox="0 0 488 {y+4}" style="display:block">{o}</svg>'


def rows_css(sel, room, n):
    """Share the room between the goals, but never so far apart that a quiet game reads as a half-empty table."""
    return f"{sel} td{{height:{min(46, room // max(n, 1))}px}}"


def cards(R):
    """[(key, page, alt)] in posting order. R: the names in nhl/game/recap.py after it has built the game."""
    F, A, H, AC, HC, tag = (R[k] for k in "F A H AC HC FINAL_TAG".split())
    W, L, *_ = R["headline"](); nm = {A: R["AN"], H: R["HN"]}; col = {A: AC, H: HC}
    day = f'NHL · {R["_start"]:%b} {R["_start"].day}'
    head = ('<div class="hd0">' + "".join(f'<span class="s" style="color:{T[1]}">{logo("nhl", T[3], 34, 27)}{T[0]} {T[2]}</span>' for T in (W, L))
            + (f"<span>({tag})</span>" if tag else "") + "</div>")
    mk = lambda b, src, css="": shell("hockey", head + b, eyebrow=day, css=CSS + css, size=CARD_TALL, source=src)
    final = f"{W[0]} {W[2]}, {L[0]} {L[2]}" + (f" ({tag})" if tag else "")
    out = []

    dw = 100 - R["DTW_A"] if W[3] == H else R["DTW_A"]; fav = W if dw >= 50 else L; big = round(max(dw, 100 - dw))
    grid = R["grid4"](488, ch=50, y0=46, fs=(17, 18, 19, 16))
    out.append(("deserve", mk(
        f'<div class="tm" style="gap:14px;margin:8px 0"><span class="big" style="color:{fav[1]};font-size:60px">{big}%</span><span class="p" style="white-space:normal"><b>Deserve to win: '
        f'<span style="color:{fav[1]}">{fav[0]}</span></b><br>Every shot replayed. How often each score came up:</span></div>{grid}',
        "Shaded: likeliest winning score. Box: " + ("tied before the shootout" if F["outcome"] == "SO" else "the real final")),
        f"{final}. Deserve to win: {fav[0]}, {big}%, with every shot replayed at its chance of going in. Grid of how often each score came up."))

    goals = R["goal_shots"](); tall = len(goals) > 9
    rows = "".join(f'<tr><td style="width:34px">{R["disc"](n, col[t], 11 if tall else 14, 16)}</td><td style="color:{col[t]}"><b>{esc(who)}</b></td><td>{R["clock"](m)}</td>'
                   f'<td>{f"{q[1]:.0f} ft" if q else ""}</td><td><b>{f"{q[3] * 100:.0f}%" if q else ""}</b></td></tr>' for n, m, t, who, q in goals)
    table = f'<table class="sw"><tr><th></th><th>Goal</th><th>Time</th><th>From</th><th>To score</th></tr>{rows}</table>' if goals else ""
    out.append(("rink", mk(f'<h1>Where they scored</h1>{R["rink4"](488, 2.44, 17, slot=False)}{table}', "Darker: better chances. Ring: a big chance kept out", rows_css(".sw", 268, len(goals))),
                f"{final}. Rink map of every goal and big chance. Goals: " + "; ".join(
                    f'{who} ({nm[t]}), {R["clock"](m)}' + (f", {q[1]:.0f} feet, {q[3] * 100:.0f}% chance" if q else "") for n, m, t, who, q in goals) + "."))

    ch = re.sub(r"<sup>.*?</sup>", "", R["chances"]())   # the page's footnote numbers; the card has no footnotes
    for a, b in SHORT.items(): ch = ch.replace(a, b)
    said = [re.findall(r"<b>(.*?)</b><span>(.*?)</span><b>(.*?)</b>", x)[0] for x in re.findall(r'<div class="ch r-.*?</div>', ch)]
    out.append(("chances", mk(f'<h1>The chances</h1><div class="cx">{ch}</div>', "90th: beat 90% of games. xG: goals an average team scores", CHANCES),
                f"{final}. The chances, {nm[A]} then {nm[H]}: " + "; ".join(f"{lab} {a} to {h}" for a, lab, h in said) + "."))

    sa = sh = 0; rows_ = []; wp = F["wp_at"]
    for (m, t), who in zip(R["GOALS"], R["SCORERS"]):
        sa += t == A; sh += t == H; v = wp(m + .02) if W[3] == H else 1 - wp(m + .02); ld = W if v >= .5 else L; v = max(v, 1 - v)
        rows_.append(f'<tr><td style="color:{MUTE};width:104px">{R["clock"](m)}</td><td style="color:{col[t]}">{esc(who)}</td><td style="text-align:right">{sa}-{sh}</td>'
                 f'<td style="text-align:right;color:{ld[1]};width:84px">{"&gt;99" if .995 <= v < 1 else format(v * 100, ".0f")}%</td></tr>')
    rows = "".join(rows_); n = {t: len(s) for t, s in ((A, R["SA"]), (H, R["SH"]))}
    lanes = 4 if F["ot"] else 3
    pitch = 72 if len(rows_) > 5 and not tall else (60 if lanes == 3 else 56) if tall else 96 if lanes == 3 else 88
    out.append(("shots", mk(
        f'<div class="sec f">Every shot, in order<i><b style="color:{AC}">{nm[A]}</b> above, <b style="color:{HC}">{nm[H]}</b> below</i></div>{shots(R, pitch)}'
        + (f'<div class="sec" style="margin-top:4px">The goals<i>{A}-{H} score, leader\'s win chance</i></div><table class="sch">{rows}</table>' if rows else ""),
        "G goal · triangle best chances · shaded power play", rows_css(".sch", 464 - lanes * pitch, len(rows_)) + (".sch td{font-size:17px;line-height:1}" if tall else "")),
        f"{final}. Every unblocked shot in order by period: {nm[A]} {n[A]}, {nm[H]} {n[H]}, with goals, best chances and power plays marked, and the score and win chance after each goal."))
    return out
