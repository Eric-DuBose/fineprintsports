"""One phone card: the chase for the No. 1 pick if every live score holds (Eric, Dec 27 2026).

    python -m visual.phone.nfl_live_draft draft.json out/live_draft     # draft.json: nfl/live_draft.py --out
"""
import datetime as dt, json, pathlib, sys

from visual.phone.nfl_live_picture import CARD_CSS, CARD_TALL, INK, ROOT, W, final, logo, nm, render, shell, slot

OWNER = {"IND": "NYJ", "DAL": "NYJ", "GB": "DAL", "LA": "CLE"}   # 2027 first-round picks traded (NFL.com, Dec 27 2026)
CSS = CARD_CSS + """
.bg{display:flex;align-items:center;justify-content:center;gap:12px;border-top:3px solid #1A1612;padding:8px 0;font:800 30px Inter}.bg i{font:600 17px Inter;color:#4A4239;margin:0 6px}
.d{display:grid;grid-template-columns:22px 34px 1fr 52px 68px 72px 48px;gap:5px;align-items:center;height:35px;border-top:1px solid #1A161226;font:700 18px Inter;white-space:nowrap}
.d>span:nth-child(n+4){text-align:right}.d b{font:800 20px Inter}.d .no{color:#4A4239}.d em{font:600 16px Inter;color:#4A4239;margin-left:5px}.d.hd{height:27px;font:700 16px Inter;color:#4A4239;border-top:3px solid #1A1612}
.w{font:600 18px/1.36 Inter;padding-top:4px}.w b{font-weight:800}
"""


def card(r, n=7):
    N, B = r["now"], r["before"]; at = dt.datetime.fromisoformat(r["at"]); order = sorted(N, key=lambda t: N[t]["pick"]); a, b = order[:2]
    was = next(t for t in B if B[t]["pick"] == 1); tied = N[a]["rec"] == N[b]["rec"]
    d = lambda t: round(N[t]["first"] * 100) - round(B.get(t, {"first": 0})["first"] * 100)
    def row(t):
        c = d(t); arrow = f'<span class="{"up" if c > 0 else "dn"}">{"▲" if c > 0 else "▼"}{abs(c)}</span>' if c else "<span></span>"
        to = f'<em>to {W.NICK[OWNER[t]]}</em>' if t in OWNER else ""
        return f'<div class="d"><span class="no">{N[t]["pick"]}</span>{logo("nfl", t, 34, 27)}<span>{nm(t)}{to}</span><span>{N[t]["rec"]}</span><span>{W.pc(B.get(t, {"first": 0})["first"])}</span><span><b>{W.pc(N[t]["first"])}</b></span>{arrow}</div>'
    done = final(r); wins = lambda t: int(N[t]["rec"].split("-")[0])
    dek = f"If {slot(r)} games hold, the {nm(a)} " + (f"pass the {nm(was)} for the top pick." if was != a else "keep the top pick.")
    key = next((g for g in r["games"] if {g["away"], g["home"]} == {a, b}), None); why = []
    big = ""
    if key:
        big = (f'<div class="bg">{logo("nfl", key["away"], 50, 38)}{key["as"]}<i>{key["detail"].replace(" - 4th", " left in the 4th")}</i>{logo("nfl", key["home"], 50, 38)}{key["hs"]}</div>')
        F = r["flips"][f"{key['away']}@{key['home']}"]; lose = key["away"] if key["as"] < key["hs"] else key["home"]; top = max(F, key=lambda t: F[t]["first"])
        why.append(f"If the {nm(lose)} come back and win, the {nm(top)} go to {W.pc(F[top]['first'])}.")
    if done:
        why = []; top_wins = wins(a) + len(r["left"][a])   # the most games the leader can still win
        dek = f"The {nm(a)} " + ("keep the top pick" if was == a else f"pass the {nm(was)} for the top pick") + f" after the {slot(r)} games."
        if top_wins - 1 < min(wins(t) for t in N if t != a):
            why = [f"One more {nm(a)} loss locks up the No. 1 pick.", f"The {nm(b)} can only pass them if the {nm(a)} win out."]
    if tied: why.insert(0, f"Same record, so the easier schedule picks first. Opponents' win rate: {nm(a)} {N[a]['sos']:.3f}, {nm(b)} {N[b]['sos']:.3f}.".replace(" 0.", " ."))
    say = lambda x: f"{x.split()[0]} {W.NICK[x.split()[1]]}"
    left = "".join(f'<div class="w">{nm(t)}: {", ".join(map(say, r["left"][t]))}</div>' for t in order[:3])
    body = (f'<h1 class="t">Chase for the No. 1 pick</h1><div class="dk">{dek}</div>{big}'
            f'<div class="d hd"><span></span><span></span><span>Draft order</span><span></span><span>Kickoff</span><span>{"Now" if done else "If holds"}</span><span></span></div>{"".join(map(row, order[:n]))}'
            f'<div class="fh">Why it matters</div>' + "".join(f'<div class="w">{x}</div>' for x in why) + f'<div class="fh">Games left</div>{left}')
    return shell("football", body.replace(">Why it matters<", ">How it gets settled<"), eyebrow=f"NFL Week {r['week']}", css=CSS, size=CARD_TALL, source=(f"{slot(r)} finals only" if done else f"{at:%-I:%M %p} ET") + ". %: our odds of No. 1")


if __name__ == "__main__":
    print(*render([card(json.loads(pathlib.Path(sys.argv[1]).read_text()))], sys.argv[2], size=CARD_TALL))
