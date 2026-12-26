"""Vertical brand video, "The better team lost": one NHL game the final score doesn't explain, then what The Fine Print is for.

    python3 -m visual.video.behind_the_score graphics/nhl/recaps/2026-12-22/2026020598.json --day "Tuesday, Dec 22" --out out/video/behind [--stills]

Every number comes from that game's posted recap file, so the video and the recap always match. check() refuses a game the story
doesn't fit. Scenes are cut on the beat (120 bpm, four beats a bar); change BARS to fit the voice take and the music follows.
"""
import argparse, base64, io, json, pathlib, re, sys, tempfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402
from visual.video.film import film, shoot   # noqa: E402

BPM = 120
BAR = 4 * 60 / BPM
BARS = [("hook", 2), ("chances", 4), ("goals", 4), ("why", 5), ("replay", 5), ("brand", 3), ("ask", 3)]
TEAMS = {"Los Angeles": ("LAK", "Kings"), "Minnesota": ("MIN", "Wild")}


def load(path):
    f = json.loads(pathlib.Path(path).read_text())
    x = f["facts"]; W, L = x["winner"], x["loser"]
    away, home = (int(re.search(r"(\d+)", s).group(1)) for s in x["final"].split(","))
    score = {x["away"]: away, x["home"]: home}
    chances = next(c["alt"] for c in f["cards"] if "The chances" in c["alt"])
    order = (W, L) if chances.index(TEAMS[W][1] + " then") < chances.index("then") else (L, W)
    slot = dict(zip(order, map(int, re.search(r"Inner-slot shots (\d+) to (\d+)", chances).groups())))
    rink = next(c for c in f["cards"] if "Rink map" in c["alt"])
    goals = [(n, int(p)) for n, team, p in re.findall(r"([A-Z][\w'. -]*?)(?: \(\w\w\))? \((\w+)\), \w+ [\d:]+, \d+ feet, (\d+)% chance", rink["alt"]) if team == TEAMS[W][1]]
    goalies = x["goalies"][TEAMS[L][0]]
    s = x["three_stars_by_game_score"][0]
    star = (s["name"], s["team"], *map(int, re.search(r"(\d+) goals?.* (\d+) shots?", s["line"]).groups()))
    return dict(W=W, L=L, w=score[W], l=score[L], shots=x["shots_on_goal"], slot=slot, zone=x["offensive_zone_time_pct"],
                dtw=x["deserve_to_win_pct"], xg=x["xg_no_empty_net"], goals=goals, rec=x["records_after"],
                saves=sum(k["saves"] for k in goalies), faced=sum(k["shots"] for k in goalies),
                pp=tuple(map(int, re.findall(r"\d+", x["power_plays_goals"][W]))), star=star, rink=pathlib.Path(path).parent / rink["png"])


def check(g):
    W, L = g["W"], g["L"]
    want = {"loser wins most replays": g["dtw"][L] > 60, "loser had more shots": g["shots"][L] > g["shots"][W],
            "loser had more close shots": g["slot"][L] > g["slot"][W], "loser had the puck more": g["zone"][L] > g["zone"][W],
            "loser had the better chances": g["xg"][L] > g["xg"][W], "loser has the better record": pts_rate(g["rec"][L]) > pts_rate(g["rec"][W]),
            "every winning goal is listed": len(g["goals"]) == g["w"],
            "goalies faced every shot": g["faced"] == g["shots"][W], "winner scored five or more past its chances": g["w"] - g["xg"][W] >= 5,
            "winner scored on every power play": g["pp"][0] == g["pp"][1] >= 2,
            "top star had a hat trick for the winner": g["star"][1] == TEAMS[W][0] and g["star"][2] >= 3}
    return [k for k, ok in want.items() if not ok]


def pts_rate(rec):
    w, l, o = map(int, rec.split(",")[0].split("-"))
    return (2 * w + o) / (2 * (w + l + o))


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:540px;height:960px;overflow:hidden;font-family:Inter,sans-serif;font-feature-settings:"tnum" 1}
.ly{position:absolute;inset:0}.dk{background:%(ink)s;color:%(paper)s}.lt{background:%(paper)s;color:%(ink)s}
.mh{position:absolute;left:36px;right:36px;top:112px;display:flex;align-items:center;gap:8px;border-bottom:2px solid currentColor;padding-bottom:8px;font:700 21px Lora,FinePrintLora,serif}
.mh span{margin-left:auto;font:700 17px Inter;color:%(red)s}
.sc{position:absolute;left:36px;right:36px;top:176px;height:520px;opacity:0}
.ft{position:absolute;left:36px;right:36px;top:704px;border-top:1px solid #1A161266;padding-top:7px;font:500 16px/1.35 Inter;color:#4A4239}
h1{font:800 46px/1.05 Inter;letter-spacing:-.028em}
.sub{font:600 23px/1.3 Inter;color:#4A4239;margin-top:8px}
.score{display:flex;align-items:center;justify-content:space-between;margin-top:26px}
.score div{text-align:center;font:800 27px/1 Inter;width:220px}
.score img{width:104px;height:84px;object-fit:contain;display:block;margin:0 auto 4px}
.score b{display:block;font:800 200px/.92 Inter;letter-spacing:-.06em}
.tiny{position:absolute;left:0;right:0;top:494px;text-align:center;font:600 8px/1 Inter;color:%(paper)s}
.mag{position:absolute;inset:0;background:%(ink)s;color:%(paper)s;clip-path:circle(0px)}.mag div{position:absolute;left:0;right:0;top:642px;text-align:center;font:800 25px/1.12 Inter}
.lens{position:absolute;border:7px solid %(red)s;border-radius:50%%;opacity:0}
.rw{display:flex;align-items:center;height:106px;border-top:2px solid #1A161226}
.rw span{font:700 25px/1.2 Inter;flex:1;text-align:center}
.rw b{font:800 54px/1 Inter;letter-spacing:-.04em;width:122px}.rw b+span+b{text-align:right}
.hd{display:flex;justify-content:space-between;margin:22px 0 6px;font:800 25px Inter}
.hd img{height:42px;width:58px;object-fit:contain;vertical-align:middle;margin-right:8px}
.rk{width:468px;display:block;margin:14px 0 14px}
.gs{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.gs div{border:2px solid %(ink)s;border-radius:7px;height:56px;display:flex;align-items:center;justify-content:space-between;padding:0 8px;font:700 16px Inter;letter-spacing:-.02em}
.gs b{font:800 23px Inter}
.num{font:800 230px/.9 Inter;letter-spacing:-.065em;margin:6px 0 4px -10px;transform-origin:0 60%%}
.y{border-top:2px solid #1A161226;padding:16px 0 15px;display:grid;grid-template-columns:192px 1fr;align-items:center}.y b{white-space:nowrap;font:800 46px/1 Inter;letter-spacing:-.045em}.y div{font:800 24px/1.2 Inter}.y small{display:block;font:600 19px/1.3 Inter;color:#4A4239;margin-top:3px}
.gu{position:absolute;top:128px;font:800 60px/1.05 Inter;color:%(red)s;letter-spacing:-.03em}
.two{display:flex;align-items:center;gap:14px;margin-top:20px;font:700 25px/1.25 Inter}.two img{width:88px;height:72px;object-fit:contain}
.pl{display:flex;gap:10px;margin-top:30px}.pl b{flex:1;text-align:center;font:800 27px/54px Inter;border:2px solid %(ink)s;border-radius:8px}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),io=x=>{x=cl(x);return x*x*(3-2*x)};
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const punch=(e,x,a)=>{e.style.transform='scale('+(1+(a||.08)*Math.sin(Math.PI*cl(x)))+')'};
const B=60/D.bpm;
window.seek=t=>{let s=0;D.scenes.forEach(([n,d],i)=>{const u=t-s,last=i==D.scenes.length-1,e=$('#'+n);s+=d;
  const out=last||n=='hook'?1:1-io((u-d+.15)/.15);
  e.style.opacity=(u>=0&&(u<d||last))?Math.min(i>1?io(u/.2):1,out):0;
  if(n=='hook'){ // the lens finds the small type under the score, then opens onto the light page
    const L=$('.lens'),z=d-5*B,k=io((u-z)/(1.3*B)),o=io((u-d+B)/B),r=112+860*o*o,x=690-420*k,y=676;
    L.style.opacity=u>z&&u<d?1:0;L.style.width=L.style.height=2*r+'px';L.style.left=x-r+'px';L.style.top=y-r+'px';
    $('.lt').style.clipPath=u<d?(o>0?'circle('+r+'px at '+x+'px '+y+'px)':'circle(0px)'):'none';
    $('.mag').style.clipPath=u>z&&u<d&&o==0?'circle('+r+'px at '+x+'px '+y+'px)':'circle(0px)';
    punch($('.score'),(u-B)/.3,.05);return}
  if(u<0||u>d&&!last)return;
  if(n=='chances')$$('#chances .rw').forEach((g,j)=>rise(g,(u-(1.5+j*4.5)*B)/.35));
  if(n=='goals'){rise($('.rk'),(u-B*.5)/.4);$$('.gs div').forEach((g,j)=>{const x=(u-(3+j)*B)/.2;g.style.opacity=cl(x)?1:0;punch(g,x*.8,.14)});rise($('#goals .sub'),(u-12.5*B)/.35)}
  if(n=='why')$$('#why .y').forEach((g,j)=>rise(g,(u-(2+j*6)*B)/.35));
  if(n=='replay'){const m=$('.num');const w=7*B;$('.gu').style.opacity=1-cl((u-w+.15)/.15);m.style.opacity=u>w?1:0;m.textContent=Math.round(ez((u-w)/(1.6*B))*D.n);punch(m,(u-w-1.6*B)/.35);rise($('#replay .t2'),(u-w-1.6*B)/.35);rise($('#replay .two'),(u-13*B)/.35)}
  if(n=='brand')$$('#brand .v').forEach((g,j)=>rise(g,(u-j*4*B)/.35));
  if(n=='ask')$$('#ask .v').forEach((g,j)=>rise(g,(u-[0,4,8,8][j]*B)/.35));
 })};
seek(0);
"""


def page(g, day):
    (wa, wn), (la, ln) = TEAMS[g["W"]], TEAMS[g["L"]]
    W, L = g["W"], g["L"]
    svg = lambda t: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nhl/{t}.svg").read_bytes()).decode()
    wi, li = logo_ink.inks("nhl", wa, la)
    buf = io.BytesIO(); Image.open(g["rink"]).convert("RGB").crop((50, 280, 1030, 697)).save(buf, "PNG")
    rink = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    pct = round(g["dtw"][L]); top = max(p for _, p in g["goals"])
    mh = lambda note="": f'<div class="mh">{mark(27, "hockey")}The Fine Print<span>{note}</span></div>'
    row = lambda a, label, b: f'<div class="rw"><b style="color:{li}">{a}</b><span>{label}</span><b style="color:{wi}">{b}</b></div>'
    goals = "".join(f"<div>{n}<b>{p}%</b></div>" for n, p in g["goals"])
    dark = f"""<div class="ly dk">{mh()}<div class="sc" id="hook"><h1>The better team lost this game.</h1>
<div class="score"><div><img src="{svg(la)}"><b>{g['l']}</b>{ln}</div><div><img src="{svg(wa)}"><b>{g['w']}</b>{wn}</div></div>
<div class="tiny">The {ln} had the better chances. Read the fine print.</div></div></div>"""
    light = f"""<div class="ly lt">{mh()}
<div class="sc" id="chances"><h1>Look past the {g['w']}-{g['l']}.</h1><div class="hd"><span style="color:{li}"><img src="{svg(la)}">{ln}</span><span style="color:{wi}"><img src="{svg(wa)}">{wn}</span></div>
{row(g['shots'][L], "shots on goal", g['shots'][W])}{row(g['slot'][L], "shots from right in front", g['slot'][W])}{row(str(g['zone'][L]) + "%", "time in the attacking end", str(g['zone'][W]) + "%")}</div>
<div class="sc" id="goals"><h1>{g['w']} goals on {g['shots'][W]} shots.</h1><img class="rk" src="{rink}"><div class="gs">{goals}</div><div class="sub">Chance of scoring: none better than {top}%.</div></div>
<div class="sc" id="why"><h1>So how do you lose {g['w']}-{g['l']}?</h1><div style="margin-top:22px">
<div class="y"><b>{g['saves']} of {g['faced']}</b><div>Saves by two {ln} goalies<small>Chances like those usually add up to {round(g['xg'][W])} goals</small></div></div>
<div class="y"><b>{g['star'][2]} for {g['star'][3]}</b><div>{g['star'][0]}<small>A hat trick on {g['star'][3]} shots</small></div></div>
<div class="y"><b>{g['pp'][1]} for {g['pp'][0]}</b><div>{wn} power play<small>A goal every time they had one</small></div></div></div></div>
<div class="sc" id="replay"><h1>Replay every shot 100 times.</h1><div class="gu">How many do the {ln} win?</div><div class="num" style="color:{li}"></div><h1 class="t2">wins for the {ln}.</h1><div class="two"><img src="{svg(wa)}"><div>The {wn} win the other {100 - pct}.<br>They got one of them.</div></div></div>
<div class="sc" id="brand"><h1 class="v" style="font-size:54px">The score tells you who won.</h1><h1 class="v" style="font-size:54px;margin-top:34px;color:{RED}">The fine print tells the story.</h1><div class="pl v"><b>NFL</b><b>NBA</b><b>NHL</b></div></div>
<div class="sc" id="ask"><h1 class="v" style="font-size:52px">Which loss this season do you still not believe?</h1><div class="v" style="font:800 30px/1.2 Inter;color:{RED};margin-top:22px">Name the game. I’ll replay one of yours next.</div>
<div class="v" style="margin-top:36px;display:flex;align-items:center;gap:16px;font:700 40px Lora,FinePrintLora,serif">{mark(74, "hockey")}The Fine Print</div><div class="sub v">Follow for the story behind the score</div></div>
<div class="ft">{wn} {g['w']}, {ln} {g['l']}. {day}. Replays use each shot’s chance of going in, from our model.</div></div>"""
    data = json.dumps(dict(scenes=[(n, b * BAR) for n, b in BARS], bpm=BPM, n=pct))
    css = CSS % dict(paper=PAPER, ink=INK, red=RED)
    return (f'<!doctype html><meta charset="utf-8"><style>{css}</style>{wordmark_font()}<body>{dark}<div class="mag"><div>The {ln} had<br>the better<br>chances.</div></div>{light}<div class="lens"></div>'
            f'<script>{JS % data}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("recap"); ap.add_argument("--day", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--stills", action="store_true"); ap.add_argument("--music", default="stomp", choices=("stomp", "drumline"))
    a = ap.parse_args(argv)
    g = load(a.recap); bad = check(g)
    if bad:
        raise SystemExit("This game doesn't fit the story: " + ", ".join(bad))
    html, out = page(g, a.day), pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        return shoot(html, [0, 2.6, 10, 19, 29, 32, 38, 50], out.with_name(out.name + "-stills"))
    from visual.video.music import track
    starts = [sum(b for _, b in BARS[:i]) * 4 for i in range(len(BARS))]
    with tempfile.TemporaryDirectory() as td:
        wav = track(pathlib.Path(td) / "m.wav", sum(b for _, b in BARS) * 4, starts[1:], a.music, [starts[2] + 3 + j for j in range(g["w"])], (starts[4], starts[4] + 7), BPM)
        film(html, sum(b for _, b in BARS) * BAR, out.with_suffix(".mp4"), wav)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
