"""Playoff race on four easy images: one or two plain lines a team, grouped by how much each team needs (Eric, Dec 29 2026:
"make it a bit easier to follow... there's a lot to unpack line by line"). The full IN and OUT list stays on each team's own
card (nfl/playoff_story.py). The lines are written by hand each week: check every one with nfl/clinch_check.py before it is used.
  python nfl/playoff_race.py week.json out/race      # week.json: shape in main()
"""
import html, json, pathlib, re, sys
import playoff_paths as P

CSS = """#p.race{justify-content:flex-start;padding-top:46px}.top1{border-bottom:3px solid #1a1a1a;padding-bottom:20px}.top1 h1{font-size:62px;line-height:1.08}.top1 p{font-size:34px;color:#444;margin-top:8px}
.mid{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:14px;padding:14px 0}
.tm{background:#fff;border:2px solid #d9d3c4;border-radius:16px;padding:var(--p) 26px}
.th{display:flex;align-items:center;gap:22px}.th .nm{font-size:50px;line-height:1.05;display:block}.th .gm{font-size:30px;color:#555;display:block;margin-top:4px}
.th .ch{margin-left:auto;text-align:center;flex:none;font-size:25px;color:#555;line-height:1.1}.th .ch b{display:block;font-size:66px;line-height:1;color:#1a1a1a}
.ls{border-top:2px solid #e6e1d3;margin-top:var(--p);padding-top:calc(var(--p) - 4px)}.li{display:flex;gap:18px;font-size:var(--f);line-height:1.22;padding:7px 0}.li b.w{flex:none;width:calc(var(--f)*5)}.li.n b.w{width:calc(var(--f)*1.1)}.li span{flex:1;text-wrap:balance}
.rt{font-size:32px;font-weight:700;color:#444;margin-bottom:6px}.rs{display:flex;gap:26px}.rs>div{display:flex;align-items:center;gap:14px;flex:1}.rs .nm{font-size:var(--n);line-height:1.05;display:block}.rs .gm{font-size:27px;color:#555}.rs .ch{font-size:46px;font-weight:700}"""


def names(text):
    """{SEA} -> the team's name in its color."""
    return re.sub(r"\{([A-Z]+)\}", lambda m: P._t(m[1]), text)


def race(t):
    """A tile for one race (a division title, a top seed): every team still in it with its odds, then what settles it."""
    k = len(t["odds"]); size = {2: 64}.get(k, 52)
    who = "".join(f'<div>{P._logo(a, size)}<span class=nm>{P._t(a)}</span><span class=ch>{c}</span></div>' for a, c in t["odds"])
    return (f'<div class=tm><div class=rt>{t["race"]}</div>' + (f'<div class=rs style="--n:{46 if k < 3 else 31}px">{who}</div>'.replace("class=ch", "class=ch" if k < 3 else 'class=ch style="font-size:38px"') if k else "")
            + "<div class=ls>" + "".join(f'<div class=li><span>{names(x)}</span></div>' for x in t["lines"]) + "</div></div>")


def page(img, scale):
    pad, f = scale; body = ""
    for t in img["teams"]:
        if "race" in t: body += race(t); continue
        lines = "".join(f'<div class="li{" n" if w.isdigit() else ""}"><b class=w>{w}</b><span>{names(x)}</span></div>' for w, x in t.get("lines", []))
        body += (f'<div class=tm><div class=th>{P._logo(t["team"], 100)}<div><span class=nm>{P._t(t["team"])}</span><span class=gm>{t["games"]}</span></div>'
                 f'<div class=ch><b>{t["chance"]}</b>to get in</div></div>' + (f"<div class=ls>{lines}</div>" if lines else "") + "</div>")
    font = f"@font-face{{font-family:Lora;font-weight:400 700;src:url(data:font/woff2;base64,{P._b64('assets/fonts/lora-latin-wght-normal.woff2')})}}"
    note = img["note"] + " " if img.get("note") else ""
    return (f'<!doctype html><meta charset=utf-8><style>{font}{P.CSS}{CSS}:root{{--p:{pad}px;--f:{f}px}}</style><div id=p class=race>'
            f'<div class=top1><h1>{img["title"]}</h1><p>{img["sub"]}</p></div><div class=mid>{body}</div>'
            f'<div class=ft><span>{note}Our model\'s odds, ties not included.</span><b>{P.XICON}{P.BSKY}&nbsp;FinePrintSports</b></div></div>')


def alt(img):
    s = [f'The Fine Print: {img["title"]}. {img["sub"]}.']
    for t in img["teams"]:
        if "race" in t:
            s.append(f'{t["race"]}: ' + ", ".join(f"{P.NICK[a]} {c}" for a, c in t["odds"]) + "." * bool(t["odds"]) + "".join(f" {x}" + "." * (not x.endswith(".")) for x in t["lines"])); continue
        s.append(f'{P.NICK[t["team"]]}, {t["games"]}, {t["chance"]} to get in.' + "".join(f" {w}: {x}." for w, x in t.get("lines", [])))
    s = re.sub(r"\{([A-Z]+)\}", lambda m: P.NICK[m[1]], " ".join(s + [img.get("note") or "", "Our model's odds, ties not included."]))
    return re.sub(r"\s+", " ", html.unescape(s)).replace("..", ".")


def main(src, out):
    """src: a list of {"name", "title", "sub", "note", "teams": [{"team", "games", "chance", "lines": [[label, text with {ABBR}]]}]}."""
    week = json.loads(pathlib.Path(src).read_text()); out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        chrome = pathlib.Path("/opt/pw-browsers/chromium")
        b = p.chromium.launch(**({"executable_path": str(chrome)} if chrome.exists() else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=2)
        for img in week:
            for s in ((28, 42), (24, 40), (20, 38), (16, 36), (14, 34), (12, 32)):
                pg.set_content(page(img, s)); pg.evaluate("document.fonts.ready")
                if pg.evaluate("Math.max(document.documentElement.scrollHeight, document.documentElement.scrollWidth + 270)") <= 1350: break
            else: sys.exit(f'{img["name"]}: does not fit')
            pg.screenshot(path=str(out / f'race-{img["name"]}.png')); (out / f'race-{img["name"]}.txt').write_text(alt(img)); print(img["name"], s)
        b.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
