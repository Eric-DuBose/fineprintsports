"""Vertical video, "This score makes no sense": the final, then Deserve to Win under it, what that number is, and 100,000 replays of the game.

    python3 -m visual.video.replay graphics/nhl/recaps/2026-12-22/2026020598.json visual/video/data/replay_2026020598.json \\
        --day "Tuesday, Dec 22" --out out/video/replay [--audio FILE] [--stills]

The second file comes from nhl/review/unlikely_nights.py: the chance on every shot, and how the night ranks against every team-game since
2021-22. The replays on screen are real ones, seeded with the game id, and every score that flashes by is one of them. check() refuses a
game the story doesn't fit. With --voice the scenes and
everything in them wait for the words.
"""
import argparse, base64, datetime, io, json, pathlib, re, sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402
from visual.video.behind_the_score import TEAMS, load   # noqa: E402
from visual.video import voice   # noqa: E402
from visual.video.film import film, shoot   # noqa: E402

N = 100_000
# {scene: [seconds, the moments inside it when something appears]}; a voice timing file replaces these
TIMES = {"hook": [8, .5, 3.2, 4], "online": [6, 2], "shots": [11, 2.5, 4, 6.5, 8], "count": [4, 1], "sim": [12, 7, 9], "pay": [6, 1, 3],
         "rank": [21, 4, 5, 8.5, 12, 16], "ask": [6, 1.5], "brand": [10, .8, 4.5, 7]}
FPS = 30
IDS = {"LAK": "26", "MIN": "30"}


def replays(d, win, lose):
    """N replays of the game: (goals for the winner, goals for the loser), one row each."""
    rng = np.random.default_rng(d["game_id"])
    return np.stack([(rng.random((N, len(p))) < p).sum(1) for p in (d["shots"][win], d["shots"][lose])], 1)


def pace(length, k20, k24, first):
    """The replay on screen at each frame. It passes 20,000 at k20 seconds, waits just short of the first hit until k24, then races to N."""
    t = np.arange(round(length * FPS)) / FPS; near = min(first - 30, 24_600)
    a = 20_000 * np.clip(t / k20, 0, 1) ** 2.2
    b = 20_000 + (near - 20_000) * np.clip((t - k20) / (k24 - k20), 0, 1)
    c = near + (N - near) * np.clip((t - k24) / (length - .2 - k24), 0, 1) ** 1.8
    return np.maximum(1, np.where(t < k20, a, np.where(t < k24, b, c)).round()).astype(int)


def examples(recap, team):
    """The team's best and worst goals by chance of going in: (scorer, feet, chance)."""
    alt = next(c["alt"] for c in json.loads(pathlib.Path(recap).read_text())["cards"] if "Rink map" in c["alt"])
    got = [(n, t, int(ft), int(p)) for n, t, ft, p in re.findall(r"([A-Z][\w'. -]*?)(?: \(\w\w\))? \((\w+)\), \w+ [\d:]+, (\d+) feet, (\d+)% chance", alt) if t == TEAMS[team][1]]
    return max(got, key=lambda x: x[3]), min(got, key=lambda x: x[3])


CROP = (40, 358, 1040, 1354)          # the score grid and its key on the recap's first phone card
BOX = (547, 1161, 657, 1258)          # the real final's square on that card


def grid(recap):
    """The score grid from the game's posted recap card, as it went out."""
    f = json.loads(pathlib.Path(recap).read_text()); buf = io.BytesIO()
    Image.open(pathlib.Path(recap).parent / f["cards"][0]["png"]).convert("RGB").crop(CROP).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


NICK = {"NYI": "Islanders", "NJD": "Devils", "BUF": "Sabres", "CBJ": "Blue Jackets", "TBL": "Lightning", "CAR": "Hurricanes"}
# one line a fan would remember about each night that came close; every number is read from the data file
NOTES = {2025020669: lambda x: f"Outshot {x['opp_on_goal']} to {x['on_goal']}, and won by nine.",
         2022020412: lambda x: f"{x['top'][0]} scored {['', 'one', 'two', 'three', 'four', 'five'][x['top'][1]]} of them.",
         2023020303: lambda x: f"{x['score'][0]} goals on {x['on_goal']} shots."}


def others(d):
    """The other nights that came close, least likely first."""
    return [x for x in d["next_least_likely"] if x["game_id"] != d["game_id"]]


def rink(spots, odds, marks, color, k=4.68, w=468):
    """The attacking half of the sheet as the recap card draws it, net on the right. Shaded by where the chances came from.
    marks: (scorer, team, feet, chance) of the goals to point at. Returns the drawing and each mark's pixel spot."""
    hh = 85 * k; cy = hh / 2; gl = w - 11 * k; blue = w - 75 * k; red = "#B4361B"
    at = lambda s: (gl - s[0] * k, max(16, min(hh - 16, cy - s[1] * k)))
    o = (f'<defs><filter id="hb" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="22"/></filter><clipPath id="ice"><rect x="-200" y="2" width="{w+198}" height="{hh-4}" rx="{26*k}"/></clipPath></defs>'
         f'<g clip-path="url(#ice)"><rect width="{w}" height="{hh}" fill="#FBF8F2"/><g filter="url(#hb)">')
    for s, x in zip(spots, odds):
        a, b = at(s); o += f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{17+56*x**.5:.1f}" fill="{color}" fill-opacity="{min(.6, .04+1.5*x):.2f}"/>'
    o += (f'</g><line x1="{blue}" x2="{blue}" y1="0" y2="{hh}" stroke="#5E8FCB" stroke-width="8"/><line x1="{gl}" x2="{gl}" y1="0" y2="{hh}" stroke="{red}" stroke-width="2.5"/>'
          f'<path d="M{gl},{cy-6*k} A{6*k},{6*k} 0 0 0 {gl},{cy+6*k}" fill="#9CC3F5" fill-opacity=".55" stroke="{red}" stroke-width="2"/><rect x="{gl}" y="{cy-3*k}" width="{3.6*k}" height="{6*k}" rx="4" fill="#F4EFE6" stroke="{INK}" stroke-width="3"/>')
    o += "".join(f'<circle cx="{gl-20*k}" cy="{cy+q*k}" r="{15*k}" fill="none" stroke="{red}" stroke-opacity=".35" stroke-width="2"/>' for q in (-22, 22))
    o += f'</g><path d="M0,2 H{w-26*k} A{26*k-2},{26*k-2} 0 0 1 {w-2},{26*k} V{hh-26*k} A{26*k-2},{26*k-2} 0 0 1 {w-26*k},{hh-2} H0" fill="none" stroke="{INK}" stroke-width="4"/>'
    for _, _, ft, _ in marks:
        s = next(s for s, x in zip(spots, odds) if s[2] and round(float(np.hypot(*s[:2]))) == ft)
        a, b = at(s); o += (f'<g class="pk"><line x1="{a}" y1="{b}" x2="{gl}" y2="{cy}" stroke="{color}" stroke-width="5" stroke-linecap="round" stroke-dasharray="1 11"/>'
                            f'<circle cx="{a}" cy="{b}" r="15" fill="{color}" stroke="#FBF8F2" stroke-width="5"/></g>')
    return f'<svg width="{w}" height="{hh:.0f}" viewBox="0 0 {w} {hh:.1f}" style="display:block">{o}</svg>'


def check(g, d, r):
    """The rank moves between 1st and 4th when the shot model is refit (Statistician, Dec 26 2026), so the video says "only three others
    come close" and never "the least likely"."""
    W, L = g["W"], g["L"]
    want = {"same final": d["goals"] == g["w"] == len(g["goals"]), "same winner": str(d["team_id"]) == IDS[TEAMS[W][0]],
            "one of the four least likely nights": d["rank"] <= 4,
            "three other nights, each with its line": [x["game_id"] in NOTES and x["goals"] == x["score"][0] for x in others(d)] == [True] * 3,
            "every one of the four was expected to be outscored": all(x["xg"] < x["opp_xg"] for x in d["next_least_likely"]), "it did come up": 0 < (r[:, 0] >= g["w"]).sum() <= 20,
            "loser had the better chances": g["xg"][L] > g["xg"][W], "loser wins most replays": g["dtw"][L] > 60,
            "a sure goal and a long shot to explain it with": g["easy"][3] >= 70 and g["hard"][3] <= 3}
    return [k for k, ok in want.items() if not ok]


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:540px;height:960px;overflow:hidden;font-family:Inter,sans-serif;font-feature-settings:"tnum" 1}
body{background:%(ink)s;color:%(paper)s}body.lt{background:%(paper)s;color:%(ink)s}
.mh{position:absolute;left:36px;right:36px;top:112px;display:flex;align-items:center;gap:8px;border-bottom:2px solid currentColor;padding-bottom:8px;font:700 21px Lora,FinePrintLora,serif}
.sc{position:absolute;left:36px;right:36px;top:176px;height:520px;visibility:hidden}
.ft{position:absolute;left:36px;right:36px;top:704px;border-top:1px solid currentColor;padding-top:7px;font:500 16px/1.35 Inter;opacity:.72}
h1{font:800 48px/1.05 Inter;letter-spacing:-.03em}
.score{display:flex;justify-content:space-between;margin-top:24px}
.score div{text-align:center;font:800 27px/1 Inter;width:220px}
.score img{width:104px;height:84px;object-fit:contain;display:block;margin:0 auto 4px}
.score b{display:block;font:800 190px/.92 Inter;letter-spacing:-.06em}
.ct{display:flex;justify-content:space-between;align-items:baseline;border-top:2px solid #F1ECE238;padding:13px 0}
.ct span{font:700 25px/1.1 Inter}.ct b{font:800 50px/1 Inter;letter-spacing:-.04em}
#sim .score{margin-top:18px}#sim .score b{font-size:158px}#sim .score img{height:70px}
#hook .score{margin-top:16px}#hook .score img{height:70px}
.dtw{position:absolute;left:0;right:0;top:382px}.dtw p{font:800 32px/1 Inter;text-align:center;border-top:2px solid #F1ECE238;padding-top:15px}
.dtw div{display:flex;justify-content:space-between}.dtw b{width:220px;text-align:center;font:800 84px/1.05 Inter;letter-spacing:-.05em}
.top{display:flex;align-items:center;justify-content:space-between;font:700 52px/1 Lora,FinePrintLora,serif;letter-spacing:-.02em;white-space:nowrap}
.grid{position:absolute;left:0;top:92px;width:468px}.grid img{width:468px;display:block}
.ring{position:absolute;left:%(rx)spx;top:%(ry)spx;width:%(rw)spx;height:%(rh)spx;border:5px solid %(red)s;border-radius:6px}
.end{position:absolute;left:0;right:0;bottom:0;text-align:center;font:800 42px/1 Inter;letter-spacing:-.02em;color:%(red)s}
.rk{position:absolute;left:0;top:112px}.lb{position:absolute;font:800 27px/1.1 Inter;letter-spacing:-.02em;white-space:nowrap;paint-order:stroke;-webkit-text-stroke:7px #FBF8F2}
.lb b{display:block;font:800 100px/.95 Inter;letter-spacing:-.06em;-webkit-text-stroke:9px #FBF8F2}
#rank .p2{position:absolute;inset:0}.nt{border-top:2px solid #1A161226;padding:17px 0 16px}.nt div{display:flex;align-items:center;gap:9px;font:800 27px/1 Inter;letter-spacing:-.035em;white-space:nowrap}
.nt img{width:40px;height:36px;object-fit:contain}.nt p{font:700 25px/1.25 Inter;margin-top:8px}.nt i{font:600 18px/1 Inter;letter-spacing:0;color:#4A4239;margin-left:auto}
.big{font:800 330px/.84 Inter;letter-spacing:-.06em;margin:8px 0 14px -14px;transform-origin:0 60%%}
.mid{white-space:nowrap;font:800 122px/1 Inter;letter-spacing:-.06em;margin:16px 0 8px -5px;transform-origin:0 60%%}
.sub{font:700 28px/1.25 Inter;margin-top:18px}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),num=n=>n.toLocaleString('en-US');
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const punch=(e,x,a)=>{e.style.transform='scale('+(1+(a||.08)*Math.sin(Math.PI*cl(x)))+')'};
window.seek=t=>{let s=0;const T=Object.entries(D.times);T.forEach(([n,[d,...c]],i)=>{const u=t-s+1e-6,last=i==T.length-1,e=$('#'+n),on=u>=0&&(u<d||last);s+=d;
  e.style.visibility=on?'visible':'hidden';if(!on)return;
  document.body.className={hook:1,sim:1}[n]?'':'lt';$('.ft').style.visibility=$('.mh').style.visibility=n=='brand'?'hidden':'visible';
  const show=(q,j)=>rise($(q),(u-c[j])/.3);
  if(n=='hook'){const k=ez((u-c[1]+.35)/.4);punch($('#hook .score'),(u-c[0])/.3,.06);$$('#hook .score b').forEach(b=>b.style.fontSize=236-84*k+'px');
    show('.dtw',1);show('.dtw div',2);punch($('.dtw div'),(u-c[2])/.4,.14)}
  if(n=='online')show('#online .sub',0);
  if(n=='shots')$$('.lb').forEach((g,j)=>{rise(g,(u-c[2*j])/.3);$$('.pk')[j].style.opacity=ez((u-c[2*j])/.3);const b=g.querySelector('b');b.style.opacity=u>=c[2*j+1]?1:0;punch(b,(u-c[2*j+1])/.35,.14)});
  if(n=='count')show('#count .a',0);
  if(n=='sim'){const f=D.frames[Math.min(D.frames.length-1,Math.floor(u*D.fps))];
    $('#n').textContent=num(f[0]);$('#l').textContent=f[1];$('#w').textContent=f[2];$('#h').textContent=f[3];
    $('#w').style.color=f[4]?D.red:'';$('#h').style.color=f[3]?D.red:''}
  if(n=='pay'){punch($('.big'),u/.35,.12);show('#pay .a',0);show('#pay .b',1)}
  if(n=='rank'){$('.mid').textContent=num(Math.round(D.nights*ez(u/(c[0]*.7))));$('#rank .p1').style.opacity=u<c[0]?1:0;show('#rank .a',0);$$('.nt').forEach((e,j)=>rise(e,(u-c[j+1])/.3));show('#rank .z',4)}
  if(n=='ask')show('#ask .v',0);
  if(n=='brand'){punch($('#brand .top'),u/.35,.05);show('#brand .grid',0);show('#brand .end',2);const q=$('#brand .ring'),k=ez((u-c[1])/.35);q.style.opacity=k;q.style.transform='scale('+(2.2-1.2*k)+')'}
 })};
seek(0);
"""


def page(g, d, r, day, times=TIMES):
    W, L = g["W"], g["L"]; (wa, wn), (la, ln) = TEAMS[W], TEAMS[L]
    svg = lambda t: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nhl/{t}.svg").read_bytes()).decode()
    li = logo_ink.inks("nhl", wa, la)[1]
    hit = np.flatnonzero(r[:, 0] >= g["w"]) + 1
    frames, seen, hold = [], 0, 0   # a hit stays on screen for a third of a second, so it can be seen
    for n in pace(*times["sim"], int(hit[0])):
        now = int((hit <= n).sum())
        if now > seen: shown, hold, seen = int(hit[now - 1]), 10, now
        elif hold: hold -= 1
        if not hold: shown = int(n)
        frames.append((int(n), int(r[shown - 1, 1]), int(r[shown - 1, 0]), now, int(r[shown - 1, 0] >= g["w"])))
    usual = int(np.bincount(r[:, 0]).argmax()); pct = round(g["dtw"][L])
    says = lambda x, where: f'<div class="lb v" style="{where};color:{li}">{x[0]}, {x[2]} {"foot" if x[2] == 1 else "feet"}<b>{x[3]}%</b></div>'
    ice = rink(d["spots"][IDS[la]], d["shots"][IDS[la]], (g["easy"], g["hard"]), li)
    night = lambda x: (f'<div class="nt v"><div><img src="{svg(x["team"])}">{NICK[x["team"]]} {x["score"][0]}, {NICK[x["opp"]]} {x["score"][1]}<i>{datetime.date.fromisoformat(x["date"]):%b %Y}</i></div>'
                       f'<p>{NOTES[x["game_id"]](x)}</p></div>')
    board = lambda a, b, ids=("", ""): (f'<div class="score"><div><img src="{svg(la)}"><b{ids[0]}>{a}</b>{ln}</div>'
                                        f'<div><img src="{svg(wa)}"><b{ids[1]}>{b}</b>{wn}</div></div>')
    body = f"""<div class="mh">{mark(27, "hockey")}The Fine Print</div>
<div class="sc" id="hook"><h1>This score makes no sense.</h1>{board(g['l'], g['w'])}<div class="dtw"><p>Deserve to win</p><div><b style="color:#E4553F">{pct}%</b><b>{100 - pct}%</b></div></div></div>
<div class="sc" id="online"><h1 style="font-size:56px">“They deserved to win.”</h1><div class="sub" style="font-size:36px;margin-top:34px">You’ve seen that argument online. There’s a number behind it.</div></div>
<div class="sc" id="shots"><h1>Every shot has a chance of going in.</h1><div class="rk">{ice}{says(g["easy"], "left:170px;top:14px")}{says(g["hard"], "left:26px;top:200px")}</div></div>
<div class="sc" id="count"><h1 style="font-size:56px">Play every shot again.</h1><h1 class="a" style="font-size:56px;margin-top:30px;color:{RED}">Count who wins.</h1></div>
<div class="sc" id="sim"><h1 style="font-size:37px;white-space:nowrap">Can the {wn} do it again?</h1>{board(0, 0, (' id="l"', ' id="w"'))}
<div style="margin-top:14px"><div class="ct"><span>Replays</span><b id="n"></b></div><div class="ct"><span>{wn} score {g['w']} or more</span><b id="h"></b></div></div></div>
<div class="sc" id="pay"><div class="big" style="color:{RED}">{len(hit)}</div><h1 class="a">times in {N:,}.</h1><div class="sub b">Same shots, same spots. Most often, the {wn} score {usual}.</div></div>
<div class="sc" id="rank"><div class="p1"><h1>We checked every team in every regular-season game since 2021.</h1><div class="mid"></div><div class="sub">scoring nights</div></div>
<div class="p2"><h1 class="a" style="color:{RED};font-size:44px;margin-bottom:14px">Only three other nights come close.</h1>{"".join(map(night, others(d)))}<div class="z" style="border-top:2px solid #1A161226;padding-top:16px;font:800 25px/1.1 Inter;letter-spacing:-.02em;white-space:nowrap;color:{RED}">All four were expected to be outscored.</div></div></div>
<div class="sc" id="ask"><h1 style="font-size:56px">Which loss do you still not believe?</h1><div class="v" style="font:800 34px/1.2 Inter;color:{RED};margin-top:26px">Name the game. I’ll replay one of yours next.</div></div>
<div class="sc" id="brand" style="top:112px;height:640px"><div class="top">{mark(80, "hockey")}<span>The Fine Print</span></div><div class="grid"><img src="{g['grid']}"><div class="ring"></div></div><div class="end">Follow for more</div></div>
<div class="ft">{wn} {g['w']}, {ln} {g['l']}. {day}. Replays use each shot’s chance of going in, from our model. Data: NHL.</div>"""
    data = json.dumps(dict(times=times, fps=FPS, frames=frames, nights=d["team_nights"], red="#E4553F"))
    k = 468 / (CROP[2] - CROP[0]); ring = dict(rx=(BOX[0] - CROP[0]) * k - 5, ry=(BOX[1] - CROP[1]) * k - 5, rw=(BOX[2] - BOX[0]) * k + 10, rh=(BOX[3] - BOX[1]) * k + 10)
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS % dict(paper=PAPER, ink=INK, red=RED, **ring)}</style>{wordmark_font()}<body>{body}<script>{JS % data}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("recap"); ap.add_argument("odds"); ap.add_argument("--day", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--stills", action="store_true"); ap.add_argument("--audio", help="finished soundtrack file")
    ap.add_argument("--voice", nargs=2, metavar=("TAKE", "TIMING"), help="raw voice take and its timing file; see visual/video/voice.py")
    a = ap.parse_args(argv)
    g, d = load(a.recap), json.loads(pathlib.Path(a.odds).read_text())
    g["easy"], g["hard"] = examples(a.recap, g["L"]); g["grid"] = grid(a.recap)
    r = replays(d, IDS[TEAMS[g["W"]][0]], IDS[TEAMS[g["L"]][0]]); bad = check(g, d, r)
    if bad:
        raise SystemExit("This game doesn't fit the story: " + ", ".join(bad))
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True); times, sound = TIMES, a.audio
    if a.voice:
        timing = json.loads(pathlib.Path(a.voice[1]).read_text()); times = voice.times(timing); sound = out.with_suffix(".wav")
        voice.render(a.voice[0], timing["clips"], sound)
    html = page(g, d, r, a.day, times)
    if a.stills:
        ends = np.cumsum([t[0] for t in times.values()]); return shoot(html, [0, *(ends - .1)], out.with_name(out.name + "-stills"))
    film(html, sum(t[0] for t in times.values()), out.with_suffix(".mp4"), sound)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
