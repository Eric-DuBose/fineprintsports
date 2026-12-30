"""In-progress card: a team's game so far against its last game at the same point (asset G-109, NHL Desk Editor).

    python3 nhl/lookin/story.py <lookin dir> TBL --head "Better on defense, still no offense" --deck "One shot on goal, and down 2-0 in Carolina." --out DIR

<lookin dir> holds facts.json and events.json from the "NHL live look-in" workflow (nhl/lookin/lookin.py, --data is the quick mode).
Add --last 5 to compare with the average of the last 5 games at the same point (Eric, Dec 29 2026) instead of the last game.
The last game is found in our own play-by-play and scored by the same xG model. Works at any point of any game. Posts nothing.

Eric's layout, Dec 28 2026: score line, one-line headline and deck, xGF and xGA charts, a four-row table. Tonight is solid team color, the
last game is dotted black, lines only (no shot or goal markers), both axes labeled, no "expected" line or column, and each
game's opponent named. Empty-net shots are left out of xG and shots, as on the recaps.
"""
import argparse, datetime as dt, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nhl/lookin", ROOT / "nhl/game", ROOT): sys.path.insert(0, str(p))
from visual.cards import shell, render  # noqa: E402
from visual.platforms import CARD_TALL as SIZE  # noqa: E402
from brand import team_logo  # noqa: E402
import logo_ink  # noqa: E402

INK = "#1A1612"
PLACE = {"ANA": "Anaheim", "BOS": "Boston", "BUF": "Buffalo", "CGY": "Calgary", "CAR": "Carolina", "CHI": "Chicago", "COL": "Colorado", "CBJ": "Columbus",
         "DAL": "Dallas", "DET": "Detroit", "EDM": "Edmonton", "FLA": "Florida", "LAK": "Los Angeles", "MIN": "Minnesota", "MTL": "Montreal", "NSH": "Nashville",
         "NJD": "New Jersey", "NYI": "Islanders", "NYR": "Rangers", "OTT": "Ottawa", "PHI": "Philadelphia", "PIT": "Pittsburgh", "SJS": "San Jose", "SEA": "Seattle",
         "STL": "St. Louis", "TBL": "Tampa Bay", "TOR": "Toronto", "UTA": "Utah", "VAN": "Vancouver", "VGK": "Vegas", "WSH": "Washington", "WPG": "Winnipeg"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}
at = lambda s: (s["period"] - 1) * 1200 + s["sec"]      # seconds since puck drop


def last_game(team, game_id, n=1):
    """The team's latest n finished games before game_id. One game: opponent, home or away, date and scored shots.
    More: every shot from all of them, tagged with the opponent of its game, plus the list of games."""
    import pandas as pd, xg, lookin
    from pregame_v3 import ID
    ab = lambda i: ID.get(int(i), "UTA")
    g = pd.concat(pd.read_csv(f) for f in sorted((ROOT / "nhl/game/data").glob("games_*.csv"))[-2:])
    this = g[g.game_id == game_id]
    day = str(this.date.iloc[0]) if len(this) else str(dt.date.today())
    prev = g[((g.home == team) | (g.away == team)) & (g.date.astype(str) < day) & (g.state == "OFF")].sort_values(["date", "game_id"])
    if n > 1:
        prev = prev.tail(n)
        if len(prev) < n: raise SystemExit(f"{team} has only {len(prev)} finished games to compare with")
        ev = xg.load([str(int(s)) for s in sorted(prev.season.unique())]); ev = ev[ev.game_id.isin(prev.game_id)]
        gone = set(prev.game_id) - set(ev.game_id)
        if gone: raise SystemExit(f"no play-by-play for {sorted(gone)}: refresh the data first")
        sh = xg.features(ev); sh["xg"] = xg.predict(lookin.model(), sh)
        shots = [dict(period=int(r.period), sec=int(r.sec), team=team if ab(r.team_id) == team else "OPP", type=r.type, xg=float(r.xg), goal=int(r.goal),
                      empty_net=bool(r.empty_net), game=int(r.game_id)) for r in sh.itertuples()]
        return dict(n=n, opp="OPP", today=day, shots=shots, games=[dict(id=int(r.game_id), date=str(r.date), home=r.home == team, opp=r.away if r.home == team else r.home,
                    gf=int(r.home_score if r.home == team else r.away_score), ga=int(r.away_score if r.home == team else r.home_score), end=r.last_period) for r in prev.itertuples()])
    prev = prev.iloc[-1]
    ev = xg.load([str(int(prev.season))]); ev = ev[ev.game_id == prev.game_id]
    if ev.empty: raise SystemExit(f"no play-by-play for {team}'s last game {prev.game_id}: refresh the data first")
    sh = xg.features(ev); sh["xg"] = xg.predict(lookin.model(), sh)
    shots = [dict(period=int(r.period), sec=int(r.sec), team=ab(r.team_id), type=r.type, xg=float(r.xg), empty_net=bool(r.empty_net)) for r in sh.itertuples()]
    return dict(opp=prev.away if prev.home == team else prev.home, home=prev.home == team, date=str(prev.date), today=day, shots=shots)


CSS = """.sb{display:flex;align-items:center;justify-content:space-between;margin-top:8px}.sb span{display:flex;align-items:center;gap:10px}.sb b{font:800 32px Inter}.sb .cl{font:700 18px Inter}
h1{font-size:29px;margin:6px 0 4px}.deck{font-size:19px;line-height:1.25;margin-bottom:8px}svg{display:block;flex:none}svg text{font-family:Inter}
.two{display:flex;justify-content:space-between}.lab{font:800 18px Inter;margin:0 0 2px;white-space:nowrap}.yl{font:500 16px Inter;color:#4A4239;margin-bottom:3px}
.key{display:flex;justify-content:center;gap:22px;font:600 16px Inter;margin:3px 0 4px}.key span{display:flex;align-items:center;gap:7px}
table{width:100%;border-collapse:collapse;table-layout:fixed}th{font:700 17px/1.15 Inter;text-align:center;padding:3px 0 5px;border-bottom:2px solid #1A1612;white-space:nowrap}
th:first-child,td:first-child{text-align:left;width:200px}td{text-align:center;font:600 21px Inter;padding:2px 0}td.g{color:#6B6256}.n{background:#E6E0D3}
tr.r td:first-child{font-size:19px}tr.r td.n{font-weight:800;font-size:26px}tr.sec td{font:800 19px Inter;padding:3px 0 0;border-top:1px solid #C9C0AF}tr.first td{border-top:0}"""
DOT = ' stroke-dasharray="0.1 7" stroke-linecap="round"'


def card(F, shots, me, last, head, deck):
    opp = F["home"] if F["away"] == me else F["away"]
    home = F["home"] == me
    cm, co = logo_ink.inks("nhl", me, opp)
    per, over = F["period"], F["through"].startswith(("End", "Final"))
    now = per * 1200 if over and per <= 3 else (per - 1) * 1200 + F["sec"]
    span = min(per, 3) * 1200 if per <= 3 else 3900
    S = [s for s in shots if not s["empty_net"] and at(s) <= now]
    L = [s for s in last["shots"] if not s["empty_net"] and at(s) <= now]
    n = last.get("n", 1)      # more than one game: every number and line is the total divided by the number of games
    if n > 1: L = [dict(s, xg=s["xg"] / n) for s in L if at(s) <= 3600]      # regulation only: not every game had overtime
    tot = lambda q, t, k=1: dict(sog=sum(s["type"] != "missed-shot" for s in q if s["team"] == t) / k, xg=sum(s["xg"] for s in q if s["team"] == t))
    a, b, la, lb = tot(S, me), tot(S, opp), tot(L, me, n), tot(L, last["opp"], n)
    day = f"Last {n}"
    if n == 1:
        d0, d1 = dt.date.fromisoformat(last["date"]), dt.date.fromisoformat(last["today"])
        day = d0.strftime("%A") if (d1 - d0).days <= 6 else f"{d0:%b}. {d0.day}"
    where = lambda h, t: f"{'vs.' if h else 'at'} {PLACE[t]}"
    ref, ref_opp = (f"{day} {where(last['home'], last['opp'])}", PLACE[last["opp"]]) if n == 1 else (f"Last {n} games, average", "Opponents")
    left = 1200 - F["sec"]
    clock = F["through"].split(":")[0] if over else f"{left // 60}:{left % 60:02d} left in the {ORD[per]}" if per <= 3 else "Overtime"
    h_last, h_now = ((f"{day}’s 1st", "Tonight’s 1st") if over and per == 1 else (f"{day} by now", "Tonight") if not over else (f"{day}, same time" if per < 3 else day, "Tonight"))
    if n > 1: h_last = f"Last {n} by now" if now < 3600 else f"Last {n} average"

    PW, PH, PL = 238, 176, 32
    top = max(a["xg"], b["xg"], la["xg"], lb["xg"], 0.5) * 1.06
    x = lambda s: PL + s / span * (PW - PL - 10); y = lambda v: PH - 42 - v / top * (PH - 50)

    def chart(t, lt, c):
        def steps(q, tm):
            v, pts = 0, [(0, 0)]
            for s in sorted((s for s in q if s["team"] == tm), key=at): pts.append((at(s), v)); v += s["xg"]; pts.append((at(s), v))
            return " ".join(f"{x(i):.1f},{y(j):.1f}" for i, j in pts + [(now, v)])
        tick, o = 0.5 if top <= 3 else 1.0 if top <= 5 else 2.0, ""
        for n in range(int(top / tick) + 1):
            o += (f'<line x1="{PL}" x2="{x(span)}" y1="{y(n * tick):.1f}" y2="{y(n * tick):.1f}" stroke="{INK if n == 0 else "#D9D2C4"}" stroke-width="{2 if n == 0 else 1.5}"/>'
                  f'<text x="{PL - 6}" y="{y(n * tick) + 5:.1f}" font-size="16" fill="#4A4239" text-anchor="end">{n * tick:.1f}</text>')
        for m in range(0, span // 60 + 1, 5 if span <= 1200 else 10 if span <= 2400 else 20):
            o += f'<text x="{x(60 * m):.1f}" y="{PH - 23}" font-size="16" fill="#4A4239" text-anchor="middle">{m}</text>'
        o += f'<text x="{(PL + x(span)) / 2:.1f}" y="{PH - 5}" font-size="16" fill="#4A4239" text-anchor="middle">Minutes played</text>'
        line = lambda q, tm, col, w, extra="": f'<polyline points="{steps(q, tm)}" fill="none" stroke="{col}" stroke-width="{w}"{extra}/>'
        return f'<svg width="{PW}" height="{PH}">{o}{line(L, lt, INK, 3.5, DOT)}{line(S, t, c, 5)}</svg>'

    dash = lambda col, w, extra="": f'<svg width="30" height="8"><line x1="2" x2="29" y1="4" y2="4" stroke="{col}" stroke-width="{w}"{extra}/></svg>'
    nm = F["teams"][me]["name"]
    rows = lambda p, q, c: "".join(f'<tr class="r"><td>{lab}</td><td class="g">{(fmt if fmt else ("{:.1f}" if n > 1 else "{:.0f}").format)(p[k])}</td><td class="n" style="color:{c}">{(fmt or "{:.0f}".format)(q[k])}</td></tr>'
                                   for k, lab, fmt in (("sog", "Shots on goal", None), ("xg", "Expected goals", "{:.2f}".format)))
    side = lambda t, c, flip: (f'<span>{team_logo("nhl", t, 34, tight=True)}<b style="color:{c}">{F["teams"][t]["score"]}</b></span>' if not flip else
                               f'<span><b style="color:{c}">{F["teams"][t]["score"]}</b>{team_logo("nhl", t, 34, tight=True)}</span>')
    yl = '<div class="yl">xG added up, shot by shot</div>'
    body = (f'<div class="sb">{side(me, cm, False)}<span class="cl">{clock}</span>{side(opp, co, True)}</div><h1>{head}</h1><div class="deck">{deck}</div>'
            f'<div class="two"><div><div class="lab" style="color:{cm}">{nm} chances (xGF)</div>{yl}{chart(me, me, cm)}</div>'
            f'<div><div class="lab" style="color:{co}">Chances against (xGA)</div>{yl}{chart(opp, last["opp"], co)}</div></div>'
            f'<div class="key"><span>{dash(cm, 5)}{dash(co, 5)}Tonight {where(home, opp)}</span><span>{dash(INK, 4, DOT)}{ref}</span></div>'
            f'<table><tr><th></th><th>{h_last}</th><th class="n">{h_now}</th></tr>'
            f'<tr class="sec first"><td style="color:{cm}">{nm}</td><td></td><td class="n"></td></tr>{rows(la, a, cm)}'
            f'<tr class="sec"><td>Against them</td><td class="g">{ref_opp}</td><td class="n" style="color:{co}">{PLACE[opp]}</td></tr>{rows(lb, b, co)}</table>')
    eyebrow = "Live" if not over else "Final" if F["through"].startswith("Final") else {1: "After one", 2: "After two"}.get(per, "Live")
    return shell("hockey", body, eyebrow=eyebrow, source="Data: NHL. Fine Print model.", size=SIZE, css=CSS), dict(last=la, tonight=a, last_against=lb, tonight_against=b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=pathlib.Path); ap.add_argument("team"); ap.add_argument("--head", required=True); ap.add_argument("--deck", required=True)
    ap.add_argument("--last", type=int, default=1, help="compare with the average of this many past games")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "out/lookin")
    a = ap.parse_args(); me = a.team.upper()
    F = json.loads((a.dir / "facts.json").read_text()); shots = json.loads((a.dir / "events.json").read_text())["shots"]
    if me not in (F["home"], F["away"]): sys.exit(f"{me} isn't in this game ({F['away']} at {F['home']})")
    last = last_game(me, F["game_id"], a.last)
    page, nums = card(F, shots, me, last, a.head, a.deck)
    if a.last > 1: print(F["through"], "| average of:", *(f"{g['date']} {'vs' if g['home'] else 'at'} {g['opp']} {g['gf']}-{g['ga']} {g['end']};" for g in last["games"]))
    else: print(F["through"], "| last game:", last["date"], "vs" if last["home"] else "at", last["opp"])
    print(json.dumps(nums))
    print(render([page], a.out / f"{F['game_id']}_{me.lower()}_vs-last-{'game' if a.last == 1 else a.last}", size=SIZE)[0])      # stops if any text is small or cut off


if __name__ == "__main__":
    main()
