"""Two phone cards for the end of an NFL Sunday (Eric, Dec 27 2026): the playoff picture with Monday's game as the focus and what the
AFC shifts mean, and the No. 1 pick race with only the teams still at 1% or better and the path each one needs.

    python -m visual.phone.nfl_week_end picture.json out/a      # {"day": live_picture --day result, "monday": {...}, "afc": [...]}
    python -m visual.phone.nfl_week_end pick.json out/b         # {"pick": [...], "note": "..."}

{XXX} in any line becomes that team's name in its color. The numbers and lines are worked out and checked before they get here.
"""
import datetime as dt, json, pathlib, re, sys

from visual.phone.nfl_live_picture import CARD_CSS, CARD_TALL, W, logo, nm, render, shell, title

CSS = CARD_CSS + """
.m{display:grid;grid-template-columns:1fr 92px 92px;align-items:center;font:600 18px Inter;border-top:1px solid #1A161226;height:23px;white-space:nowrap}.m span:not(:first-child){text-align:right}.m b{font-weight:800}
.m.mh{font:700 16px Inter;color:#4A4239;border-top:0;height:23px;padding-bottom:2px}.m.mh+.m{border-top:1px solid #1A161226}.wk{border-top:3px solid #1A1612;margin-top:7px;padding-top:4px}
.wh{font:800 18px Inter}.a{border-top:1px solid #1A161226;padding:2px 0 3px}.a .r{display:grid;grid-template-columns:1fr auto 44px;gap:8px;font:600 18px Inter;white-space:nowrap}.a .r span:last-child{text-align:right}.a b{font-weight:800}
.a .y{font:500 17px/1.15 Inter;color:#1A1612}
.p{border-top:3px solid #1A1612;padding:12px 0 13px}.p .r{display:grid;grid-template-columns:52px 1fr auto 76px;gap:10px;align-items:center;font:700 20px Inter;white-space:nowrap}.p .r b{font:800 26px Inter}.p .r .big{font:800 30px Inter;text-align:right}
.p .was{font:600 16px Inter;color:#4A4239;margin:2px 0 4px 62px}.p .y{font:600 18px/1.34 Inter;margin:3px 0 0 62px}.p .y b{font-weight:800}.nt{border-top:3px solid #1A1612;padding-top:9px;font:500 17px/1.34 Inter}.nt b{font-weight:800}
.cf .s{height:23.5px}.wk{margin-top:5px}
"""
say = lambda s: re.sub(r"\{([A-Z]{2,3})\}", lambda m: nm(m[1]), s)


def picture(d):
    r, m = d["day"], d["monday"]; T = r["teams"]; when = dt.datetime.fromisoformat(str(r["games"][0]["kick"]))
    row = lambda t, v: f'<div class="s{" x" if v["rank"] == 8 else ""}"><span class="no">{v["rank"]}</span>{logo("nfl", t, 32, 24)}{nm(t)}<span>{v["rec"]}</span></div>'
    conf = "".join(f'<div style="--n:14px"><h3>{c}</h3>' + "".join(row(t, v) for t, v in sorted(T.items(), key=lambda kv: kv[1]["rank"]) if v["conf"] == i and v["rank"] <= 8) + "</div>" for i, c in enumerate(("AFC", "NFC")))
    mon = "".join(f'<div class="m"><span>{say(x["who"])}</span><span><b>{W.pc(x["a"])}</b></span><span><b>{W.pc(x["b"])}</b></span></div>' for x in m["rows"])
    def shift(x):
        c = round(x["now"] * 100) - round(x["was"] * 100)
        return f'<div class="a"><div class="r"><span>{say(x["who"])}</span><span>{W.pc(x["was"])} to <b>{W.pc(x["now"])}</b></span><span class="{"up" if c > 0 else "dn"}">{"▲" if c > 0 else "▼"}{abs(c)}</span></div><div class="y">{say(x["why"])}</div></div>'
    body = (f'<h1 class="t">{title(r)}</h1><div class="dk">{say(d["dek"])}</div><div class="cf">{conf}</div>'
            f'<div class="wk"><div class="m mh"><span class="wh" style="color:#1A1612">{m["title"]}</span><span>{m["a"]}</span><span>{m["b"]}</span></div>{mon}<div class="fl" style="border-top:1px solid #1A161226">{say(m["seeds"])}</div></div>'
            f'<div class="wk"><div class="wh" style="padding-bottom:3px">What Sunday\'s AFC shifts mean</div>' + "".join(map(shift, d["afc"])) + "</div>")
    return shell("football", body, eyebrow=f"{when:%a}, {when:%b} {when.day}", css=CSS, size=CARD_TALL, source="%: our odds. Shaded: first out")


def pick(d):
    def block(x):
        return (f'<div class="p"><div class="r">{logo("nfl", x["team"], 52, 40)}<span>{nm(x["team"])}</span><span>{x["rec"]}</span><span class="big">{W.pc(x["now"])}</span></div>'
                f'<div class="was">{W.pc(x["was"])} before {d.get("since", "Sunday's games")}</div>' + "".join(f'<div class="y">{say(p)}</div>' for p in x["path"]) + "</div>")
    body = f'<h1 class="t">Chase for the No. 1 pick</h1><div class="dk">{say(d["dek"])}</div>' + "".join(map(block, d["pick"])) + f'<div class="nt">{say(d["note"])}</div>'
    return shell("football", body, eyebrow=d["eyebrow"], css=CSS, size=CARD_TALL, source=d["source"])


if __name__ == "__main__":
    d = json.loads(pathlib.Path(sys.argv[1]).read_text())
    print(*render([picture(d) if "day" in d else pick(d)], sys.argv[2], size=CARD_TALL))
