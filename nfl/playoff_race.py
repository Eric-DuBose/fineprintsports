"""Several teams' "whole story" cards on one image, grouped by race (Eric, Dec 29 2026: "consolidate these into 4 images").

Same IN and OUT lines and odds as nfl/playoff_story.py, set closer together. Win counts that end the same way share a line
("Win 1 or both", "Nothing else needed"). Reads the analyses saved by --stories.
  python nfl/playoff_race.py --games games.csv --stories stories.json --out out/race   # works out any team missing from the file
"""
import argparse, html, json, pathlib, re, sys
import playoff_paths as P

# title, line under it, teams (best chance first), note under the cards
RACES = [("east", "NFC East: one spot, two teams", "Whoever loses the division misses the playoffs", ["NYG", "WAS"], ""),
         ("nfc", "NFC: two spots, four teams", "Two teams need one win. Two need a lot of help.", ["MIN", "SEA", "LA", "GB"], ""),
         ("afc", "AFC: three teams on the edge", "Most likely, two get in and one misses", ["PIT", "NE", "CLE"], ""),
         ("close", "AFC: one win from in", "The Chiefs and Bengals can both clinch this week", ["KC", "CIN"], "The Broncos are already in.")]

CSS = """#p.race{justify-content:flex-start;gap:0}.race .hd{padding-bottom:16px}.race .hd h1{font-size:54px}.race .hd p{font-size:31px;margin-top:6px}
.race .hd{position:relative}.kl{position:absolute;right:0;bottom:14px;display:flex;gap:18px;font-size:23px;color:#555;padding-right:22px;white-space:nowrap}.mid{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:9px;padding:9px 0}
.tm{background:#fff;border:2px solid #d9d3c4;border-radius:14px;padding:calc(10px*var(--s)) 20px calc(6px*var(--s))}
.th{display:flex;align-items:center;gap:16px;border-bottom:2px solid #1a1a1a;padding-bottom:calc(8px*var(--s))}
.th .nm{font-size:calc(44px*var(--s));line-height:1.1}.th .rec{font-size:calc(32px*var(--s));color:#444}
.th .ch{margin-left:auto;display:block;font-size:calc(50px*var(--s));line-height:1}.th .ch small{font-weight:400;font-size:calc(26px*var(--s));color:#555;margin-left:10px}
.rw{display:flex;align-items:center;gap:14px;min-height:calc(62px*var(--s));border-top:1px solid #e6e1d3;font-size:calc(30px*var(--s));line-height:1.18;padding:calc(4px*var(--s)) 0}
.th+.rw{border-top:0}.rw .wn{white-space:nowrap;width:calc(196px*var(--s));flex:none;font-weight:700}.rw .tx{flex:1;text-wrap:balance}.rw.same{border-top-color:transparent}
.rw .vd{width:calc(92px*var(--s));text-align:center;border-radius:10px;font-weight:700;font-size:calc(31px*var(--s));padding:calc(4px*var(--s)) 0;flex:none}
.rw .hp{width:calc(84px*var(--s));text-align:right;font-weight:700;font-size:calc(31px*var(--s));flex:none}"""


def _and(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def rule_words(season, team, rule):
    """The line's conditions, with teams that need the same thing named together."""
    same = {}
    for l in rule:
        assert l[0] in ("le", "ge"), "a single game decides this line: use the team's own card"
        text = P.playoff_story.rule_text(P, season, team, [l])[0]
        same.setdefault(text[len(P._t(l[1])) + 1:], []).append(P._t(l[1]))
    order = {"win out": 0, "lose out": 0}
    return ", and ".join(f"{_and(ts)} {'each ' if len(ts) > 1 and 'once' in what else ''}{what}"
                         for what, ts in sorted(same.items(), key=lambda x: order.get(x[0], 1)))


def rows(season, d):
    """[(wins, conditions, IN or OUT, share of all finishes)], every finish on one row."""
    N, blocks, out = d["left"], d["blocks"], []
    label = {(2,): "Win both", (1,): "Win 1 of 2", (0,): "Lose both", (2, 1): "Win 1 or both", (1, 0): "Win 1 or 0"}
    assert N == 2 and not any(b["rare"] for b in blocks)
    i = 0
    while i < len(blocks):
        b, group = blocks[i], [blocks[i]]
        while b["all"] and i + 1 < len(blocks) and blocks[i + 1]["all"] and blocks[i + 1]["want"] == b["want"]:
            i += 1; group.append(blocks[i])
        wins = label[tuple(x["n"] for x in group)]
        yes, no = ("IN", "OUT") if b["want"] else ("OUT", "IN")
        if b["all"]:
            out.append((wins, "Nothing else needed" if b["want"] else "Nothing can save them", yes, sum(x["rest"] for x in group)))
        else:
            assert len(b["rules"]) == 1, "more than one way: use the team's own card"
            out += [(wins, rule_words(season, d["team"], b["rules"][0]), yes, b["mass"][0]), ("", "Anything else", no, b["rest"])]
        i += 1
    assert abs(sum(r[3] for r in out) - 1) < 1e-6
    return out


def page(season, stories, race, scale):
    _, title, sub, teams, note = race
    body = ""
    for t in teams:
        d = stories[t]; record = d["now"].split(" ")[0]
        body += (f'<div class=tm><div class=th>{P._logo(t, int(62 * scale))}<span class=nm>{P._t(t)}</span><span class=rec>{record}</span>'
                 f'<b class=ch>{P.pct(d["chance"])}<small>to get in</small></b></div>')
        for wins, text, v, mass in rows(season, d):
            body += (f'<div class="rw{"" if wins else " same"}"><span class=wn>{wins}</span><span class=tx>{text}</span>'
                     f'<span class="vd {v}">{v}</span><span class=hp>{P.pct(mass)}</span></div>')
        body += "</div>"
    font = f"@font-face{{font-family:Lora;font-weight:400 700;src:url(data:font/woff2;base64,{P._b64('assets/fonts/lora-latin-wght-normal.woff2')})}}"
    foot = f'<span>{note + " " if note else ""}Our model\'s odds, ties not included.</span><b>{P.XICON}{P.BSKY}&nbsp;FinePrintSports</b>'
    return (f'<!doctype html><meta charset=utf-8><style>{font}{P.CSS}{CSS}:root{{--s:{scale}}}</style><div id=p class=race>'
            f'<div class=hd><div><h1>{title}</h1><p>{sub}</p></div><div class=kl><span>Result</span><span>How likely</span></div></div><div class=mid>{body}</div><div class=ft>{foot}</div></div>')


def plain(x):
    return html.unescape(re.sub(r"<[^>]+>", "", x))


def alt(season, stories, race):
    _, title, sub, teams, note = race
    s = [f"The Fine Print: {title}. {sub}."]
    for t in teams:
        d = stories[t]; by = {}
        s.append(f"{P.NICK[t]}, {d['now'].split(' ')[0]}, {P.pct(d['chance'])} to get in. " + " ".join(
            f"{(w + ': ') if w else ''}{plain(x)}, {v}, {P.pct(m)}{';' if not last else '.'}"
            for (w, x, v, m), last in ((r, i == len(rows(season, d)) - 1) for i, r in enumerate(rows(season, d)))))
    return " ".join(s + [note] * bool(note) + ["Our model's odds, ties not included."]).replace("..", ".")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--games", default=str(P.ROOT / "raw/games.csv")); ap.add_argument("--stories", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    season = P.Season(a.games); f = pathlib.Path(a.stories); stories = json.loads(f.read_text()) if f.exists() else {}
    want = [t for r in RACES for t in r[3] if t not in stories]
    if want:
        M = P.model_draws(a.games, season, n=400_000)
        with P.Pool() as pool:
            for team in want:   # the same finishes and seeds as playoff_paths.main, so the odds match the team's own card
                t = P.S.IX[team]; X, m = P.sample(pool, season, t, {}, 480_000, 1); mm = P.evaluate(pool, season, t, M, 2)
                d = P.analyze(season, team, X, m, M, mm, P.sample(pool, season, t, {}, 480_000, 99))
                if d["kind"] != "story": sys.exit(f"{team}: no whole-story card ({d['kind']})")
                stories[team] = {**d, "now": P._now(season, team)}
        f.write_text(json.dumps(stories, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        chrome = pathlib.Path("/opt/pw-browsers/chromium")
        b = p.chromium.launch(**({"executable_path": str(chrome)} if chrome.exists() else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
        for race in RACES:
            for s in (1.12, 1.08, 1.05, 1, .96, .92, .9, .88, .87, .86, .85, .84, .83, .82):   # as large as fits one phone screen
                pg.set_content(page(season, stories, race, s)); pg.evaluate("document.fonts.ready")
                if pg.evaluate("Math.max(document.documentElement.scrollHeight, document.documentElement.scrollWidth + 270)") <= 1350: break
            else: sys.exit(f"{race[0]}: does not fit")
            pg.screenshot(path=str(out / f"race-{race[0]}.png")); (out / f"race-{race[0]}.txt").write_text(alt(season, stories, race))
            print(race[0], s, out / f"race-{race[0]}.png")
        b.close()


if __name__ == "__main__":
    main()
