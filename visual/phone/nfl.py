"""NFL phone-first mockups: Tuesday standings, Wednesday preview, game recap. Beta, not wired into posting.

    python3 -m visual.phone.nfl standings visual/phone/nfl_standings_wk14.json --out out/visual/nfl_standings_wk14
    python3 -m visual.phone.nfl preview graphics/nfl/weekly/nfl_schedule_2026-12-16.json --out out/visual/nfl_preview_wk15
    python3 -m visual.phone.nfl recap graphics/nfl/2026-12-17/2026_15_SF_LAC.json --out out/visual/nfl_recap_SF_LAC

Each set is 4 cards at 3:4 (1080x1440), the tallest shape X and Instagram show uncropped. Card 1 is the lead: one
story a casual fan gets in a glance. The rest are the swipe-through. The full newspaper graphic moves to the website.
House rules: one font (Inter), no bar/pie/donut charts, modeled winner in plain text in team color, no text under 16 px.
"""
import argparse, csv, datetime as dt, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nfl"))
from brand import team_logo   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD_TALL   # noqa: E402
import weekly   # noqa: E402  (team inks and nicknames, same as the full graphics)

INK, MUTE, RED, GREEN, RULE = "#1A1612", "#4A4239", "#B4361B", "#1D7A3A", "#1A161226"
SITE = "More on fineprintsports.com"

CSS = """
h1{font-size:32px;margin:12px 0 4px}
.deck{font:500 20px/1.32 Inter;margin:2px 0 10px}
.sec{font:800 16px Inter;letter-spacing:.08em;text-transform:uppercase;margin-top:12px;padding-bottom:3px;border-bottom:2px solid #1A1612}
.row{display:grid;align-items:center;padding:6px 0;border-bottom:1px solid #1A161226;font:600 20px Inter}
.row .n{font-weight:800;display:flex;align-items:center;gap:8px;white-space:nowrap}
.row .r{text-align:right;font-weight:800;white-space:nowrap}
.row .m{text-align:right;color:#4A4239;font-weight:600;white-space:nowrap}
.hd{display:grid;font:700 16px Inter;color:#4A4239;padding:6px 0 2px}
.hd span{text-align:right}
.hd span:first-child{text-align:left}
.up{color:#1D7A3A}.dn{color:#B4361B}.eq{color:#4A4239}
.big{font:800 64px/1 Inter;letter-spacing:-.03em}
.bigl{font:700 20px/1.3 Inter;margin-top:4px}
.sd{display:inline-block;width:26px;text-align:center;font:800 16px Inter;color:#4A4239}
.cut{border-bottom:2px dashed #1A1612}
.vs{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:10px}
.box{border:2px solid #1A1612;padding:10px 12px}
.box .k{display:block;margin-bottom:6px}
.box .s{font:800 26px/1.15 Inter}
.box .s2{font:600 20px/1.2 Inter;color:#4A4239}
.score{display:grid;grid-template-columns:1fr auto;align-items:center;font:800 38px/1.1 Inter;letter-spacing:-.02em;padding:4px 0}
.score small{display:block;font:600 16px Inter;color:#4A4239;letter-spacing:0}
.ls{display:grid;grid-template-columns:1fr repeat(4,34px) 50px;font:600 18px Inter;color:#4A4239;padding:2px 0}
.ls span{text-align:right}
.ls b{color:#1A1612}
.play{display:grid;grid-template-columns:1fr 160px;gap:10px;align-items:baseline;padding:8px 0;border-bottom:1px solid #1A161226}
.play .t{font:700 16px Inter;color:#4A4239;display:block}
.play .d{font:600 20px/1.25 Inter}
.play .w{font:800 22px Inter;text-align:right;white-space:nowrap}
.note{font:500 18px/1.35 Inter;margin-top:10px}
.board{display:flex;gap:28px;margin-top:8px;font:800 34px Inter;color:#B4361B}
"""


def nick(t): return weekly.NICK.get(t, t)
def ink(t): return weekly.ink(t)
def logo(t, h=24): return team_logo("nfl", t, h=h)
def tn(t, h=24): return f'{logo(t, h)}<span style="color:{ink(t)}">{html.escape(nick(t))}</span>'
def md(iso): d = dt.date.fromisoformat(iso); return f"{d:%b} {d.day}"
def nth(n): return ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"][n] if n <= 10 else str(n)
def ah(x, away):
    """(team, pts, team, pts) with the picked winner first (Eric, Dec 20: picks and finals lead with the winner's score)."""
    x = tuple(x)
    return x if x[1] >= x[3] else (x[2], x[3], x[0], x[1])
def card(body, eyebrow, source): return shell("football", body, eyebrow=eyebrow, source=source, size=CARD_TALL, css=CSS)


def chg(x, unit=""):
    x = round(x)
    return (f'<span class="up">▲{x}{unit}</span>' if x > 0 else f'<span class="dn">▼{-x}{unit}</span>' if x < 0
            else '<span class="eq">no change</span>')


def pct(x): return "<1%" if 0 < x < 1 else f"{x:.0f}%"


# ---------------------------------------------------------------- Tuesday standings
def standings(d):
    wk, pub = d["week"], md(d["published"])
    eb = f"NFL · after week {wk}"
    allt = d["AFC"] + d["NFC"]
    mv = sorted(allt, key=lambda r: r["po"] - r["po_prev"])
    ups, downs = [r for r in mv[::-1] if r["po"] > r["po_prev"]][:4], [r for r in mv if r["po"] < r["po_prev"]][:4]
    g = "grid-template-columns:1fr 70px 132px"
    hd = f'<div class="hd" style="{g}"><span></span><span>Week {wk - 1}</span><span>Now</span></div>'
    line = lambda r: (f'<div class="row" style="{g}"><span class="n">{tn(r["t"])}<span class="m">{r["rec"]}</span></span>'
                      f'<span class="m">{pct(r["po_prev"])}</span><span class="r">{pct(r["po"])}&nbsp;&nbsp;{chg(r["po"] - r["po_prev"])}</span></div>')
    top = ups[0]
    c1 = card(f'<h1>Week {wk} moved the playoff race</h1>'
              f'<div class="deck">The {nick(top["t"])} went from a coin flip to {top["po"]}% to make the playoffs. '
              f'The {nick(downs[0]["t"])} fell from {downs[0]["po_prev"]}% to {downs[0]["po"]}%.</div>'
              f'<div class="sec" style="color:{GREEN}">Playoff chances up</div>{hd}{"".join(line(r) for r in ups)}'
              f'<div class="sec" style="color:{RED}">Playoff chances down</div>{hd}{"".join(line(r) for r in downs)}',
              eb, f"10,000 season simulations · {SITE}")

    def conf(c):
        rows = d[c]
        g2 = "grid-template-columns:1fr 64px 56px 108px"
        out = [f'<div class="hd" style="{g2}"><span>Seed</span><span>W-L</span><span>Streak</span><span>Playoffs</span></div>']
        for r in rows:
            cls = " cut" if r["seed"] == 7 else ""
            out.append(f'<div class="row{cls}" style="{g2}"><span class="n"><span class="sd">{r["seed"]}</span>{tn(r["t"])}</span>'
                       f'<span class="m">{r["rec"]}</span><span class="m">{r["stk"]}</span>'
                       f'<span class="r">{pct(r["po"])}</span></div>')
        lead = rows[0]
        return card(f'<h1>The {c} playoff picture</h1>'
                    f'<div class="deck">If the season ended today. The dashed line is the cut: seeds 1 to 7 get in.</div>'
                    + "".join(out), eb, f"Playoff chances from 10,000 season simulations · {SITE}")

    sb = sorted(allt, key=lambda r: -r["sb"])[:8]
    g3 = "grid-template-columns:1fr 96px 110px"
    rows = "".join(f'<div class="row" style="{g3}"><span class="n">{tn(r["t"])}<span class="m">{r["rec"]}</span></span>'
                   f'<span class="r">{pct(r["sb"])}</span><span class="m">{chg(r["sb"] - r["sb_prev"], " pts")}</span></div>'
                   for r in sb)
    fav = sb[0]
    c4 = card(f'<h1>Who wins the Super Bowl?</h1>'
              f'<div class="deck">The {nick(fav["t"])} are still the favorite at {pct(fav["sb"])}. '
              f'That means 4 out of 5 times, somebody else lifts the trophy.</div>'
              f'<div class="hd" style="{g3}"><span></span><span>Chance</span><span>Since wk {wk - 1}</span></div>{rows}',
              eb, f"10,000 season simulations · {SITE}")
    return [c1, conf("AFC"), conf("NFC"), c4]


# ---------------------------------------------------------------- Wednesday preview
def _eric(week):
    p = ROOT / "nfl/data/eric_picks_2026.csv"
    out = {}
    for r in csv.DictReader(open(p)):
        if int(r["week"]) == week:
            a, h, sa, sh = r["away"], r["home"], int(r["away_score"]), int(r["home_score"])
            out[r["game_id"]] = (a, sa, h, sh) if sa > sh else (h, sh, a, sa)
    return out, {r["game_id"]: (r["gameday"], r["kick_et"]) for r in csv.DictReader(open(p)) if int(r["week"]) == week}


def kick(day, t):
    d = dt.date.fromisoformat(day); h, m = map(int, t.split(":"))
    return f"{d:%a}", f"{(h - 1) % 12 + 1}:{m:02d}"


def preview(d):
    picks, sp, f = d["posted_picks"], d["score_picks"], d["facts"]
    wk = picks[0]["week"]
    eric, when = _eric(wk)
    eb = f"NFL · week {wk} preview"
    gotw = next(p for p in picks if {p["away"], p["home"]} == {weekly_abbr(f["game_of_the_week"][0]), weekly_abbr(f["game_of_the_week"][1])})
    split = [p for p in picks if p["game_id"] in eric and eric[p["game_id"]][0] != p["pick"]]
    g = gotw
    ms, es = sp[g["game_id"]], eric.get(g["game_id"])
    def sc(x):
        x = ah(x, g["away"]); w = x[0] if x[1] > x[3] else x[2]
        return "".join(f'<div class="s" style="color:{ink(t)}">{nick(t)} {p}</div>'
                       for t, p in ((x[0], x[1]), (x[2], x[3])))
    disagree = es and es[0] != ms[0]
    st = json.loads((ROOT / "visual/phone/nfl_standings_wk14.json").read_text())
    ctx = [x for x in st["AFC"] + st["NFC"] if x["t"] in (g["away"], g["home"])]
    head = ("The one game Eric and the Math disagree on" if disagree and len(split) == 1
            else "Game of the Week")
    day, t = kick(*when[g["game_id"]])
    c1 = card(f'<h1>{head}</h1>'
              f'<div class="deck"><b style="color:{ink(g["away"])}">{nick(g["away"])}</b> at <b style="color:{ink(g["home"])}">{nick(g["home"])}</b>, {day} {t} PM ET. '
              f'No game this week moves the playoff picture more.</div>'
              f'<div class="vs"><div class="box"><span class="k">The Math</span>{sc(ms)}'
              f'<div class="s2" style="margin-top:6px">{nick(g["pick"])} win {g["win_pct"]}% of the time</div></div>'
              f'<div class="box"><span class="k">The Eric Equation</span>{sc(es) if es else "<div class=s2>No pick yet</div>"}</div></div>'
              f'<div class="note">We pick the same winner in the other {len(picks) - len(split)} games. '
              f'The season board starts this week at 0-0.</div>'
              f'<div class="sec">Why it matters</div>'
              + "".join(f'<div class="row" style="grid-template-columns:1fr 150px"><span class="n">{tn(x["t"])}<span class="m">{x["rec"]}</span></span>'
                        f'<span class="r">{x["po"]}% playoffs</span></div>' for x in ctx)
              + '<div class="note">Playoff chances before kickoff. Both teams hold a playoff spot today.</div>',
              eb, f"The Fine Print is not a betting service · {SITE}")

    order = sorted(picks, key=lambda p: when[p["game_id"]])
    def slate(ps, title):
        gs = "grid-template-columns:58px 1fr 70px"
        out, last = [], None
        for p in ps:
            dy, tm = kick(*when[p["game_id"]])
            if dy != last:
                out.append(f'<div class="sec">{ {"Thu": "Thursday", "Sat": "Saturday", "Sun": "Sunday", "Mon": "Monday"}.get(dy, dy)}</div>')
                last = dy
            s = ah(sp[p["game_id"]], p["away"]); w = s[0] if s[1] > s[3] else s[2]
            mark = " *" if p in split else ""
            out.append(f'<div class="row" style="{gs}"><span class="m" style="text-align:left">{tm}</span>'
                       f'<span class="n">{logo(w, 22)}'
                       + "".join(f'<span style="color:{ink(t) if t == w else "#1A1612"}">{nick(t)} {q}{"," if i == 0 else mark}</span>'
                                 for i, (t, q) in enumerate(((s[0], s[1]), (s[2], s[3])))) + '</span>'
                       f'<span class="r">{p["win_pct"]}%</span></div>')
        return card(f'<h1 style="font-size:28px">{title}</h1><div class="deck" style="margin:0">The Math\'s score pick, winner first and in team color, with the winner\'s win chance.</div>' + "".join(out), eb,
                    ("* Eric picks the other side · " if any(p in split for p in ps) else "") + "Score picks: the Math")
    c2 = slate(order[:8], f"Week {wk} picks, part 1")
    c3 = slate(order[8:], f"Week {wk} picks, part 2")

    close = [p for p in picks if abs(p["our_line"]) <= 3]
    rec = f["our_record"]
    gc = "grid-template-columns:1fr 150px"
    rows = "".join(f'<div class="row" style="{gc}"><span class="n">{tn(p["away"], 22)}<span class="m" style="font-weight:600">at</span>{tn(p["home"], 22)}</span>'
                   f'<span class="r" style="color:{ink(p["pick"])}">{nick(p["pick"])} {p["win_pct"]}%</span></div>' for p in close)
    c4 = card(f'<h1>{len(close)} coin flips this week</h1>'
              f'<div class="deck">The Math has these within a field goal. Any of them could go either way.</div>{rows}'
              f'<div class="sec">How the Math is doing</div>'
              f'<div class="row" style="{gc}"><span>Picking winners, season</span><span class="r">{rec["straight_up"]}</span></div>'
              f'<div class="row" style="{gc}"><span>Picking winners, week {rec["through_week"]}</span><span class="r">{rec["week_14_straight_up"]}</span></div>'
              f'<div class="row" style="{gc}"><span>Against the spread, season</span><span class="r">{rec["vs_spread_w_l_push"]}</span></div>',
              eb, f"Weeks 1-13 replay the model as it stood at launch · {SITE}")
    return [c1, c2, c3, c4]


def weekly_abbr(name):
    return next(t for t, n in weekly.NICK.items() if n == name)


# ---------------------------------------------------------------- recap
def recap(d):
    f = d["facts"]
    w, l = f["win"], f["lose"]
    gid = d["game_id"]
    wk = int(gid.split("_")[1])
    away, home = gid.split("_")[2], gid.split("_")[3]
    eb = f"NFL · week {wk} final"
    s = f["score"]
    row = lambda t: (f'<div class="score"><span style="color:{ink(t)}">{logo(t, 34)} {nick(t)}'
                     f'<small>{f["records"][t]}</small></span><span style="color:{ink(t)}">{s[t]}</span></div>')
    streak = f["streaks"][w]
    c1 = card(f'<h1>{nth(streak[1] + 1)} straight for the {nick(w)}</h1>{row(away)}{row(home)}'
              f'<div class="deck" style="margin-top:8px">{html.escape(f["deck"]).replace("28-7", "28&#8209;7")}</div>'
              f'<div class="sec">The number</div>'
              f'<div style="display:flex;gap:16px;align-items:baseline;margin-top:6px"><span class="big" style="color:{ink(w)}">99 in 100</span></div>'
              f'<div class="bigl">Replay all {f["dtw"]["n_poss"]} drives 20,000 times and the {nick(w)} win 99 of every 100.</div>',
              eb, SITE)

    plays = []
    for tm, desc, before, dlt in f["turning"][:4]:
        a, b = round(before * 100), round((before + dlt) * 100)
        plays.append(f'<div class="play"><span><span class="t">{tm.replace("Q", "Q", 1)}</span><span class="d">{html.escape(desc)}</span></span>'
                     f'<span class="w">{a}% → <span style="color:{ink(w)}">{b}%</span></span></div>')
    c2 = card(f'<h1>How it swung</h1><div class="deck">The {nick(w)}\' win chance after the biggest plays. '
              f'It never fell below {int(f["min_w"] * 100)}%.</div>{"".join(plays)}'
              f'<div class="note">{re.sub("<[^>]+>", "", f["tp_cap"])}</div>',
              eb, f"Win chance: Fine Print model · {SITE}")

    ph = f["phases"]
    gx = "grid-template-columns:1fr 150px"
    pr = "".join(f'<div class="row" style="{gx}"><span>{k.title()}</span><span class="r" style="color:{ink(v)}">{nick(v)}</span></div>'
                 for k, v in ph.items())
    potg, bil = f["potg"], f["best_in_loss"]
    c3 = card(f'<h1>Who won each side of the ball</h1>{pr}'
              f'<div class="sec">Player of the game</div>'
              f'<div class="row" style="{gx}"><span class="n" style="color:{ink(potg[1])}">{potg[0]}</span><span class="r">+{potg[3]:.1f} pts</span></div>'
              f'<div class="note">24 of 33, 327 yards, 3 touchdowns. Points added over an average quarterback on the same plays.</div>'
              f'<div class="sec">Best on the losing side</div>'
              f'<div class="row" style="{gx}"><span class="n" style="color:{ink(bil[1])}">{bil[0]}</span><span class="r">+{bil[3]:.1f} pts</span></div>'
              f'<div class="note">The Chargers did win special teams. The 49ers made 1 of 3 field goals.</div>',
              eb, f"Points added: Fine Print model · {SITE}")

    eric, _ = _eric(wk)
    sched = json.loads((ROOT / "graphics/nfl/weekly/nfl_schedule_2026-12-16.json").read_text())
    ms, es = sched["score_picks"][gid], eric.get(gid)
    fin = (w, s[w], l, s[l])
    def box(k, x):
        x = ah(x, away); w = x[0] if x[1] > x[3] else x[2]
        return (f'<div class="box"><span class="k">{k}</span>' + "".join(
            f'<div class="s" style="color:{ink(t)}">{nick(t)} {q}</div>' for t, q in ((x[0], x[1]), (x[2], x[3])))
            + '</div>')
    c4 = card(f'<h1>The Eric Equation vs. the Math</h1>'
              f'<div class="vs">{box("The Math", ms)}{box("The Eric Equation", es)}</div>'
              f'<div class="vs" style="grid-template-columns:1fr">{box("Final", fin)}</div>'
              f'<div class="note">{miss(ms, es, fin)}</div>'
              f'<div class="sec">Season board, same games</div><div class="board"><span>Math 1-0</span><span>Eric 1-0</span></div>',
              eb, f"The Fine Print is not a betting service · {SITE}")
    return [c1, c2, c3, c4]


def miss(ms, es, fin):
    right = lambda x: x and x[0] == fin[0]
    who = ("Both called the winner." if right(ms) and right(es) else "Only the Math called the winner." if right(ms)
           else "Only Eric called the winner." if right(es) else "Neither called the winner.")
    if es and tuple(ms) == tuple(es) and ms[0] == fin[0]:
        who += f" Same score pick, and both were {abs(fin[1] - ms[1])} short on each side." if fin[1] - ms[1] == fin[3] - ms[3] > 0 else ""
    return who


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["standings", "preview", "recap"])
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    d = json.loads(pathlib.Path(a.src).read_text())
    pages = {"standings": standings, "preview": preview, "recap": recap}[a.kind](d)
    outs = render(pages, pathlib.Path(a.out) / "phone", size=CARD_TALL)
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
