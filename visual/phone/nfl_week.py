"""The four phone cards of the Wednesday NFL schedule post, picked by Eric Dec 22 2026, in his order: Game of the Week, every game
(two cards), who needs it most. visual/phone/live.py renders them. Every number comes from the "cards" block that nfl/weekly.py saves
with the full page, so a card can't disagree with the page or its caption.
"""
import datetime as dt, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import logo_ink   # noqa: E402
import weekly as W   # noqa: E402
from visual.cards import shell   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402
from visual.phone.live import CSS, logo   # noqa: E402
sys.path.insert(0, str(ROOT / "nfl"))   # live.py puts nba/ first, and both folders have an availability.py

N, UP, DN = W.NICK, "#1E7A4C", "#B4361B"
LEGAL = "21+. Not a betting service."
GOALS = {"playoffs": "Playoff chance", "division": "Division chance", "seed1": "Chance at the No. 1 seed", "sb": "Super Bowl chance"}
WEEK_CSS = CSS + """
h1{font-size:33px;margin:8px 0 2px}.d{font:500 18px/1.3 Inter;margin:0 0 6px}
.t{flex:1}.t th{font:700 16px Inter;color:#4A4239;text-align:right;padding:2px 0 4px;border-bottom:2px solid #1A1612;white-space:nowrap}
.t td{font:600 18px/1.22 Inter;border-bottom:1px solid #1A161226;text-align:right;white-space:nowrap}.t th:first-child,.t td:first-child,.t .l{text-align:left}
.t b{font-weight:800}.t .g{color:#4A4239;font-weight:600;font-size:16px}.t .x{display:flex;align-items:center;gap:6px;font-weight:800}
.b2{display:flex;justify-content:space-between;align-items:center;font:800 32px Inter;margin-top:4px}.b2 span:first-child{display:flex;align-items:center;gap:10px}.b2 i{font:800 22px Inter}
.t tr.day td{font:800 16px Inter;letter-spacing:.05em;color:#B4361B;text-transform:uppercase;padding-top:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px;border-top:3px solid #1A1612;margin-top:8px;padding-top:6px}.two .k{color:#4A4239}.v{font:800 26px/1.15 Inter;white-space:nowrap}
"""
_th = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
_line = lambda m, g: "Pick'em" if m == 0 else f"{N[g['home'] if m > 0 else g['away']]} by {abs(m):g}"
_ink = lambda g: dict(zip((g["away"], g["home"]), logo_ink.inks("nfl", g["away"], g["home"])))
_dog = lambda g: g["away"] if g["pick"] == g["home"] else g["home"]


def data(games, teams, rec, stats, best_id, lev):
    """The "cards" block: games = [{game_id, date, time, away, home, pick, p, score, ours, market, swing}] in kickoff order."""
    best = next(g for g in games if g["game_id"] == best_id); sides = (best["away"], best["home"])
    goal = max(GOALS, key=lambda k: max(abs(best["swing"][t][k][0] - best["swing"][t][k][1]) for t in sides))
    need = sorted(({"team": t, "opp": g["away"] if t == g["home"] else g["home"], "home": t == g["home"], "now": teams[t]["playoffs"],
                    "win": s["playoffs"][0], "loss": s["playoffs"][1]} for g in games for t, s in g["swing"].items()), key=lambda r: r["loss"] - r["win"])
    keep = lambda g: {k: v for k, v in g.items() if k != "swing"}
    return {"games": [keep(g) for g in games], "need": [r for r in need if r["win"] - r["loss"] >= .02][:8],
            "gotw": {**keep(best), "goal": goal, "chance": {t: [teams[t][goal], *best["swing"][t][goal]] for t in sides},
                     "record": {t: W.wl(rec[t]) for t in sides},
                     "stats": {t: {k: list(stats[t][k]) for k in ("pts_for", "pts_against", "pass_off", "rush_off")} for t in sides} if all(t in stats for t in sides) else None}}


def _card(week, body, source):
    return shell("football", body, eyebrow=f"NFL · Week {week}", css=WEEK_CSS, size=CARD_TALL, source=source)


def gotw(week, g):
    c = _ink(g); a, h = g["away"], g["home"]; day = dt.date.fromisoformat(g["date"])
    top = "".join(f'<div class="b2" style="color:{c[t]}"><span>{logo("nfl", t, 50, 38)}{N[t]}</span><i>{g["record"][t]}</i></div>' for t in (a, h))
    chance = "".join(f'<tr><td><span class="x" style="color:{c[t]}">{logo("nfl", t, 34, 26)}{N[t]}</span></td><td>{W.pc(now)}</td><td><b style="color:{UP}">{W.pc(w)}</b></td>'
                     f'<td><b style="color:{DN}">{W.pc(l)}</b></td></tr>' for t, (now, w, l) in ((t, g["chance"][t]) for t in (a, h)))
    rows = "" if not g["stats"] else "".join(
        f"<tr><td>{lab}</td>" + "".join(f'<td><b style="color:{c[t]}">{g["stats"][t][k][0]:.{nd}f}</b> <span class="g">{_th(g["stats"][t][k][1])}</span></td>' for t in (a, h)) + "</tr>"
        for lab, k, nd in (("Points scored", "pts_for", 1), ("Points allowed", "pts_against", 1), ("Passing yards", "pass_off", 0), ("Rushing yards", "rush_off", 0)))
    body = (f'<div class="k" style="margin-top:10px">Game of the Week · {day:%A}, {g["time"]} ET</div>{top}'
            f'<div class="two"><div><div class="k">Modeled winner</div><div class="v" style="color:{c[g["pick"]]}">{N[g["pick"]]} {g["p"] * 100:.1f}%</div></div>'
            f'<div><div class="k">Our final score</div><div class="v" style="font-size:20px;line-height:1.5">{N[g["pick"]]} {g["score"][0]}, {N[_dog(g)]} {g["score"][1]}</div></div></div>'
            f'<table class="t" style="margin-top:8px"><tr><th>{GOALS[g["goal"]]}</th><th>Now</th><th>Win</th><th>Loss</th></tr>{chance}</table>'
            + (f'<table class="t" style="margin-top:8px;flex:2"><tr><th>Per game, NFL rank</th><th>{N[a]}</th><th>{N[h]}</th></tr>{rows}</table>' if rows else ""))
    line = f'Our line: {_line(g["ours"], g)}. ' + (f'Market: {_line(g["market"], g)}. ' if g["market"] is not None else "")
    return _card(week, body, line + LEGAL)


def slate(week, games, k, n):
    rows, cur = "", None
    for g in games:
        c = _ink(g); day = dt.date.fromisoformat(g["date"]); clock = g["time"].replace(" PM", "")
        if day != cur: cur = day; rows += f'<tr class="day"><td colspan="4">{day:%A}, {day:%b} {day.day}</td></tr>'
        names = "".join(f'<span class="x" style="color:{c[t]}">{logo("nfl", t, 28, 21)}{N[t]}</span>' for t in (g["away"], g["home"]))
        rows += (f'<tr><td class="g">{clock}</td><td class="l">{names}</td><td><b style="color:{c[g["pick"]]};font-size:21px">{N[g["pick"]]}<br>{g["p"] * 100:.1f}%</b></td>'
                 f'<td><b>{N[g["pick"]]} {g["score"][0]}</b><br>{N[_dog(g)]} {g["score"][1]}</td></tr>')
    head = '<tr><th>ET</th><th class="l">Game</th><th>Modeled winner</th><th>Our score</th></tr>'
    return _card(week, f'<h1>Every game, our picks</h1><table class="t">{head}{rows}</table>', (f"Part {k} of {n}. " if n > 1 else "") + "Home team listed second. " + LEGAL)


def need(week, rows):
    body = "".join(f'<tr><td><span style="display:flex;align-items:center;gap:8px">{logo("nfl", r["team"], 42, 32)}<span><b style="color:{logo_ink.PAL["nfl"][r["team"]][0]};font-size:20px">{N[r["team"]]}</b><br>'
                   f'<span class="g">{"vs." if r["home"] else "at"} {N[r["opp"]]}</span></span></span></td><td style="font-size:22px">{W.pc(r["now"])}</td>'
                   f'<td><b style="color:{UP};font-size:24px">{W.pc(r["win"])}</b></td><td><b style="color:{DN};font-size:24px">{W.pc(r["loss"])}</b></td></tr>' for r in rows)
    return _card(week, '<h1>Who needs it most</h1><div class="d">Playoff chance now, with a win this week, and with a loss.</div>'
                 f'<table class="t" style="flex:{1 if len(rows) > 5 else "none"}"><tr><th>Team</th><th>Now</th><th>Win</th><th>Loss</th></tr>{body}</table>', "From our simulations of the rest of the season")


def cards(week, D):
    """[(page, alt)] in posting order. The last card is left out in a week when nobody's playoff chance moves much."""
    G, g = D["games"], D["gotw"]; half = (len(G) + 1) // 2 if len(G) > 8 else len(G); parts = [p for p in (G[:half], G[half:]) if p]
    say = lambda x: f'{N[x["away"]]} at {N[x["home"]]}: {N[x["pick"]]} {x["p"] * 100:.1f}%, {x["score"][0]}-{x["score"][1]}'
    ch = "; ".join(f"{N[t]} {W.pc(v[0])} now, {W.pc(v[1])} with a win, {W.pc(v[2])} with a loss" for t, v in g["chance"].items())
    out = [(gotw(week, g), f'The Fine Print NFL Week {week} Game of the Week, {dt.date.fromisoformat(g["date"]):%A} {g["time"]} ET. {say(g)}. {GOALS[g["goal"]]}: {ch}.')]
    out += [(slate(week, p, k, len(parts)), f"NFL Week {week}, our modeled winner and final score for every game{f", part {k} of {len(parts)}" if len(parts) > 1 else ""}. " + "; ".join(map(say, p)) + ".") for k, p in enumerate(parts, 1)]
    if len(D["need"]) >= 3:
        out.append((need(week, D["need"]), f"Who needs a win most in NFL Week {week}: playoff chance now, with a win, with a loss. "
                    + "; ".join(f'{N[r["team"]]} {W.pc(r["now"])}, {W.pc(r["win"])}, {W.pc(r["loss"])}' for r in D["need"]) + "."))
    return [(p, a[:1000]) for p, a in out]
