"""The phone cards of an NFL game recap post, picked by Eric Dec 26 2026, in his order: the score and the biggest play, the
matchups, how it swung, deserve to win (the grid). nfl/recap.py draws them in the same run as the full page (`build`), so the
numbers always agree. The other cards here (who won it, by the numbers, drive by drive, how rare, the verdict) are not posted.
A card that fails its layout check means the full page posts alone, as before.
"""
import html
import json
import re

from visual.cards import shell, render
from visual.phone.live import logo, CSS as BASE, PAPER, INK
from visual.platforms import CARD_TALL

PICKS = ("score", "matchups", "swing", "grid")   # Eric, Dec 26: 1, 8, 2, 3 from the menu; the posting order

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
.ls{width:100%;border-collapse:collapse;font:700 24px Inter;margin:8px 0 4px}.ls th{font:700 16px Inter;color:#4A4239;text-align:right}.ls td{text-align:right;padding:4px 0;border-bottom:1px solid #1A161230}.ls td:first-child,.ls th:first-child{text-align:left}
.hr{display:grid;grid-template-columns:118px 1fr;align-items:center;gap:12px;border-bottom:1px solid #1A161230;flex:1}.hr b{font:800 44px Inter;letter-spacing:-.02em;white-space:nowrap}.hr span{font:800 18px/1.25 Inter}.hr small{display:block;font:500 17px Inter}
.rg{width:100%;border-collapse:collapse;font:700 19px Inter;font-variant-numeric:tabular-nums;margin-top:6px}.rg th{text-align:left;font:800 17px Inter;white-space:nowrap;padding:0}.rg th.c{text-align:center;font:700 16px Inter;color:#4A4239;padding-bottom:6px}.rg tr:first-child th:first-child{color:#4A4239}.rg td{text-align:center;height:52px;border-bottom:1px solid #1A161220}
.rg.tied td{height:46px}
.mfin{display:flex;flex-direction:column;align-items:flex-start;gap:6px;margin-top:16px}.mfk{font:800 17px Inter;letter-spacing:.08em}.mfs{color:#F4EFE6;font:800 26px Inter;padding:6px 14px;border-radius:6px}.rgn{font:500 17px/1.35 Inter;margin-top:12px}
.qh{font:800 16px Inter;color:#B4361B;letter-spacing:.08em;border-bottom:2px solid #1A1612;margin-top:4px}
.dv{display:flex;align-items:center;gap:8px;flex:1;min-height:0;font:700 16px Inter}.dv span{padding:0 7px;border-radius:4px;white-space:nowrap;line-height:21px}
.ra{border-top:2px solid #1A161240;padding-top:10px;flex:1}.ra .h{display:flex;justify-content:space-between;align-items:baseline;font:800 18px Inter;letter-spacing:.06em}.ra .h b{font:800 40px Inter;letter-spacing:-.01em}.ra p{margin:2px 0 0;font:500 20px/1.3 Inter}
.mu{display:grid;grid-template-columns:1fr 84px 1fr;gap:6px;align-items:center;border-bottom:1px solid #1A161230;flex:1}.mu b{display:block;font:800 18px Inter;white-space:nowrap}.mu small{display:block;font:500 16px/1.2 Inter}
.mu .m{text-align:center}.mu .m i{display:block;font:800 16px Inter;font-style:normal}.mu .m em{display:inline-block;font:800 17px Inter;font-style:normal;color:#F4EFE6;border-radius:11px;padding:1px 9px;white-space:nowrap}.mu>span:last-child{text-align:right}
.vb{flex:1;border-top:2px solid #1A161240;padding-top:8px}.vb .t{display:flex;justify-content:space-between;align-items:center;font:800 21px Inter}.vb .t b{font:800 40px Inter}.vb .r{display:flex;justify-content:space-between;font:700 18px Inter;padding:2px 0}
"""


def chart(d, w=488, h=270):
    """Win chance for the winner over the game, with the numbered plays on the line."""
    end = d["end"]; top = 32; H = h - 82
    X = lambda m: w * m / end; Y = lambda v: top + H * (1 - v); mid = Y(.5)
    pts = " ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in d["series"])
    cw, cl = d["col"][d["win"]], d["col"][d["lose"]]
    area = lambda f, c: f'<path d="M0,{mid:.1f} ' + " ".join(f"L{X(m):.1f},{Y(f(v, .5)):.1f}" for m, v in d["series"]) + f' L{w},{mid:.1f}Z" fill="{c}" fill-opacity=".25"/>'
    o = area(max, cw) + area(min, cl) + f'<line x1="0" x2="{w}" y1="{mid}" y2="{mid}" stroke="{INK}" stroke-opacity=".5"/>'
    o += f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="2.6" stroke-linejoin="round"/>'
    for i, k in enumerate(d["plays"], 1):
        x, y = min(max(X(k["min"]), 13), w - 13), Y(k["after"])
        o += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="{INK}"/><text x="{x:.1f}" y="{y + 5.8:.1f}" text-anchor="middle" font-size="16" font-weight="800" fill="{PAPER}">{i}</text>'
    for q in range(4):
        o += f'<text x="{X(7.5 + 15 * q):.1f}" y="{h - 4}" text-anchor="middle" font-size="16" font-weight="700" fill="{GREY}">Q{q + 1}</text>'
    if end > 60:
        o += f'<text x="{X((60 + end) / 2):.1f}" y="{h - 4}" text-anchor="middle" font-size="16" font-weight="700" fill="{GREY}">OT</text>'
    for y, t, x in ((20, d["win"], "’ win chance" if d.get("tie") else ""), (h - 28, d["lose"], "")):
        o += f'<text x="4" y="{y}" font-size="18" font-weight="800" fill="{d["col"][t]}" stroke="{PAPER}" stroke-width="5" paint-order="stroke">{esc(d["nick"][t])}{x}</text>'
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">{o}</svg>'


def wpc(v):
    """A win chance in whole percent. Nobody is at 100 or 0 until the game is over (Eric, Dec 29 2026)."""
    return min(99, max(1, round(v * 100))) if 0 < v < 1 else round(v * 100)


def cards(d):
    """[(key, page, alt)] in posting order, from plain numbers (see from_recap for the names)."""
    W, L, nick, col, sc = d["win"], d["lose"], d["nick"], d["col"], d["sc"]
    mk = lambda body, src: shell("football", body, eyebrow=f"NFL · WEEK {d['week']} " + ("· TIE" if d.get("tie") else "FINAL"), css=CSS, size=CARD_TALL, source=src)
    final = f"{nick[W]} {sc[W]}, {nick[L]} {sc[L]}" + (". It finished tied" if d.get("tie") else "")
    out = []

    big = d["big"]; bt = W; before, after = wpc(big["before"]), wpc(big["after"])
    if d.get("tie") and after < before: bt, before, after = L, 100 - before, 100 - after   # no winner to follow: show the team the play helped
    note = f'<div class="cap" style="font-size:22px;margin-top:12px">{esc(d["tie"])}</div>' if d.get("tie") else ""
    rows = "".join(f'<div class="sc1" style="color:{col[t]}">{logo("nfl", t, 72, 60)}<span class="n" style="white-space:nowrap;font-size:{46 if len(nick[t]) < 9 else 36}px">{esc(nick[t])}<span class="rc"> {d["rec"][t]}</span></span><b>{sc[t]}</b></div>' for t in (W, L))
    out.append(("score", mk(
        f'<div style="margin-top:14px">{rows}</div><div style="border-top:3px solid {INK};margin:14px 0 0"></div>{note}'
        f'<div style="margin:auto 0"><div class="k">{"A KEY PLAY" if d.get("hidden") else "THE BIGGEST PLAY"}</div><div class="play">{esc(big["text"])}</div>'
        f'<div class="wp" style="color:{col[bt]};margin-top:22px"><i>{before}%</i><i>→</i>{after}%</div><div class="cap">{esc(nick[bt])}’ chance to win{", ties left out" if d.get("tie") else ""}</div></div>',
        "Our win model · Data: nflverse"),
        f"{final}. {'A key play' if d.get('hidden') else 'The biggest play'}: {big['text']} The {nick[bt]}' chance to win went from {before}% to {after}%{', ties left out' if d.get('tie') else ''}."))

    if d.get("series"):
        lst = "".join(f'<div class="kp"><span class="num">{i}</span><span>{esc(k["short"])}<small>{k["when"]}</small></span>'
                      f'<em style="color:{col[W] if k["after"] >= k["before"] else col[L]}">{wpc(k["before"])}% → {wpc(k["after"])}%</em></div>'
                      for i, k in enumerate(d["plays"], 1))
        out.append(("swing", mk(f'<h1 class="t">How it swung</h1>{chart(d)}<div style="display:flex;flex-direction:column;flex:1;margin-top:6px">{lst}</div>',
                                "Ties left out · Data: nflverse" if d.get("tie") else f"{nick[W]}’ chance · Data: nflverse"),
                    f"{final}. {nick[W]} win chance over the game{', ties left out' if d.get('tie') else ''}. " + " ".join(f"{k['short']}, {k['when']}: {wpc(k['before'])}% to {wpc(k['after'])}%." for k in d["plays"])))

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

    head = lambda t: f'<h1 class="t">{t}</h1>'
    if d.get("hero"):
        q = d["quarters"]; th = "".join(f"<th>{i if i < 5 else 'OT'}</th>" for i in range(1, len(q[W]) + 1))
        ls = f'<table class="ls"><tr><th></th>{th}<th>Final</th></tr>' + "".join(
            f'<tr style="color:{col[t]}"><td>{esc(nick[t])}</td>' + "".join(f"<td>{v}</td>" for v in q[t]) + f"<td><b>{sc[t]}</b></td></tr>" for t in (W, L)) + "</table>"
        hr = "".join(f'<div class="hr"><b style="color:{col[t]}">{n}</b><span>{esc(k)}<small>{esc(x)}</small></span></div>' for n, k, x, t in d["hero"])
        out.append(("numbers", mk(f'{head("By the numbers")}{ls}<div class="cap" style="font-size:17px;margin:0 0 6px">{d["line"]}</div><div style="display:flex;flex-direction:column;flex:1">{hr}</div>',
                                  f"Week {d['week']}"), f"{final}. " + " ".join(f"{k}: {n}. {x}." for n, k, x, t in d["hero"])))
    if d.get("grid"):
        fav = W if d["dtw"] >= .5 else L
        out.append(("grid", mk(f'{head("Deserve to win")}<div class="big" style="color:{col[fav]};font-size:44px">{esc(nick[fav])} {round(max(d["dtw"], 1 - d["dtw"]) * 100)}%</div>{d["grid"]}',
                               "Our own model · Data: nflverse"), f"{final}. Deserve to win: {nick[fav]} {round(max(d['dtw'], 1 - d['dtw']) * 100)}%. {d['grid_alt']}"))
    if d.get("drives"):
        row = lambda x: (("" if not x["first"] else f'<div class="qh">{"Q" + str(x["q"]) if x["q"] < 5 else "OT"}</div>')
                         + f'<div class="dv">{logo("nfl", x["team"], 30, 24)}<span style="{x["css"]}">{x["text"]}</span><b style="margin-left:auto">{x["score"]}</b></div>')
        half = lambda xs: '<div style="display:flex;flex-direction:column">' + "".join(row(x) for x in xs) + "</div>"
        body = half([x for x in d["drives"] if x["q"] <= 2]) + half([x for x in d["drives"] if x["q"] > 2])
        out.append(("drives", mk(f'{head("Drive by drive")}<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;flex:1">{body}</div>', f"In order. Scores: {nick[W]} first"),
                    f"{final}. Every drive in order. " + "; ".join(f"{nick[x['team']]} {x['text']}" for x in d["drives"]) + "."))
    if d.get("rare"):
        ra = "".join(f'<div class="ra"><div class="h"><span>{esc(a)}</span><b style="color:{col[W]}">{esc(b)}</b></div><p>{esc(c)}</p></div>' for a, b, c in d["rare"])
        out.append(("rare", mk(f'{head("How rare")}<div style="display:flex;flex-direction:column;flex:1;gap:6px">{ra}</div>', f"Against {d['ngames']:,} games since 2022"),
                    f"{final}. " + " ".join(c for a, b, c in d["rare"])))
    if d.get("matchups"):
        mu = ""
        one = lambda t: re.sub(r"(\d) (?=yds?\b|rec\b|car\b|TD\b|INT\b|sacks?\b|takeaways?\b|fum\b|FG\b|ret\b|4th\b)", "\\1\u00a0", re.sub(r"(?<![\d,-])1 yds\b", "1 yd", t))
        d = {**d, "matchups": [{**m, W: (m[W][0], one(m[W][1]).replace("4th stop", "4th\u00a0stop"), m[W][2]), L: (m[L][0], one(m[L][1]).replace("4th stop", "4th\u00a0stop"), m[L][2])} for m in d["matchups"]]}
        for m in d["matchups"]:
            a, b = m[W], m[L]; diff = a[2] - b[2]; wn = W if diff > 0 else L
            mu += (f'<div class="mu"><span style="color:{col[W]}"><b>{esc(a[0])}</b><small style="color:{INK}">{esc(a[1])}</small></span>'
                   f'<span class="m"><i>{m["pos"]}</i><em style="background:{col[wn]}">{"◀ " if wn == W else ""}{abs(diff):.1f}{" ▶" if wn == L else ""}</em></span>'
                   f'<span style="color:{col[L]}"><b>{esc(b[0])}</b><small style="color:{INK}">{esc(b[1])}</small></span></div>')
        out.append(("matchups", mk(f'{head("The matchups")}<div style="display:flex;flex-direction:column;flex:1">{mu}</div>', "Edge: expected points · Data: nflverse"),
                    f"{final}. Position matchups. " + " ".join(f"{m['pos']}: {m[W][0]} ({m[W][1]}) against {m[L][0]} ({m[L][1]}), edge {nick[W] if m[W][2] > m[L][2] else nick[L]} by {abs(m[W][2] - m[L][2]):.1f}." for m in d["matchups"])))
    if d.get("units"):
        vb = "".join(f'<div class="vb"><div class="t"><span>{esc(u["label"])}</span><b style="color:{col[u["team"]]}">{u["value"]}</b></div>'
                     f'<div class="cap" style="font-size:16px;margin:0">{esc(u["note"])}</div>'
                     + "".join(f'<div class="r"><span style="color:{col[t]}">{esc(n)}</span><span>{v}</span></div>' for t, n, v in u.get("ranks", [])) + "</div>" for u in d["units"])
        out.append(("verdict", mk(f'{head("The verdict")}<div class="vd" style="margin-bottom:8px">{esc(d["verdict"])}</div><div style="display:flex;flex-direction:column;flex:1;gap:8px">{vb}</div>',
                                  "Season rank, arrow: last 4 games"), f"{final}. {d['verdict']} " + " ".join(f"{u['label']}: {u['value']}, {u['note']}." for u in d["units"])))
    return out


def build(R, folder, gid, record):
    """Render the posted four into `folder` and list them in `record` as [{"png", "alt"}]. Any failure leaves no record."""
    record.unlink(missing_ok=True)
    try:
        by = {k: (page, alt) for k, page, alt in cards(from_recap(R))}
        pngs = render([by[k][0] for k in PICKS], folder / f"{gid}_cards", size=CARD_TALL)
    except (Exception, SystemExit) as e:   # the layout check exits; either way the full page still posts
        print(f"::warning title=NFL recap cards {gid}::not built, the full page posts alone: {e}".replace("\n", " "))
        return
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps([{"png": p.name, "alt": by[k][1]} for p, k in zip(pngs, PICKS)], ensure_ascii=False))


def from_recap(R):
    """The card numbers out of nfl/recap.py's names, after it has built the full page."""
    W, L, nick, col = R["WIN"], R["LOSE"], R["NICK"], R["COL"]; g, full, sg = R["g"], R["full"], R["sg"]; home = W == R["HOME"]
    ord_ = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}

    def short(t):   # team codes read as names: "HOU fumble lost" -> "Texans fumble lost"
        return " ".join(nick.get(w.rstrip(":"), w.rstrip(":")) + (":" if w.endswith(":") else "") for w in t.split(" "))

    def play(r):
        name = lambda pid, fb: full(pid, "") or (R["nm_"](fb) if isinstance(fb, str) else "")
        qb = name(r.passer_player_id, r.passer_player_name); y = int(r.yards_gained) if r.yards_gained == r.yards_gained else 0
        td = r.touchdown == 1
        if r.interception == 1: s = f"{name(r.interception_player_id, None)} intercepted {qb}" + (" and returned it for a touchdown" if td else "")
        elif r.touchdown == 1 and r.pass_touchdown == 1: s = f"{qb} threw a {y}-yard touchdown pass to {name(r.receiver_player_id, r.receiver_player_name)}"
        elif r.touchdown == 1 and r.rush_touchdown == 1: s = f"{name(r.rusher_player_id, r.rusher_player_name)} ran {y} yards for a touchdown"
        elif r.fumble_lost == 1: s = f"The {nick[R['fumbler'](r)[0]]} lost a fumble" + (", returned for a touchdown," if td else "")
        elif r.field_goal_attempt == 1: s = f"{name(r.kicker_player_id, r.kicker_player_name)} {'made' if r.field_goal_result == 'made' else 'missed'} a {int(r.kick_distance)}-yard field goal"
        elif r.down == 4 and r.play_type in ("pass", "run"): s = f"The {nick[r.posteam]} {'converted' if y >= r.ydstogo else 'were stopped on'} 4th and {int(r.ydstogo)}"
        elif r.sack == 1: s = f"{qb} was sacked"
        elif r.play_type == "pass" and r.complete_pass == 1: s = f"{qb} completed a {y}-yard pass to {name(r.receiver_player_id, r.receiver_player_name)}"
        elif r.play_type == "run": s = f"{name(r.rusher_player_id, r.rusher_player_name)} ran for {y} yards"
        elif r.punt_attempt == 1: s = f"The {nick[r.posteam]} punted"
        elif isinstance(r.penalty_type, str) and r.penalty_team in nick: s = f"The {nick[r.penalty_team]} were called for {r.penalty_type.lower()}"
        else: s = short(R["ptitle"](r, True))
        hs, as_ = (r.posteam_score, r.defteam_score) if r.posteam == R["HOME"] else (r.defteam_score, r.posteam_score)
        sw, sl = (hs, as_) if home else (as_, hs)
        state = (f"the score tied {int(sw)}\u2011{int(sl)}" if sw == sl else f"the {nick[W]} up {int(sw)}\u2011{int(sl)}" if sw > sl else f"the {nick[L]} up {int(sl)}\u2011{int(sw)}")
        q = int(r.qtr); when = f"in the {ord_[q]} quarter" if q < 5 else "in overtime"
        text, tag = f"{s} {when}, with {state}.", ""
        if td:   # the win chance after a touchdown already counts the try, so say how it went
            t = g[(g.play_id > r.play_id) & ((g.two_point_attempt == 1) | (g.extra_point_attempt == 1))].head(1)
            if len(t):
                t = t.iloc[0]; club = nick[r.defteam if r.interception == 1 else R["fumbler"](r)[1] if r.fumble_lost == 1 else r.posteam]
                if t.two_point_attempt == 1:
                    ok = "ATTEMPT SUCCEEDS" in str(t.desc); tag = " + 2-pt" if ok else ""
                    text += f" The {club} added the two-point conversion." if ok else f" The {club} missed the two-point try."
                elif t.extra_point_result != "good": text += f" The {club} missed the extra point."
        before = float(r.w); return {"text": text, "short": short(R["ptitle"](r, True)) + tag, "when": f"Q{q} {r.time[1:] if r.time.startswith('0') else r.time}" if q < 5 else f"OT {r.time[1:] if r.time.startswith('0') else r.time}",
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
    for u, t in zip(units, (W, L)):
        o = R["OPP"][t]; u["ranks"] = [(t, f"{nick[t]} offense", R["_tr"]("OFFENSE", t)), (o, f"{nick[o]} defense", R["_tr"]("DEFENSE", o))]
    units[2]["ranks"] = [(t, f"{nick[t]} special teams", R["_tr"]("SPECIAL TEAMS", t)) for t in (W, L)]
    yd = g[g.fixed_drive.notna() & g.play_type.isin(["pass", "run"]) & (g.posteam == g.groupby("fixed_drive").posteam.transform("first"))].groupby("fixed_drive").yards_gained.sum()
    qf = g[g.fixed_drive.notna()].groupby("fixed_drive").qtr.min()
    sc_ = g[g.total_home_score.notna()].groupby("fixed_drive")[["total_home_score", "total_away_score"]].max()
    drives, last_q, prev = [], 0, (0, 0)
    for r in R["dr"][R["dr"].res.notna()].itertuples():
        code = R["RM"].get(r.res, ("?", "?", 0))[1]
        lab = {"TD": "TD", "FG": "FG", "P": "Punt", "TO": "INT" if r.to_int == 1 else "Fumble" if r.to_fum == 1 else "Turnover", "D": "Stopped on 4th", "MF": "Missed FG", "H": "Half ends", "S": "Safety"}.get(code, r.res)
        css = (f"background:{col[r.team]};color:#F4EFE6;font-weight:800" if code in ("TD", "FG") else "color:#B4361B;border:1.5px solid #B4361B" if code in ("TO", "D", "MF", "S") else "color:#4A4239")
        score = ""
        if r.fixed_drive in sc_.index:
            h_, a_ = (int(v) for v in sc_.loc[r.fixed_drive])
            if (h_, a_) != prev:
                score, prev = (f"{h_}-{a_}" if home else f"{a_}-{h_}"), (h_, a_)   # winner's points first
        q = min(int(qf.get(r.fixed_drive, 4)), 5); y = int(yd.get(r.fixed_drive, 0))
        drives.append({"team": r.team, "text": f"{lab} · {str(y).replace('-', '−')} yds", "css": css, "score": score, "q": q, "first": q != last_q}); last_q = q
    rare = [(lab, f"Top {max(1, round(share * 100))}%" if share < .5 else "Typical", sent) for lab, share, _, _, _, sent in R["cands"]]
    matchups = [dict(pos=p, **m) for p, m in R["rows_card"]]
    import re
    line = re.sub(r"</?b>", "", R["vline"]).split(" · ")[0]
    mf = R["MF"]; hn, an = nick[R["HOME"]], nick[R["AWAY"]]
    grid = R["replay_grid"]()   # fills MF, the modeled final
    grid_alt = f"Modeled final: {hn} {mf['home']}, {an} {mf['away']}. The grid shows the share of 20,000 replays by winning margin and total points."
    tie = ""
    if R["TIE"]:
        n = R["TIES"]; first = "The first tie of 2026" if n["season"] == 1 else f"The {R['ordn'](n['season'])} tie of 2026"
        tie = f"Tied after overtime. {first}, and the {R['ordn'](n['since'])} since 2022."
        grid_alt += f" The real final, {R['SC'][W]}-{R['SC'][L]}, is marked between the two teams."
    return {"hidden": R["HIDDEN"], "tie": tie, "grid_alt": grid_alt, "hero": [(n, k, x, c) for n, k, x, c in R["hero"][:4]], "quarters": R["qsc"], "line": line, "grid": grid,
            "drives": drives, "rare": rare, "ngames": len(R["GT"]), "matchups": matchups, "week": int(R["gm"].week), "win": W, "lose": L, "nick": nick, "col": col, "sc": R["SC"], "rec": {t: R["rec"](t) for t in (W, L)},
            "big": big, "plays": plays, "series": series, "end": end,
            "potg": {"name": potg["name"], "team": potg.team, "line": R["potg_stat"], "share": sg(potg.wpa * 50, 0) + "%"},
            "players": {t: top(t) for t in (W, L)}, "dtw": float(R["DW"]), "verdict": R["auto_head"], "units": units}
