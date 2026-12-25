"""Two NFL phone cards for the last weeks of the regular season, approved by Eric Dec 22 2026.

"Who wins the Super Bowl?" posts Thursdays, "Who can clinch today" on gamedays. nfl/playoff_post.py decides when, writes the captions
and runs the checks; this file only draws. Clinching paths come from nfl/clinch.py. The Super Bowl chances are the ones Tuesday's
standings page printed (saved in its JSON), never a new run, so the two can't disagree.
"""
import datetime as dt, multiprocessing, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import logo_ink   # noqa: E402
import weekly as W, clinch as C   # noqa: E402
from visual.cards import shell   # noqa: E402
from visual.platforms import CARD, CARD_TALL   # noqa: E402
from visual.phone.live import CSS, logo   # noqa: E402
sys.path.insert(0, str(ROOT / "nfl"))   # live.py puts nba/ first, and both folders have an availability.py

INK = lambda t: logo_ink.PAL["nfl"][t][0]
GOAL = {"berth": "a playoff spot", "division": "the {div}", "seed1": "the No. 1 seed"}
CARD_CSS = CSS + """
h1.t{font-size:34px;margin:9px 0 1px}.dk{font:500 19px/1.3 Inter;margin-bottom:2px}
.g{border-top:3px solid #1A1612;margin-top:9px;padding-top:6px}.gh{display:flex;justify-content:space-between;font:700 17px Inter;color:#4A4239}
.p{display:grid;grid-template-columns:54px 1fr;gap:12px;align-items:center;padding:6px 0;border-bottom:1px solid #1A161226}.p:last-child{border-bottom:0}
.p b.n{font:800 22px/1.2 Inter}.p .w{font:500 19px/1.3 Inter;display:block}.p .w b{font-weight:800}
.q{display:grid;grid-template-columns:minmax(0,1fr) 66px 66px 66px;align-items:center;font:700 19px Inter;padding:2.5px 0;border-bottom:1px solid #1A161226}.q:last-child{border-bottom:0}.q>span:not(:first-child){text-align:right}.q b{font-size:20px}.qh{font:700 17px Inter;color:#4A4239;padding:0 0 3px}
.in{display:flex;align-items:center;gap:14px;font:700 17px Inter;color:#4A4239;padding-top:9px}
.od{flex:1;display:flex;flex-direction:column;margin-top:6px}.o{flex:1;display:grid;grid-template-columns:28px 50px 1fr 70px 74px 74px;align-items:center;border-bottom:1px solid #1A161226;font:700 19px Inter}
.o b{font:800 22px Inter}.o .v{font:800 24px Inter;text-align:right}.o .r{text-align:right}.o .rk{color:#4A4239;font-size:18px}
.oh{flex:none;font:700 16px Inter;color:#4A4239;padding-bottom:4px}.ask{font:800 24px/1.2 Inter;margin:12px 0 0;letter-spacing:-.01em}
"""


def _team_paths(job):
    games, t = job; s = C.Season(games); o = C.Oracle(s)
    r = {g: C.scenarios(s, o, C.IX[t], g, max_len=3) for g in ("seed1", "division", "berth")}
    if r["division"] == "already": r["berth"] = "already"
    return t, r


def paths(games):
    """{team: {goal: 'already' | [scenarios]}} for the week, every team still alive. Up to three results in one scenario: longer ones
    are real but can't be read on a phone. One process per core, because a full Week 17 slate takes minutes."""
    alive = [t for t, v in W.sim_for(str(games))["teams"].items() if v["playoffs"] > 0]
    with multiprocessing.get_context("spawn").Pool() as pool: return dict(pool.imap_unordered(_team_paths, [(str(games), t) for t in alive]))


def clinch_data(date, games, P):
    """What one gameday can settle: {"items": {team: [{goal, now, ways}]}, ...}, or None when it can settle nothing.
    now=True: that day's games alone decide it. now=False: the team's own game today is step one and later games finish it."""
    g = W.load(games); day = g[(g.gameday == date) & ~g.done]
    if not len(day): return None
    opp = {}
    for x in day.itertuples(): opp[x.home_team], opp[x.away_team] = ("vs.", x.away_team), ("at", x.home_team)
    wk = int(day.week.min()); left = g[(g.week == wk) & ~g.done]
    dow = {t: dt.date.fromisoformat(x.gameday).strftime("%A") for x in left.itertuples() for t in (x.home_team, x.away_team)}
    items = {}
    for t, r in P.items():
        for goal in GOAL:
            if not isinstance(r[goal], list): continue
            now = [sc for sc in r[goal] if all(k in opp for k, _ in sc)]
            part = [sc for sc in r[goal] if t in opp and any(k == t for k, _ in sc) and sc not in now]
            if now or part: items.setdefault(t, []).append({"goal": goal, "now": bool(now), "ways": now or part})
    if not items: return None
    return {"date": date, "week": wk, "opp": opp, "dow": dow, "items": items, "rec": W.records(g),
            "in": [t for t, r in P.items() if r["berth"] == "already"]}


def sentence(t, it, D, nm, first=True, goal=lambda s: s):
    """'A win or tie vs. the Packers for a playoff spot'. The three simplest paths, own game first; if there are more, it says so."""
    opp = D["opp"]; game = lambda k: f" {opp[k][0]} the {W.NICK[opp[k][1]]}"; gl = goal(GOAL[it["goal"]].format(div=W.DIV_OF[t]))
    def way(sc, n):
        own = [f"a {o}" + (game(k) if first and n == 0 else "") for k, o in sc if k == t]
        oth = [f"a {nm(k)} {o}" + (f" {D['dow'][k]}" if k not in opp and n == 0 else "") for k, o in sc if k != t]
        return " and ".join(own + oth)
    ways = sorted(it["ways"], key=lambda sc: (len(sc), not any(k == t for k, _ in sc)))
    show = ways if len(ways) <= 3 else ways[:3]
    w = ", or ".join([way(sc, n) for n, sc in enumerate(show)] + (["other results"] if len(ways) > 3 else []))
    return w + ("," if len(it["ways"]) > 1 else "") + f" for {gl}"


def clinch_cards(D, games):
    """[(card html, teams on it)]. Up to four cards; a busy Sunday is shared out evenly."""
    items, rec = D["items"], D["rec"]; S_ = W.sim_for(str(games)); TM = S_["teams"]
    nm = lambda t: f'<b style="color:{INK(t)}">{W.NICK[t]}</b>'
    wins = lambda t: rec[t]["w"] + rec[t]["t"] / 2
    order = sorted(items, key=lambda t: (not any(i["now"] for i in items[t]), -wins(t), -TM[t]["playoffs"]))
    txt = {t: [sentence(t, i, D, nm, n == 0, lambda s: f'<b style="white-space:nowrap">{s}</b>') for n, i in enumerate(sorted(items[t], key=lambda i: not i["now"]))] for t in order}
    lines = lambda t: sum(-(-len(re.sub("<[^>]+>", "", x)) // 44) for x in txt[t])
    tall = lambda t: 40 + 25 * lines(t)   # height of one team's row, in card pixels
    ROOM = 470; total = sum(map(tall, order)); k = -(-total // ROOM)
    while True:   # share the teams out evenly over the fewest cards that hold them
        pages = [[]]
        for t in order:
            if pages[-1] and len(pages) < k and sum(map(tall, pages[-1])) + tall(t) / 2 > total / k: pages.append([])
            pages[-1].append(t)
        if all(sum(map(tall, pg)) <= ROOM or len(pg) == 1 for pg in pages): break
        k += 1
    who = lambda t: (f'<div class="p">{logo("nfl", t, 54, 42)}<div><b class="n" style="color:{INK(t)}">{W.NICK[t]}</b> <span style="font:600 17px Inter;color:#4A4239">{W.wl(rec[t])}</span>'
                     + "".join(f'<span class="w">{x[0].upper() + x[1:]}</span>' for x in txt[t]) + "</div></div>")
    # teams playing today that can't settle anything yet: what the game does to their playoff chance
    sw = {t: v["playoffs"] for gm in S_["games"] for t, v in gm["swing"].items() if D["opp"].get(t, ("", ""))[1] in gm["swing"]}
    rest = sorted([t for t in sw if t not in items and .005 < TM[t]["playoffs"] < .995], key=lambda t: -abs(sw[t][0] - sw[t][1]))
    d = dt.date.fromisoformat(D["date"]); out = []
    for n, pg in enumerate(pages):
        last = n == len(pages) - 1; b = ins = ""
        if last:
            rest = rest[:max(int((ROOM + 60 - sum(map(tall, pg)) - 46) // 36), 0)]
            b = "".join(f'<div class="q"><span class="tm">{logo("nfl", t, 38, 30)}<b style="color:{INK(t)}">{W.NICK[t]}</b></span><span>{W.pc(TM[t]["playoffs"])}</span><span>{W.pc(sw[t][0])}</span><span>{W.pc(sw[t][1])}</span></div>' for t in rest)
            w = min(46, 400 // max(len(D["in"]), 1) - 8); gap = 14 if len(D["in"]) <= 6 else 8
            ins = "".join(logo("nfl", t, w, round(w * .78)) for t in D["in"])
        used = sum(map(tall, pg)) + (46 + 36 * len(rest) if b else 0); z = 1.3 if used < 270 else 1.15 if used < 350 else 1   # a quiet day gets larger type
        body = (f'<h1 class="t">Who can clinch today</h1><div style="zoom:{z}"><div class="g">{"".join(map(who, pg))}</div>'
                + (f'<div class="g"><div class="q qh"><span>Playoff chance</span><span>Now</span><span>Win</span><span>Loss</span></div>{b}</div>' if b else "") + "</div>"
                + (f'<div class="g in" style="gap:{gap}px"><span style="white-space:nowrap">Already in</span>{ins}</div>' if ins else ""))
        more = f" · {n + 1} of {len(pages)}" if len(pages) > 1 else ""
        out.append((shell("football", body, eyebrow=f"NFL · {d:%a}, {d:%b} {d.day}{more}", css=CARD_CSS, size=CARD_TALL, source=f"Week {D['week']}. Uses the NFL tiebreakers"), pg))
    return out


def odds_card(now, was, rec, week, n=10):
    """now, was: {team: Super Bowl chance in percent} as printed on this week's and last week's standings pages."""
    top = sorted(now, key=lambda t: -now[t])[:n]; whole = lambda x: int(W.pc(x / 100).strip("<>%") or 0) if x >= .5 else 0
    def ch(t):
        c = whole(now[t]) - whole(was[t])
        return f'<span class="r {"up" if c > 0 else "dn" if c < 0 else ""}">{"▲" if c > 0 else "▼" if c < 0 else ""}{abs(c) if c else "even"}</span>'
    rows = "".join(f'<div class="o"><span class="rk">{i}</span>{logo("nfl", t, 40, 32)}<b style="color:{INK(t)}">{W.NICK[t]}</b><span class="r">{W.wl(rec[t])}</span><span class="v">{W.pc(now[t] / 100)}</span>{ch(t)}</div>'
                   for i, t in enumerate(top, 1))
    rest = 100 - sum(whole(now[t]) for t in top)
    body = (f'<h1 class="t">Who wins the Super Bowl?</h1><div class="od"><div class="o oh"><span></span><span></span><span>Team</span><span class="r">Record</span><span class="r">Chance</span><span class="r">Change</span></div>{rows}</div>'
            f'<div class="ask">Which team is too low?</div>')
    return shell("football", body, eyebrow=f"NFL · Week {week}", css=CARD_CSS, size=CARD, source=f"10,000 simulations. Change: since last week. Others: {rest}%")
