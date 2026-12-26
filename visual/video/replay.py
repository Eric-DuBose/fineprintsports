"""Vertical video, "This score makes no sense": the final, then Deserve to Win under it, what that number is, and 100,000 replays of the game.

    python3 -m visual.video.replay graphics/nhl/recaps/2026-12-22/2026020598.json visual/video/data/replay_2026020598.json \\
        --day "Tuesday, Dec 22" --out out/video/replay [--audio FILE] [--stills]

The second file comes from nhl/review/unlikely_nights.py: the chance on every shot, and how the night ranks against every team-game since
2021-22. The replays on screen are real ones, seeded with the game id, and every score that flashes by is one of them. check() refuses a
game the story doesn't fit. Scenes are cut on the beat; change BPM and BARS to fit a track or the voice take.
"""
import argparse, base64, json, pathlib, re, sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402
from visual.video.behind_the_score import TEAMS, load   # noqa: E402
from visual.video.film import film, shoot   # noqa: E402

N = 100_000
BPM = 120
BAR = 4 * 60 / BPM
BARS = [("hook", 4), ("online", 3), ("shots", 4), ("count", 2), ("sim", 6), ("pay", 3), ("rank", 3), ("ask", 3), ("brand", 5)]
FPS = 30
IDS = {"LAK": "26", "MIN": "30"}


def replays(d, win, lose):
    """N replays of the game: (goals for the winner, goals for the loser), one row each."""
    rng = np.random.default_rng(d["game_id"])
    return np.stack([(rng.random((N, len(p))) < p).sum(1) for p in (d["shots"][win], d["shots"][lose])], 1)


def pace(length):
    """The replay on screen at each frame: slow enough to read at first, then flat out, done half a second before the scene ends."""
    k = np.clip(np.arange(round(length * FPS)) / FPS / (length - .5), 0, 1)
    return np.maximum(1, np.round(N * k ** 2.6)).astype(int)


def examples(recap, team):
    """The team's best and worst goals by chance of going in: (scorer, feet, chance)."""
    alt = next(c["alt"] for c in json.loads(pathlib.Path(recap).read_text())["cards"] if "Rink map" in c["alt"])
    got = [(n, t, int(ft), int(p)) for n, t, ft, p in re.findall(r"([A-Z][\w'. -]*?)(?: \(\w\w\))? \((\w+)\), \w+ [\d:]+, (\d+) feet, (\d+)% chance", alt) if t == TEAMS[team][1]]
    return max(got, key=lambda x: x[3]), min(got, key=lambda x: x[3])


def check(g, d, r):
    """The rank moves between 1st and 4th when the shot model is refit (Statistician, Dec 26 2026), so the video says "only three others
    come close" and never "the least likely"."""
    W, L = g["W"], g["L"]
    want = {"same final": d["goals"] == g["w"] == len(g["goals"]), "same winner": str(d["team_id"]) == IDS[TEAMS[W][0]],
            "one of the four least likely nights": d["rank"] <= 4, "it did come up": 0 < (r[:, 0] >= g["w"]).sum() <= 20,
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
.sh{border-top:2px solid #1A161226;padding:18px 0;display:flex;justify-content:space-between;align-items:center}.sh div{font:800 30px/1.2 Inter}.sh small{display:block;font:600 23px/1.3 Inter;color:#4A4239}.sh b{font:800 104px/1 Inter;letter-spacing:-.06em}
.big{font:800 330px/.84 Inter;letter-spacing:-.06em;margin:8px 0 14px -14px;transform-origin:0 60%%}
.mid{white-space:nowrap;font:800 122px/1 Inter;letter-spacing:-.06em;margin:16px 0 8px -5px;transform-origin:0 60%%}
.sub{font:700 28px/1.25 Inter;margin-top:18px}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),B=60/D.bpm,num=n=>n.toLocaleString('en-US');
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const punch=(e,x,a)=>{e.style.transform='scale('+(1+(a||.08)*Math.sin(Math.PI*cl(x)))+')'};
window.seek=t=>{let s=0;D.scenes.forEach(([n,d],i)=>{const u=t-s+1e-6,last=i==D.scenes.length-1,e=$('#'+n),on=u>=0&&(u<d||last);s+=d;
  e.style.visibility=on?'visible':'hidden';if(!on)return;
  if(n=='brand'||n=='ask')$('.ft').style.visibility=n=='brand'?'hidden':'visible';document.body.className={hook:1,sim:1}[n]?'':'lt';
  if(n=='hook'){const k=ez((u-6*B)/.45);punch($('#hook .score'),u<6*B?(u-B)/.3:0,.05);$$('#hook .score b').forEach(b=>b.style.fontSize=236-84*k+'px');
    rise($('.dtw'),(u-7*B)/.3);punch($('.dtw div'),(u-8*B)/.35,.1)}
  if(n=='online')$$('#online .v').forEach((g,j)=>rise(g,(u-(j?4*B:-1))/.3));
  if(n=='shots')$$('#shots .v').forEach((g,j)=>rise(g,(u-(3+j*6)*B)/.3));
  if(n=='count')rise($('#count .a'),(u-2*B)/.3);
  if(n=='sim'){const f=D.frames[Math.min(D.frames.length-1,Math.floor(u*D.fps))];
    $('#n').textContent=num(f[0]);$('#l').textContent=f[1];$('#w').textContent=f[2];$('#h').textContent=f[3];
    $('#w').style.color=f[4]?D.red:'';$('#h').style.color=f[3]?D.red:''}
  if(n=='pay'){punch($('.big'),u/.35,.1);rise($('#pay .a'),(u-2*B)/.3);rise($('#pay .b'),(u-6*B)/.3)}
  if(n=='rank'){$('.mid').textContent=num(Math.round(D.nights*ez(u/(2*B))));rise($('#rank .a'),(u-6*B)/.3)}
  if(n=='brand')$$('#brand .v').forEach((g,j)=>rise(g,(u-[-1,3,6,12,15][j]*B)/.3));
  if(n=='ask')$$('#ask .v').forEach((g,j)=>rise(g,(u-(j?3*B:-1))/.3));
 })};
seek(0);
"""


def page(g, d, r, day):
    W, L = g["W"], g["L"]; (wa, wn), (la, ln) = TEAMS[W], TEAMS[L]
    svg = lambda t: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nhl/{t}.svg").read_bytes()).decode()
    li = logo_ink.inks("nhl", wa, la)[1]
    hit = np.flatnonzero(r[:, 0] >= g["w"]) + 1
    frames, seen, hold = [], 0, 0   # a hit stays on screen for a third of a second, so it can be seen
    for n in pace(dict(BARS)["sim"] * BAR):
        now = int((hit <= n).sum())
        if now > seen: shown, hold, seen = int(hit[now - 1]), 10, now
        elif hold: hold -= 1
        if not hold: shown = int(n)
        frames.append((int(n), int(r[shown - 1, 1]), int(r[shown - 1, 0]), now, int(r[shown - 1, 0] >= g["w"])))
    usual = int(np.bincount(r[:, 0]).argmax()); pct = round(g["dtw"][L])
    shot = lambda x: f'<div class="sh v"><div>{x[0]}’s goal<small>from {x[2]} {"foot" if x[2] == 1 else "feet"} away</small></div><b style="color:{li}">{x[3]}%</b></div>'
    board = lambda a, b, ids=("", ""): (f'<div class="score"><div><img src="{svg(la)}"><b{ids[0]}>{a}</b>{ln}</div>'
                                        f'<div><img src="{svg(wa)}"><b{ids[1]}>{b}</b>{wn}</div></div>')
    body = f"""<div class="mh">{mark(27, "hockey")}The Fine Print</div>
<div class="sc" id="hook"><h1>This score makes no sense.</h1>{board(g['l'], g['w'])}<div class="dtw"><p>Deserve to win</p><div><b style="color:#E4553F">{pct}%</b><b>{100 - pct}%</b></div></div></div>
<div class="sc" id="online"><h1 class="v" style="font-size:56px">“They deserved to win.”</h1><div class="sub v" style="font-size:36px;margin-top:34px">You’ve seen that argument online. There’s a number behind it.</div></div>
<div class="sc" id="shots"><h1>Every shot has a chance of going in.</h1><div style="margin-top:26px">{shot(g["easy"])}{shot(g["hard"])}</div></div>
<div class="sc" id="count"><h1 style="font-size:56px">Play every shot again.</h1><h1 class="a" style="font-size:56px;margin-top:30px;color:{RED}">Count who wins.</h1></div>
<div class="sc" id="sim"><h1 style="font-size:37px;white-space:nowrap">Can the {wn} do it again?</h1>{board(0, 0, (' id="l"', ' id="w"'))}
<div style="margin-top:14px"><div class="ct"><span>Replays</span><b id="n"></b></div><div class="ct"><span>{wn} score {g['w']} or more</span><b id="h"></b></div></div></div>
<div class="sc" id="pay"><div class="big" style="color:{RED}">{len(hit)}</div><h1 class="a">times in {N:,}.</h1><div class="sub b">Same shots, same spots. Most often, the {wn} score {usual}.</div></div>
<div class="sc" id="rank"><h1>We checked every team in every regular-season game since 2021.</h1><div class="mid"></div><h1 class="a" style="color:{RED}">Only three other scoring nights come close.</h1></div>
<div class="sc" id="ask"><h1 class="v" style="font-size:56px">Which loss do you still not believe?</h1><div class="v" style="font:800 34px/1.2 Inter;color:{RED};margin-top:26px">Name the game. I’ll replay one of yours next.</div></div>
<div class="sc" id="brand"><div class="v" style="font:800 40px Inter">I’m Eric. This is</div><div class="v" style="margin:14px 0 30px;display:flex;align-items:center;gap:20px;font:700 66px/1 Lora,FinePrintLora,serif;letter-spacing:-.02em">{mark(136, "hockey")}<span>The Fine<br>Print</span></div><h1 class="v" style="font-size:42px;color:{RED}">We look past the score and into the little details.</h1><div class="v" style="font:800 34px Inter;margin-top:26px">Follow for more.</div><div class="v" style="font:800 34px Inter;margin-top:6px">Tell your friends.</div></div>
<div class="ft">{wn} {g['w']}, {ln} {g['l']}. {day}. Replays use each shot’s chance of going in, from our model.</div>"""
    data = json.dumps(dict(scenes=[(n, b * BAR) for n, b in BARS], bpm=BPM, fps=FPS, frames=frames, nights=d["team_nights"], red="#E4553F"))
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS % dict(paper=PAPER, ink=INK)}</style>{wordmark_font()}<body>{body}<script>{JS % data}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("recap"); ap.add_argument("odds"); ap.add_argument("--day", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--stills", action="store_true"); ap.add_argument("--audio", help="finished soundtrack file")
    a = ap.parse_args(argv)
    g, d = load(a.recap), json.loads(pathlib.Path(a.odds).read_text())
    g["easy"], g["hard"] = examples(a.recap, g["L"])
    r = replays(d, IDS[TEAMS[g["W"]][0]], IDS[TEAMS[g["L"]][0]]); bad = check(g, d, r)
    if bad:
        raise SystemExit("This game doesn't fit the story: " + ", ".join(bad))
    html, out = page(g, d, r, a.day), pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        return shoot(html, [0, 7, 13, 21, 25, 34, 43, 48, 55, 65], out.with_name(out.name + "-stills"))
    film(html, sum(b for _, b in BARS) * BAR, out.with_suffix(".mp4"), a.audio)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
