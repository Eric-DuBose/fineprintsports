"""One phone card: the NFL playoff picture if every live score holds (Eric, Dec 27 2026). For Eric; nothing posts it.

    python -m visual.phone.nfl_live_picture result.json out/live_picture     # result.json: nfl/live_picture.py --out

Every number comes from nfl/live_picture.py's result, so the card and the written read can't disagree.
"""
import datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nfl", ROOT): sys.path.insert(0, str(p))
import logo_ink, weekly as W   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402
from visual.phone.live import CSS, logo   # noqa: E402

INK = lambda t: logo_ink.PAL["nfl"][t][0]
nm = lambda t: f'<b style="color:{INK(t)}">{W.NICK[t]}</b>'
CARD_CSS = CSS + """
h1.t{font-size:30px;white-space:nowrap;margin:8px 0 2px}.dk{font:500 18px/1.28 Inter;margin-bottom:7px}.dk b{font-weight:800}
.sc6{display:grid;grid-template-columns:repeat(3,1fr);gap:3px 12px;border-top:3px solid #1A1612;padding:6px 0}
.gm{display:flex;align-items:center;justify-content:center;gap:5px;font:600 18px Inter;color:#4A4239;white-space:nowrap}.gm b{font-weight:800;color:#1A1612}.gm .lg{margin:0}
.cf{display:grid;grid-template-columns:1fr 1fr;gap:20px;border-top:3px solid #1A1612;padding-top:4px}
.cf h3{font:800 18px Inter;display:flex;justify-content:space-between;padding-bottom:1px}
.s{display:grid;grid-template-columns:var(--n) 32px 1fr auto;gap:5px;align-items:center;height:26px;border-top:1px solid #1A161226;font:700 17px Inter;white-space:nowrap}
.s b{font:800 18px Inter}.s .no{color:#4A4239}.s.x{background:#E6DED0;border-top:2px solid #1A1612}
.h{display:grid;grid-template-columns:1fr 64px 84px 44px;font:700 16px Inter;color:#4A4239;border-top:3px solid #1A1612;margin-top:7px;padding-top:5px}
.h span:not(:first-child),.o span:not(:first-child){text-align:right}
.o{display:grid;grid-template-columns:1fr 64px 84px 44px;align-items:center;font:600 18px Inter;border-top:1px solid #1A161226;height:25px;white-space:nowrap}.o b{font-weight:800}
.fl{font:600 18px/1.3 Inter;padding-top:3px}.fl b{font-weight:800}.fh{font:700 16px Inter;color:#4A4239;border-top:3px solid #1A1612;margin-top:7px;padding-top:5px}
"""


def names(ts):
    ts = [nm(t) for t in ts]
    return ts[0] if len(ts) == 1 else ", ".join(ts[:-1]) + " and " + ts[-1]


def story(T):
    """Who moves in and out, then what gets settled."""
    into = [t for t, v in T.items() if v["rank"] <= 7 < v["rank0"]]; out = [t for t, v in T.items() if v["rank0"] <= 7 < v["rank"]]
    new = lambda k: [t for t, v in T.items() if v["settled"] == k and v["settled0"] != k]
    s = [f"The {names(into)} move in and the {names(out)} drop out." if into else "The same 14 teams stay in the playoff field."]
    if new("division"): s.append(f"The {names(new('division'))} win the division.")
    if new("berth"): s.append(f"The {names(new('berth'))} clinch a playoff spot.")
    if new("out"): s.append(f"The {names(new('out'))} are eliminated.")
    return " ".join(s)


def movers(T, n=4):
    """The odds that changed most since kickoff: playoff odds first (Eric, Dec 27 2026), then the biggest division move of a team not listed."""
    d = lambda t, k: round(T[t][k] * 100) - round(T[t][k + "0"] * 100)
    near = lambda t: min(T[t]["playoffs"], T[t]["playoffs0"]) >= .97   # as good as in: its division move says more
    po = sorted((t for t in T if abs(d(t, "playoffs")) >= 2 and not near(t)), key=lambda t: -abs(d(t, "playoffs")))[:n - 1]
    dv = sorted((t for t in T if t not in po and abs(d(t, "division")) >= 2), key=lambda t: -abs(d(t, "division")))[:n - len(po)]
    return [(t, "playoffs", d(t, "playoffs")) for t in po] + [(t, "division", d(t, "division")) for t in dv]


def flip_line(f):
    """'If the Browns come back on the Ravens: Browns in at 6, Patriots out.' None when no seed changes."""
    if not f["moves"]: return None
    key = lambda m: (not (m[2] <= 7 < m[1]), not (m[1] <= 7 < m[2]), m[2])
    say = lambda m: f"{nm(m[0])} in at {m[2]}" if m[1] > 7 else f"{nm(m[0])} out" if m[2] > 7 else f"{nm(m[0])} {m[1]} to {m[2]}"
    return f"{nm(f['winner'])} beat {nm(f['loser'])}: " + ", ".join(map(say, sorted(f["moves"], key=key)[:2]))


def final(r):
    return all(g["state"] == "post" for g in r["games"])


def all_day(r):
    """The result covers a whole day (nfl/live_picture.py --day), not one window."""
    k = [dt.datetime.fromisoformat(str(g["kick"])) for g in r["games"]]
    return max(k) - min(k) > dt.timedelta(hours=2)


def slot(r):
    """'1 PM', '4 PM' or '8 PM': the window the games kicked off in."""
    h = dt.datetime.fromisoformat(str(r["games"][0]["kick"])).hour
    return f"{'1' if h < 15 else '4' if h < 19 else '8'} PM"


def finals(r):
    """'1 PM finals', '8 PM final' or 'Monday final'."""
    k = dt.datetime.fromisoformat(str(r["games"][0]["kick"]))
    return (f"{k:%A}" if k.weekday() != 6 else slot(r)) + (" final" if len(r["games"]) == 1 else " finals")


def title(r):
    """'NFL Week 16: If 1 PM games hold' (Eric, Dec 27 2026)."""
    if len(r["games"]) == 1: what = "this score holds"
    else: what = f"{slot(r)} games hold"
    if all_day(r): return f"NFL Week {r['week']}: After {dt.datetime.fromisoformat(str(r['games'][0]['kick'])):%A}" + ("" if final(r) else " so far")
    if final(r): return f"NFL Week {r['week']}: {finals(r)} {'is' if len(r['games']) == 1 else 'are'} in"
    return f"NFL Week {r['week']}: If {what}"


def card(r, when):
    T = r["teams"]; moved = any(v["rank"] != v["rank0"] and min(v["rank"], v["rank0"]) <= 8 for v in T.values())
    def side(t, s, o): return f'{logo("nfl", t, 32, 25)}' + (f"<b>{s}</b>" if s >= o else f"<span>{s}</span>")
    scores = "".join(f'<div class="gm">{side(g["away"], g["as"], g["hs"])}<span></span>{side(g["home"], g["hs"], g["as"])}</div>' for g in r["games"])
    def row(t, v):
        a = "" if not moved or v["rank"] == v["rank0"] else '<span class="up">▲</span>' if v["rank"] < v["rank0"] else '<span class="dn">▼</span>'
        return f'<div class="s{" x" if v["rank"] == 8 else ""}"><span class="no">{v["rank"]}{a}</span>{logo("nfl", t, 32, 24)}{nm(t)}<span>{v["rec"]}</span></div>'
    conf = "".join(f'<div style="--n:{34 if moved else 14}px"><h3>{c}</h3>' + "".join(row(t, v) for t, v in sorted(T.items(), key=lambda kv: kv[1]["rank"]) if v["conf"] == i and v["rank"] <= 8) + "</div>"
                   for i, c in enumerate(("AFC", "NFC")))
    what = lambda t, k: "make the playoffs" if k == "playoffs" else f"win the {W.DIV_OF[t]}"
    mv = "".join(f'<div class="o"><span>{nm(t)} {what(t, k)}</span><span>{W.pc(T[t][k + "0"])}</span><span><b>{W.pc(T[t][k])}</b></span><span class="{"up" if d > 0 else "dn"}">{"▲" if d > 0 else "▼"}{abs(d)}</span></div>' for t, k, d in movers(T))
    done = final(r); left = {str(f['kick']) for f in r.get('next', [])}
    ahead = f"What {dt.datetime.fromisoformat(left.pop()):%A} night could change" if len(left) == 1 else "What the next games could change"
    big = lambda f: -max((abs(min(b, 8) - min(a, 8)) for _, a, b in f["moves"]), default=0)
    fl = [x for x in map(flip_line, sorted(r["next"] if done else r["flips"], key=big)) if x][:2]
    if done and len(fl) == 1 and len({frozenset((f['winner'], f['loser'])) for f in r['next']}) > 1: fl.append("No other game left this week moves a seed by itself.")
    body = (f'<h1 class="t">{title(r)}</h1><div class="dk">{story(T)}</div><div class="sc6">{scores}</div><div class="cf">{conf}</div>'
            + (f'<div class="h"><span>How our odds changed</span><span>Kickoff</span><span>{"Now" if done else "If it holds"}</span><span></span></div>{mv}' if mv else '<div class="fh">How our odds changed</div><div class="fl">No team\'s playoff or division odds moved 2 points.</div>' if done else "")
            + ("" if done and not r.get("next") else f'<div class="fh">{ahead if done else "What a comeback would change"}</div>' + ("".join(f'<div class="fl">{x}</div>' for x in fl) or '<div class="fl">No single result changes a seed.</div>')))
    if done: when = dt.datetime.fromisoformat(str(r["games"][0]["kick"]))   # finals carry the day they were played, even when drawn later
    return shell("football", body, eyebrow=f"{when:%a}, {when:%b} {when.day}", css=CARD_CSS, size=CARD_TALL,
                 source=(f"{dt.datetime.fromisoformat(str(r['games'][0]['kick'])):%A} finals." if all_day(r) else f"{finals(r)} only.") + " Shaded: first out" if done else f"Scores at {when:%-I:%M %p} ET. Shaded: first out")


if __name__ == "__main__":
    r = json.loads(pathlib.Path(sys.argv[1]).read_text())
    print(*render([card(r, dt.datetime.fromisoformat(r["at"]))], sys.argv[2], size=CARD_TALL))
