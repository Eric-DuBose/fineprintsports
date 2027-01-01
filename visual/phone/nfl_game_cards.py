"""The four phone cards of a single-game NFL preview, picked by Eric Dec 23 2026, in his order: the picks, what is on the line, how
they got here (chart plus schedule), where the game is won. nfl/game_cards.py collects the numbers (the dict D) and renders them.
Every sentence here is built from D, so the words can't disagree with the numbers beside them.
"""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import logo_ink   # noqa: E402
import weekly as W   # noqa: E402
from visual.cards import shell   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402

N, INK, PAPER, LEGAL = W.NICK, "#1A1612", "#F4EFE6", "21+. Not a betting service."
CSS = """
.card{padding:20px 26px 12px}
h1{font:800 30px/1.08 Inter;letter-spacing:-.02em;margin:12px 0 6px}
.story{font:500 19px/1.38 Inter;margin:0 0 4px}.story b{font-weight:800}
.lab{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#B4361B;margin-top:14px}
.sub{font:500 16px/1.3 Inter;margin:2px 0 6px}
.hd{display:flex;align-items:center;gap:10px;font:800 30px/1.05 Inter;letter-spacing:-.02em;margin:14px 0 6px;white-space:nowrap}.hd i{font:600 20px Inter}
.meta{font:600 18px/1.35 Inter;margin-bottom:12px}
.picks{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;border-top:2px solid #1A1612;border-bottom:2px solid #1A1612;padding:12px 0;margin-top:12px}
.pc{padding:0 10px}.pc:first-child{padding-left:0}.pc+.pc{border-left:2px solid #1A1612}
.pc .k{display:block;letter-spacing:.04em;margin-bottom:6px}.pc .s{font:800 21px/1.2 Inter;white-space:nowrap}.pc .s2{font:500 16px/1.3 Inter;margin-top:6px}
.ln{font:600 19px/1.35 Inter;padding:4px 0}.ln b{font-weight:800}
.g{display:grid;grid-template-columns:1fr 104px 104px;align-items:baseline;padding:4px 0;font:600 19px Inter}.g .r{text-align:right;font-weight:800}
.gh{display:grid;grid-template-columns:1fr 104px 104px;font:800 16px Inter;padding:4px 0 0}.gh span{text-align:right;white-space:nowrap}
.tb{border-top:2px solid #1A1612;padding:11px 0 12px}
.sr{display:grid;grid-template-columns:1fr 94px 94px 94px;align-items:center;margin-top:10px}
.sr .v{text-align:right;font:500 24px/1 Inter;letter-spacing:-.02em}.sr.top1 .v{font-size:34px}.sr .nw{font-weight:800}
.sr .hh{text-align:right;font:800 16px/1 Inter;letter-spacing:.04em}.sr .wt{font:800 19px/1.15 Inter}
.tm{display:flex;align-items:center;gap:9px;font:800 24px/1 Inter;letter-spacing:-.02em}
.ij{display:grid;grid-template-columns:1fr 1fr;column-gap:20px}.ij .pn{font:800 18px/1.25 Inter;margin-top:6px}.ij .pq{font:500 16px/1.3 Inter}
svg text{font-family:Inter,sans-serif}
"""
GOAL = {"playoffs": "Playoffs", "division": "{div} title", "seed1": "{conf} No. 1 seed", "sb": "Super Bowl"}
ordn = W.ordn
word = lambda n: "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen".split()[n]
times = lambda n: {1: "once", 2: "twice"}.get(n, f"{word(n)} times")
uri = lambda t: (ROOT / f"assets/logos/nfl_full/{t}.png").as_uri()
logo = lambda t, h: f'<img src="{uri(t)}" alt="" style="height:{h}px;max-width:{int(h * 1.45)}px;object-fit:contain;flex:none">'
signed = lambda m: f"{'+' if m > 0 else '−' if m < 0 else ''}{abs(m)}"
and_ = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def inks(D): return dict(zip((D["away"], D["home"]), logo_ink.inks("nfl", D["away"], D["home"])))
def goal(t, k): return GOAL[k].format(div=W.DIV_OF[t], conf=W.CONF_OF[t])
def other(D, t): return D["home"] if t == D["away"] else D["away"]
def _card(D, body, src): return shell("football", body, eyebrow=f"NFL · week {D['week']} game preview", source=src, size=CARD_TALL, css=CSS)
def bold(c, s): return f'<b style="color:{c}">{s}</b>'
def plain(s):
    import html, re
    return html.unescape(re.sub(r"<[^>]+>", "", s))


# ---------------------------------------------------------------- the words
def form(log):
    """('W' or 'L' or None, length) of the current streak."""
    r = ["W" if g["m"] > 0 else "L" if g["m"] < 0 else "T" for g in log]; n = 0
    while n < len(r) and r[-1 - n] == r[-1]: n += 1
    return (r[-1], n) if r else (None, 0)


def last5(log):
    m = [g["m"] for g in log[-5:]]; w, l, t = sum(x > 0 for x in m), sum(x < 0 for x in m), sum(x == 0 for x in m)
    return f"{w}-{l}" + (f"-{t}" if t else "")


def streak_line(t, log):
    k, n = form(log)
    if n >= 3 and k in "WL": return f"have {'won' if k == 'W' else 'lost'} {word(n)} straight."
    return f"are {last5(log)} in their last five games."


def road_line(t, log):
    """How this team got here: a long streak and what came before it, or its few losses (or wins), or its last five."""
    k, n = form(log); L, V = [g for g in log if g["m"] < 0], [g for g in log if g["m"] > 0]
    if n >= 4 and k == "W" and L:
        g = L[-1]; return f"{N[t]} haven't lost since Week {g['week']},", f"{'an' if abs(g['m']) in (8, 11, 18) or 80 <= abs(g['m']) < 90 else 'a'} {abs(g['m'])}-point loss {'to' if g['home'] else 'at'} the {N[g['opp']]}. That's {word(n)} straight."
    if n >= 4 and k == "L" and V:
        g = V[-1]; return f"{N[t]} haven't won since Week {g['week']},", f"when they beat the {N[g['opp']]} by {g['m']}. That's {word(n)} straight losses."
    if 1 <= len(L) <= 3 and len(log) >= 6:
        by = [f"by {abs(g['m'])}" for g in L]; opp = {g["opp"] for g in L}
        tail = f", {'both' if len(L) == 2 else 'all'} to the {N[L[0]['opp']]}" if len(opp) == 1 and len(L) > 1 else ""
        return f"{N[t]} have lost {times(len(L))},", f"{and_(by)}{tail}."
    close = [g for g in log if 0 < abs(g["m"]) <= 7]; w = sum(g["m"] > 0 for g in close)
    if len(close) >= 5: return f"{N[t]} are {last5(log)} in their last five", f"and {w}-{len(close) - w} in games decided by seven points or fewer."
    return f"{N[t]} are {last5(log)} in their last five games.", ""


def moved(D): P = D["pick"]; return abs(round(P["p"], 2) - round(P.get("was", P["p"]), 2)) >= .03


def pick_line(D):
    """The lead sentence of card 1: who agrees with whom, then where they split."""
    M, E, K = D["pick"], D["eric"], D["market"]; m = M["pts"][0] - M["pts"][1]; mw = M["team"]
    kw = None if K["line"] in (None, 0) else (D["home"] if K["line"] > 0 else D["away"]); ew = E and E["team"]
    even = K["line"] == 0; mk = "The betting market calls it even." if even else f"The betting market has the {N[kw]} by {abs(K['line']):g}." if kw else ""
    if ew and kw and mw == ew == kw: lead = f"Everybody has the {N[mw]}."; em = E["pts"][0] - E["pts"][1]; k = abs(K["line"]); rest = (f"My model, the betting market and I all have them by {m}." if m == k == em else
        f"My model and the betting market have them by {m}, and I have them by {em}." if m == k else f"My model and I have them by {m}, the betting market by {k:g}." if m == em else
        f"My model has them by {m}. The betting market and I have them by {em}." if k == em else f"My model has them by {m}, the betting market by {k:g}, and I have them by {em}.")
    elif ew and mw == ew: lead = f"My model and I both have the {N[mw]}."; rest = mk
    elif ew and mw == kw: lead = "I'm going against my model here."; rest = f"It has the {N[mw]} by {m}, and the betting market has them by {abs(K['line']):g}. I have the {N[ew]} by {E['pts'][0] - E['pts'][1]}."
    elif ew: lead = "My model is on its own here." if kw else "My model and I split on this one."; rest = f"It has the {N[mw]} by {m}. " + (f"The betting market and I have the {N[ew]}." if kw else f"I have the {N[ew]}. {mk}")
    elif kw and kw != mw: lead = "My model goes against the betting market."; rest = f"It has the {N[mw]} by {m}. {mk}"
    else: lead = f"My model has the {N[mw]} by {m}."; rest = mk
    if ew and abs(sum(E["pts"]) - sum(M["pts"])) >= 10: rest += f" We split on points: I see {sum(E['pts'])} in all, the model {sum(M['pts'])}."
    return lead, rest.strip()


def swing(D, t):
    """(goal, now, win, loss) that moves most for this team, or None when nothing is left to win."""
    c = D["chance"][t]; k = max(("playoffs", "division", "seed1"), key=lambda k: (round(abs(c[k][1] - c[k][2]), 3), -("playoffs", "division", "seed1").index(k)))
    return (k, *c[k]) if max(c[k]) >= .005 and abs(c[k][1] - c[k][2]) >= .005 else None


def stake_line(D):
    """(team, lead, rest) for card 2, from the team whose chances move most."""
    S = {t: swing(D, t) for t in (D["away"], D["home"])}; live = [t for t in S if S[t]]
    if not live or max(S[t][2] - S[t][3] for t in live) < .05:
        return None, "This one won't move the standings much.", "A win or a loss changes neither team's chances by even five percentage points."
    t = max(live, key=lambda t: S[t][2] - S[t][3]); k, now, w, l = S[t]; pc = W.pc; day = D["when"]
    what = {"playoffs": "make the playoffs", "division": f"win the {W.DIV_OF[t]}", "seed1": f"get the {W.CONF_OF[t]}'s No. 1 seed"}[k]
    lead = {"playoffs": f"The {N[t]}' season rides on this one." if l < .15 else f"The {N[t]}' playoff chances swing on this one.", "division": f"This game swings the {W.DIV_OF[t]}.",
            "seed1": f"This game swings the {W.CONF_OF[t]}'s No. 1 seed."}[k] if w - l >= .25 else f"The {N[t]} have the most riding on this one."
    o = other(D, t); s = f"The {N[t]} {what} {pc(w)} of the time with a win {day} and {pc(l)} with a loss."
    if S[o] and S[o][0] == k and W.CONF_OF[o] == W.CONF_OF[t] and S[o][2] - S[o][3] >= .1: s += f" The {N[o]} go to {pc(S[o][2])} with a win."
    return t, lead, s


UNIT = {"Passing": ("passing game", "against the pass"), "Running": ("running game", "against the run"),
        "Third downs": ("third-down offense", "on third downs"), "Red zone": ("red-zone offense", "in the red zone")}


def edges(D):
    """[(offense, defense, stat, offense rank, defense rank)] for both possessions."""
    a, h = D["away"], D["home"]
    return [(o, d, st, ro, rd) for o, d in ((a, h), (h, a)) for st, ro, rd in D["ball"][o] if st in UNIT]


def won_line(D):
    """[(team, lead, rest)]: the biggest edge for an offense, then the biggest for a defense."""
    E = edges(D); out = []
    o, d, st, ro, rd = max(E, key=lambda e: (e[3] <= 16, e[4] - e[3]))
    if rd - ro >= 5 and ro <= 16: out.append((o, f"The {N[o]}' {UNIT[st][0]} ranks {ordn(ro)}.", f"The {N[d]} rank {ordn(rd)} {UNIT[st][1]}."))
    o, d, st, ro, rd = max(E, key=lambda e: (e[4] <= 16, e[3] - e[4]))
    if ro - rd >= 5 and rd <= 16: out.append((d, f"The {N[d]}' defense ranks {ordn(rd)} {UNIT[st][1]}.", f"The {N[o]}' offense ranks {ordn(ro)}{ {'Third downs': ' there', 'Red zone': ' there', 'Passing': ' passing', 'Running': ' running'}.get(st, '')}."))
    return out or [(None, "Neither side brings a clear strength against a weakness.", "The rankings are below.")]


def gap_line(D):
    """The widest gap in league rank between one team's offense and the other's defense, or on special teams."""
    a, h = D["away"], D["home"]; E = [(abs(ro - rd), f"{N[o]} offense vs {N[d]} defense {'on ' if st == 'Third downs' else 'in the ' if st == 'Red zone' else ''}{st.lower()}" if st in ("Third downs", "Red zone") else
              f"{N[o]} {st.lower()} vs {N[d]} {'pass' if st == 'Passing' else 'run'} defense", ro, rd) for o, d, st, ro, rd in edges(D)]
    E.append((abs(D["st"][a] - D["st"][h]), f"special teams, {N[a]} vs {N[h]}", D["st"][a], D["st"][h])); g = max(E)
    return f"{g[1]}, {ordn(g[2])} vs {ordn(g[3])}."


# ---------------------------------------------------------------- the cards
def picks(D):
    c = inks(D); a, h = D["away"], D["home"]; lead, rest = pick_line(D)
    long = max(len(N[a]), len(N[h])) > 8; css = "font-size:18px;" if long else ""
    two = lambda p: f'<div class="s" style="{css}color:{c[p["team"]]}">{N[p["team"]]} {p["pts"][0]},</div><div class="s" style="{css}color:{c[other(D, p["team"])]}">{N[other(D, p["team"])]} {p["pts"][1]}</div>'
    K, E = D["market"], D["eric"]; box = lambda k, s, s2: f'<div class="pc"><span class="k">{k}</span>{s}<div class="s2">{s2}</div></div>'
    P = D["pick"]; b = box("Model Pick", two(P), f'Now {W.pc(P["p"])} to win, was {W.pc(P["was"])}' if moved(D) else f'{N[P["team"]]} win {W.pc(P["p"])} of 10,000 sims')
    if E: b += box("Eric's Pick", two(E), f'{sum(E["pts"])} total points')
    if K["line"] is not None:
        fav = "Pick'em" if K["line"] == 0 else f'{N[h if K["line"] > 0 else a]} by {abs(K["line"]):g}'
        b += box("The Betting Market", f'<div class="s" style="{css}white-space:normal">{fav}</div>', f'Total {K["total"]:g}' if K["total"] else "")
    lines = [f'{bold(c[t], f"The {N[t]}")} {streak_line(t, D["log"][t])}' for t in (a, h)] + [f"<b>The widest gap:</b> {gap_line(D)}"]
    body = (f'<div class="hd">{logo(a, 44)}<span style="color:{c[a]}">{N[a]}</span><i>at</i><span style="color:{c[h]}">{N[h]}</span>{logo(h, 44)}</div>'
            f'<div class="meta">{D["rec"][a]} at {D["rec"][h]} · {D["kick"]}<br>{D["stadium"]}</div><p class="story"><b>{lead}</b> {rest}</p>'
            f'<div class="picks">{b}</div><div class="lab">Swipe for the story</div>' + "".join(f'<div class="ln">{x}</div>' for x in lines))
    return _card(D, body, LEGAL)


def line(D):
    c = inks(D); t0, lead, rest = stake_line(D)
    def block(t):
        r = (f'<div class="sr" style="margin-top:0"><span class="tm">{logo(t, 34)}<span style="color:{c[t]}">{N[t]}</span></span>'
             '<span class="hh">LOSS</span><span class="hh">NOW</span><span class="hh">WIN</span></div>')
        s = swing(D, t); rows = ([(goal(t, s[0]), s[1:])] if s else []) + ([("Super Bowl", D["chance"][t]["sb"])] if max(D["chance"][t]["sb"]) >= .005 else [])
        for i, (lab, (now, w, l)) in enumerate(rows):
            r += (f'<div class="sr{" top1" if i == 0 else ""}"><span class="wt">{lab}</span><span class="v">{W.pc(l)}</span>'
                  f'<span class="v nw" style="color:{c[t]}">{W.pc(now)}</span><span class="v">{W.pc(w)}</span></div>')
        if not rows: r = (f'<div class="tm">{logo(t, 34)}<span style="color:{c[t]}">{N[t]}</span></div><div class="sub" style="margin:10px 0 0">'
                          + f'{W.pc(D["chance"][t]["playoffs"][0])} to make the playoffs, win or lose.' + "</div>")
        return f'<div class="tb">{r}</div>'
    def hurt(t):
        x = D["injuries"][t] or [(N[t], "No regulars listed", None)]
        return "<div>" + "".join(f'<div class="pn" style="color:{c[t]}">{n}</div><div class="pq">{p}{f", {s}" if s else ""}</div>' for n, p, s in x) + "</div>"
    hurts = f'<div class="ij">{hurt(D["away"])}{hurt(D["home"])}</div>' if D["injuries"] else ""   # no final report yet: no box
    Q = D["new_qb"]; off = f"{next(iter(Q.values()))[2]:g} points" if Q else ""; what = "Today's win chance" if moved(D) else "The Model Pick"   # Wednesday's pick didn't know
    if len(Q) == 2: qb = f"Both teams have a backup listed at quarterback. {what} takes {off} off each."
    else: qb = "".join((f"{n} is listed at quarterback for the {N[t]}, not {old}." if n else f"The {N[t]} are down to a backup quarterback.") + f" {what} takes off {off}." for t, (n, old, _) in Q.items())
    body = (f'<h1>What is on the line</h1><p class="story" style="margin-bottom:14px"><b style="color:{c.get(t0, INK)}">{lead}</b> {rest}</p>{block(D["away"])}{block(D["home"])}'
            f'<div class="tb" style="padding-bottom:0">' + ('<div class="lab" style="margin:0">Injury report</div>' + hurts if hurts else "")
            + (f'<div class="sub" style="margin:8px 0 0">{qb}</div>' if qb else "") + "</div>")
    return _card(D, body, "Chances from 10,000 season simulations")


def road(D):
    c = inks(D); a, h = D["away"], D["home"]; n = D["week"] - 1; S = {t: {g["week"]: g for g in D["log"][t]} for t in (a, h)}
    top_m = max([20] + [abs(g["m"]) for t in S for g in S[t].values()]); lim = 10 * -(-top_m // 10); tick = 20 if lim <= 40 else 30
    Wd, L, R, T, CH = 488, 54, 15, 10, 212; im = 28 if n <= 14 else 25; tight = "" if n <= 14 else 'letter-spacing="-1"'
    x = lambda i: L + i * (Wd - L - R) / max(1, n - 1); y = lambda v: T + (lim - v) * CH / (2 * lim); top = T + CH + 24
    o = [f'<svg width="{Wd}" height="{top + 174}" viewBox="0 0 {Wd} {top + 174}">']
    tx = lambda X, Y, s, f=INK, w=600, an="middle": f'<text x="{X:.1f}" y="{Y:.1f}" text-anchor="{an}" font-size="16" font-weight="{w}" fill="{f}" {tight.replace("-1", "-1.8") if len(str(s)) > 2 and an == "middle" else tight}>{s}</text>'
    for v in (-tick, 0, tick):
        o.append(f'<line x1="{L - 14}" x2="{Wd}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-width="{1.5 if v == 0 else .5}" {"" if v == 0 else "stroke-dasharray=\"3,4\""}/>' + tx(L - 20, y(v) + 6, signed(v), an="end"))
    for t in (a, h):
        P = [(g["week"] - 1, g["m"]) for g in D["log"][t]]
        o.append(f'<polyline fill="none" stroke="{c[t]}" stroke-width="3" stroke-linejoin="round" points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in P)}"/>')
        o += [f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="5" fill="{c[t] if v > 0 else PAPER}" stroke="{c[t]}" stroke-width="2.5"/>' for i, v in P]
    o.append(tx(0, top - 8, "WK", w=700, an="start")); o += [tx(x(i), top - 8, i + 1, w=700) for i in range(n)]
    for r, t in enumerate((a, h)):
        y0 = top + r * 86
        o.append(f'<line x1="0" x2="{Wd}" y1="{y0}" y2="{y0}" stroke="{INK}" stroke-width="2"/><image href="{uri(t)}" x="0" y="{y0 + 28}" width="36" height="30"/>')
        for w in range(1, n + 1):
            X = x(w - 1); g = S[t].get(w)
            if not g: o.append(tx(X, y0 + 49, "bye", w=500)); continue
            if not g["home"]: o.append(tx(X, y0 + 17, "@", w=500))
            o.append(f'<image href="{uri(g["opp"])}" x="{X - im / 2:.1f}" y="{y0 + 38 - im / 2}" width="{im}" height="{im}"/>' + tx(X, y0 + 74, g["m"] if n > 14 else signed(g["m"]).lstrip("+"), c[t] if g["m"] > 0 else INK, 800))
    story = " ".join(f'{bold(c[t], "The " + road_line(t, D["log"][t])[0])} {road_line(t, D["log"][t])[1]}' for t in (a, h))
    body = (f'<h1>How they got here</h1><p class="story">{story}</p><div class="sub" style="margin:8px 0 2px"><b>Margin of every game.</b> Filled dot: win. Open dot: loss.</div>' + "".join(o) + "</svg>")
    return _card(D, body, "Margins in team color are wins · @ is a road game")


def won(D):
    c = inks(D); a, h = D["away"], D["home"]
    def side(o):
        d = other(D, o); lab = {t: f'{N[t]} {"O" if t == o else "D"}' for t in (a, h)}
        r = f'<div class="lab">When the {N[o]} have the ball</div><div class="gh"><span></span>' + "".join(f'<span style="color:{c[t]}">{lab[t]}</span>' for t in (a, h)) + "</div>"
        for st, ro, rd in D["ball"][o]:
            k = {o: ro, d: rd}; r += f'<div class="g"><span>{st}</span>' + "".join(f'<span class="r" style="color:{c[t] if k[t] < k[other(D, t)] else INK}">{ordn(k[t])}</span>' for t in (a, h)) + "</div>"
        return r
    story = " ".join(f'<b style="color:{c.get(t, INK)}">{x}</b> {z}' for t, x, z in won_line(D))
    return _card(D, f'<h1>Where the game is won</h1><p class="story">{story}</p>{side(a)}{side(h)}', "EPA: expected points added")


def alts(D):
    a, h = D["away"], D["home"]; who = f"{N[a]} at {N[h]}, NFL Week {D['week']}"; E, K = D["eric"], D["market"]
    sc = lambda p: f"{N[p['team']]} {p['pts'][0]}, {N[other(D, p['team'])]} {p['pts'][1]}"
    A = [f"The Fine Print game preview: {who}, {D['kick']}. Model pick: {sc(D['pick'])}." + (f" Made Wednesday at {W.pc(D['pick']['was'])} to win, now {W.pc(D['pick']['p'])}." if moved(D) else "") + (f" Eric's pick: {sc(E)}." if E else "")
         + (f" Betting market: {'even' if K['line'] == 0 else N[h if K['line'] > 0 else a] + f' by {abs(K["line"]):g}'}." if K["line"] is not None else "")
         + f" Records: {N[a]} {D['rec'][a]}, {N[h]} {D['rec'][h]}. The widest gap: {gap_line(D)}"]
    B = [f"{who}: what is on the line."]
    for t in (a, h):
        s = swing(D, t)
        for lab, v in ([(goal(t, s[0]), s[1:])] if s else []) + ([("Super Bowl", D["chance"][t]["sb"])] if max(D["chance"][t]["sb"]) >= .005 else []):
            B.append(f"{N[t]}, {lab}: {W.pc(v[2])} with a loss, {W.pc(v[0])} now, {W.pc(v[1])} with a win.")
        if D["injuries"] and D["injuries"][t]: B.append(f"{N[t]} injuries: " + "; ".join(f"{n}, {p}, {s_}" for n, p, s_ in D["injuries"][t]) + ".")
    C = [f"{who}: how they got here, the margin of every game."] + [f"The {' '.join(x for x in road_line(t, D['log'][t]) if x)}" for t in (a, h)]
    C += [f"{N[t]}: " + ", ".join(signed(g["m"]) for g in D["log"][t]) + "." for t in (a, h)]
    F = [f"{who}: where the game is won, by league rank."] + [f"{N[o]} offense vs {N[other(D, o)]} defense: " + ", ".join(f"{st.lower() if st[0] != 'E' else st} {ordn(ro)} vs {ordn(rd)}" for st, ro, rd in D["ball"][o]) + "." for o in (a, h)]
    return [" ".join(x)[:1000] for x in (A, B, C, F)]


def cards(D): return list(zip((picks(D), line(D), road(D), won(D)), alts(D)))
