"""Four phone cards for an NFL game recap. DRAFT: nothing posts these until Eric approves them.
In order: the score and the biggest play, how it swung, who won it, deserve to win. `from_recap` reads the names nfl/recap.py has
after it builds the full page, so the numbers always agree. Card 1 has to read in a phone feed without a tap (Dec 25 2026: a
reader said the full page had "too much in one place").
"""
import html

from visual.cards import shell
from visual.phone.live import logo, CSS as BASE, PAPER, INK
from visual.platforms import CARD_TALL

esc = lambda s: html.escape(str(s))
GREY = "#4A4239"
CSS = BASE + """
.sc1{display:flex;align-items:center;gap:14px;font:800 46px/1.1 Inter;margin:8px 0}.sc1 .n{flex:1}.sc1 b{font-size:66px;letter-spacing:-.02em}
.rc{font:600 18px Inter;color:#4A4239;margin-left:4px}
.k{font:800 18px Inter;letter-spacing:.08em;color:#B4361B}
.play{font:700 31px/1.25 Inter;margin:8px 0 0}
.wp{display:flex;align-items:baseline;gap:14px;margin-top:6px;font:800 76px/1 Inter;letter-spacing:-.03em}.wp i{font:700 40px Inter;color:#4A4239}
.cap{font:600 21px/1.3 Inter;color:#4A4239;margin-top:6px}
h1.t{font-size:34px;margin:12px 0 6px}
.kp{display:grid;grid-template-columns:34px 1fr auto;gap:8px;align-items:center;border-bottom:1px solid #1A161230;flex:1;font:600 19px/1.25 Inter}
.num{width:28px;height:28px;border-radius:50%;background:#1A1612;color:#F4EFE6;font:800 17px/28px Inter;text-align:center}
.kp small{display:block;font:600 16px Inter;color:#4A4239}.kp em{font:800 19px Inter;font-style:normal;white-space:nowrap}
.pl{display:grid;grid-template-columns:1fr auto;align-items:center;gap:8px;border-bottom:1px solid #1A161230;flex:1;font:800 21px/1.2 Inter}
.pl small{display:block;font:500 17px Inter;color:#1A1612}.pl em{font:800 26px Inter;font-style:normal}
.tmh{display:flex;align-items:center;gap:8px;font:800 19px Inter;margin-top:10px;border-bottom:2px solid #1A1612;padding-bottom:3px}
.big{font:800 58px/1.05 Inter;letter-spacing:-.02em;margin:6px 0}
.vd{font:700 26px/1.3 Inter;margin:4px 0 12px}
.un{display:flex;justify-content:space-between;align-items:center;gap:10px;border-bottom:1px solid #1A161230;flex:1;font:700 21px/1.25 Inter}
.un b{font:800 34px Inter;white-space:nowrap}.un small{display:block;font:600 16px Inter;color:#4A4239}
"""


def chart(d, w=488, h=270):
    """Win chance for the winner over the game, with the numbered plays on the line."""
    end = d["end"]; top = 8; H = h - 34
    X = lambda m: w * m / end; Y = lambda v: top + H * (1 - v); mid = Y(.5)
    pts = " ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in d["series"])
    cw, cl = d["col"][d["win"]], d["col"][d["lose"]]
    area = lambda f, c: f'<path d="M0,{mid:.1f} ' + " ".join(f"L{X(m):.1f},{Y(f(v, .5)):.1f}" for m, v in d["series"]) + f' L{w},{mid:.1f}Z" fill="{c}" fill-opacity=".25"/>'
    o = area(max, cw) + area(min, cl) + f'<line x1="0" x2="{w}" y1="{mid}" y2="{mid}" stroke="{INK}" stroke-opacity=".5"/>'
    o += f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round"/>'
    for i, k in enumerate(d["plays"], 1):
        x, y = X(k["min"]), Y(k["after"])
        o += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="{INK}"/><text x="{x:.1f}" y="{y + 5.8:.1f}" text-anchor="middle" font-size="16" font-weight="800" fill="{PAPER}">{i}</text>'
    for q in range(4):
        o += f'<text x="{X(7.5 + 15 * q):.1f}" y="{h - 4}" text-anchor="middle" font-size="16" font-weight="700" fill="{GREY}">Q{q + 1}</text>'
    for y, t in ((24, d["win"]), (H - 2, d["lose"])):
        o += f'<text x="4" y="{y}" font-size="18" font-weight="800" fill="{d["col"][t]}" stroke="{PAPER}" stroke-width="5" paint-order="stroke">{esc(d["nick"][t])}</text>'
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">{o}</svg>'


def cards(d):
    """[(key, page, alt)] in posting order, from plain numbers (see from_recap for the names)."""
    W, L, nick, col, sc = d["win"], d["lose"], d["nick"], d["col"], d["sc"]
    mk = lambda body, src: shell("football", body, eyebrow=f"NFL · WEEK {d['week']} FINAL", css=CSS, size=CARD_TALL, source=src)
    final = f"{nick[W]} {sc[W]}, {nick[L]} {sc[L]}"
    out = []

    big = d["big"]; before, after = round(big["before"] * 100), round(big["after"] * 100)
    rows = "".join(f'<div class="sc1" style="color:{col[t]}">{logo("nfl", t, 72, 60)}<span class="n">{esc(nick[t])}<span class="rc"> {d["rec"][t]}</span></span><b>{sc[t]}</b></div>' for t in (W, L))
    out.append(("score", mk(
        f'<div style="margin-top:14px">{rows}</div><div style="border-top:3px solid {INK};margin:14px 0 0"></div>'
        f'<div style="margin:auto 0"><div class="k">THE BIGGEST PLAY</div><div class="play">{esc(big["text"])}</div>'
        f'<div class="wp" style="color:{col[W]};margin-top:22px"><i>{before}%</i><i>→</i>{after}%</div><div class="cap">{esc(nick[W])} chance to win</div></div>',
        "Win chance is our own model"),
        f"{final}. The biggest play: {big['text']} The {nick[W]}' chance to win went from {before}% to {after}%."))

    if d.get("series"):
        lst = "".join(f'<div class="kp"><span class="num">{i}</span><span>{esc(k["short"])}<small>{k["when"]}</small></span>'
                      f'<em style="color:{col[W] if k["after"] >= k["before"] else col[L]}">{round(k["before"] * 100)}% → {round(k["after"] * 100)}%</em></div>'
                      for i, k in enumerate(d["plays"], 1))
        out.append(("swing", mk(f'<h1 class="t">How it swung</h1>{chart(d)}<div style="display:flex;flex-direction:column;flex:1;margin-top:6px">{lst}</div>',
                                f"{nick[W]} chance to win, our model"),
                    f"{final}. {nick[W]} win chance over the game. " + " ".join(f"{k['short']}, {k['when']}: {round(k['before'] * 100)}% to {round(k['after'] * 100)}%." for k in d["plays"])))

    if d.get("players"):
        p = d["potg"]
        body = (f'<h1 class="t">Who won it</h1><div style="border-left:6px solid {col[p["team"]]};padding:4px 0 6px 14px">'
                f'<div class="k">PLAYER OF THE GAME</div><div style="display:flex;justify-content:space-between;align-items:center">'
                f'<div><div style="font:800 32px Inter;color:{col[p["team"]]}">{esc(p["name"])}</div><div style="font:500 19px Inter">{esc(p["line"])}</div></div>'
                f'<div class="big" style="color:{col[p["team"]]}">{p["share"]}</div></div></div>')
        for t in (W, L):
            body += '<div class="k" style="margin-top:10px">MOST IMPACT ON WIN CHANCE</div>' if t == W else ''
            body += f'<div class="tmh" style="color:{col[t]}">{logo("nfl", t, 30, 24)}{esc(nick[t])}</div>' + "".join(
                f'<div class="pl"><span>{esc(r["name"])}<small>{esc(r["pos"])} · {esc(r["line"])}</small></span><em style="color:{col[t]}">{r["share"]}</em></div>' for r in d["players"][t])
        out.append(("players", mk(body, "Change in win chance, half of each play"),
                    f"{final}. Player of the game: {p['name']}, {p['line']}, {p['share']}. "
                    + " ".join(f"{nick[t]}: " + "; ".join(f"{r['name']} {r['share']}" for r in d["players"][t]) + "." for t in (W, L))))

    if d.get("units"):
        fav = W if d["dtw"] >= .5 else L; share = round(max(d["dtw"], 1 - d["dtw"]) * 100)
        un = "".join(f'<div class="un"><span>{esc(u["label"])}<small>{esc(u["note"])}</small></span><b style="color:{col[u["team"]]}">{u["value"]}</b></div>' for u in d["units"])
        out.append(("deserve", mk(
            f'<h1 class="t">Who deserved it</h1><div class="big" style="color:{col[fav]}">{esc(nick[fav])} {share}%</div>'
            f'<div class="cap" style="margin:0 0 16px">of replays of the same plays won by the {esc(nick[fav])}</div><div class="vd">{esc(d["verdict"])}</div>'
            f'<div style="display:flex;flex-direction:column;flex:1">{un}</div>', "Points vs. an average team"),
            f"{final}. Deserve to win: {nick[fav]} {share}%. {d['verdict']} " + " ".join(f"{u['label']}: {u['value']} {u['note']}." for u in d["units"])))
    return out


def from_recap(R):
    """The card numbers out of nfl/recap.py's names, after it has built the full page."""
    W, L, nick, col = R["WIN"], R["LOSE"], R["NICK"], R["COL"]; g, full, sg = R["g"], R["full"], R["sg"]; home = W == R["HOME"]
    ord_ = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}

    def short(t):   # team codes read as names: "HOU fumble lost" -> "Texans fumble lost"
        return " ".join(nick.get(w.rstrip(":"), w.rstrip(":")) + (":" if w.endswith(":") else "") for w in t.split(" "))

    def play(r):
        name = lambda pid, fb: full(pid, "") or (R["nm_"](fb) if isinstance(fb, str) else "")
        qb = name(r.passer_player_id, r.passer_player_name); y = int(r.yards_gained) if r.yards_gained == r.yards_gained else 0
        if r.interception == 1: s = f"{name(r.interception_player_id, None)} intercepted {qb}"
        elif r.touchdown == 1 and r.pass_touchdown == 1: s = f"{qb} threw a {y}-yard touchdown pass to {name(r.receiver_player_id, r.receiver_player_name)}"
        elif r.touchdown == 1 and r.rush_touchdown == 1: s = f"{name(r.rusher_player_id, r.rusher_player_name)} ran {y} yards for a touchdown"
        else: s = R["ptitle"](r, True)
        hs, as_ = (r.posteam_score, r.defteam_score) if r.posteam == R["HOME"] else (r.defteam_score, r.posteam_score)
        sw, sl = (hs, as_) if home else (as_, hs)
        state = (f"the score tied {int(sw)}-{int(sl)}" if sw == sl else f"the {nick[W]} up {int(sw)}-{int(sl)}" if sw > sl else f"the {nick[L]} up {int(sl)}-{int(sw)}")
        q = int(r.qtr); when = f"in the {ord_[q]} quarter" if q < 5 else "in overtime"
        before = float(r.w); return {"text": f"{s} {when}, with {state}.", "short": short(R["ptitle"](r, True)), "when": f"Q{q} {r.time[1:] if r.time.startswith('0') else r.time}" if q < 5 else f"OT {r.time}",
                                     "min": float(r.t) / 60, "before": before, "after": before + float(r.wa)}

    keyp = R["keyp"]; plays = [play(r) for _, r in keyp.iterrows()]
    big = plays[int(keyp.wa.abs().values.argmax())]
    end = R["TMAX"] / 60
    series = [(s / 60, w if home else 1 - w) for s, w in R["ser"]]
    PLY, potg, pid = R["PLY"], R["potg"], R["potg_id"]
    def top(t):
        x = PLY[(PLY.team == t) & (PLY.index != pid)].sort_values("wpa", key=abs, ascending=False).head(3).sort_values("wpa", ascending=False)
        return [{"name": r["name"], "pos": R["posn"](r), "line": R["pline"](i), "share": sg(r.wpa * 50, 0) + "%"} for i, r in x.iterrows()]
    RP, HOME = R["RP"], R["HOME"]
    units = [{"label": f"{nick[t]} with the ball", "note": "points vs. an average offense", "team": t, "value": R["z0"](RP["u"][t, "ball"], 1)} for t in (W, L)]
    st = HOME if RP["st"] >= 0 else R["AWAY"]
    units.append({"label": "Special teams", "note": f"points of edge to the {nick[st]}", "team": st, "value": R["z0"](abs(RP["st"]), 1)})
    return {"week": int(R["gm"].week), "win": W, "lose": L, "nick": nick, "col": col, "sc": R["SC"], "rec": {t: R["rec"](t) for t in (W, L)},
            "big": big, "plays": plays, "series": series, "end": end,
            "potg": {"name": potg["name"], "team": potg.team, "line": R["potg_stat"], "share": sg(potg.wpa * 50, 0) + "%"},
            "players": {t: top(t) for t in (W, L)}, "dtw": float(R["DW"]), "verdict": R["auto_head"], "units": units}
