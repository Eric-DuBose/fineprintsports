"""Vertical video, "We replayed this game 100,000 times": how often the shots a team took add up to the score it got.

    python3 -m visual.video.replay graphics/nhl/recaps/2026-12-22/2026020598.json visual/video/data/replay_2026020598.json \\
        --day "Tuesday, Dec 22" --out out/video/replay [--audio FILE] [--stills]

The second file comes from nhl/review/unlikely_nights.py: the chance on every shot, and how the night ranks against every team-game since
2021-22. The replays on screen are real ones, seeded with the game id, and every score that flashes by is one of them. check() refuses a
game the story doesn't fit. Scenes are cut on the beat; change BPM and BARS to fit a track or the voice take.
"""
import argparse, base64, json, pathlib, sys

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
BARS = [("hook", 2), ("sim", 5), ("pay", 3), ("rank", 3), ("twist", 3), ("brand", 2), ("ask", 3)]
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


def check(g, d, r):
    """The rank moves between 1st and 4th when the shot model is refit (Statistician, Dec 26 2026), so the video says "only three others
    come close" and never "the least likely"."""
    W, L = g["W"], g["L"]
    want = {"same final": d["goals"] == g["w"] == len(g["goals"]), "same winner": str(d["team_id"]) == IDS[TEAMS[W][0]],
            "one of the four least likely nights": d["rank"] <= 4, "it did come up": 0 < (r[:, 0] >= g["w"]).sum() <= 20,
            "loser had the better chances": g["xg"][L] > g["xg"][W], "loser wins most replays": g["dtw"][L] > 60}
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
.h2{position:absolute;top:0;left:0;right:0;opacity:0}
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
  document.body.className=i>1?'lt':'';
  if(n=='hook'){punch($('#hook .score'),(u-B)/.3,.05);$('.h1').style.opacity=u<4*B?1:0;if(u<4*B)$('.h2').style.opacity=0;else rise($('.h2'),(u-4*B)/.25)}
  if(n=='sim'){const f=D.frames[Math.min(D.frames.length-1,Math.floor(u*D.fps))];
    $('#n').textContent=num(f[0]);$('#l').textContent=f[1];$('#w').textContent=f[2];$('#h').textContent=f[3];
    $('#w').style.color=f[4]?D.red:'';$('#h').style.color=f[3]?D.red:''}
  if(n=='pay'){punch($('.big'),u/.35,.1);rise($('#pay .a'),(u-2*B)/.3);rise($('#pay .b'),(u-6*B)/.3)}
  if(n=='rank'){$('.mid').textContent=num(Math.round(D.nights*ez(u/(2*B))));rise($('#rank .a'),(u-6*B)/.3)}
  if(n=='twist'){rise($('#twist .a'),(u-3*B)/.3);rise($('#twist .b'),(u-7*B)/.3)}
  if(n=='brand')rise($('#brand .a'),(u-3*B)/.3);
  if(n=='ask')$$('#ask .v').forEach((g,j)=>rise(g,(u-[0,4,7][j]*B)/.3));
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
    board = lambda a, b, ids=("", ""): (f'<div class="score"><div><img src="{svg(la)}"><b{ids[0]}>{a}</b>{ln}</div>'
                                        f'<div><img src="{svg(wa)}"><b{ids[1]}>{b}</b>{wn}</div></div>')
    body = f"""<div class="mh">{mark(27, "hockey")}The Fine Print</div>
<div class="sc" id="hook"><div style="height:104px"><h1 class="h1">This score makes no sense.</h1><h1 class="h2">So we replayed it {N:,} times.</h1></div>{board(g['l'], g['w'])}</div>
<div class="sc" id="sim"><h1 style="font-size:37px;white-space:nowrap">Can the {wn} do it again?</h1>{board(0, 0, (' id="l"', ' id="w"'))}
<div style="margin-top:14px"><div class="ct"><span>Replays</span><b id="n"></b></div><div class="ct"><span>{wn} score {g['w']} or more</span><b id="h"></b></div></div></div>
<div class="sc" id="pay"><div class="big" style="color:{RED}">{len(hit)}</div><h1 class="a">times in {N:,}.</h1><div class="sub b">Same shots, same spots. Most often, the {wn} score {usual}.</div></div>
<div class="sc" id="rank"><h1>We checked every team in every regular-season game since 2021.</h1><div class="mid"></div><h1 class="a" style="color:{RED}">Only three other scoring nights come close.</h1></div>
<div class="sc" id="twist"><h1>And the {ln} had the better chances.</h1><div class="a"><div class="mid" style="color:{li};font-size:104px">{pct} of 100</div><h1 style="font-size:38px">replays go to the {ln}.</h1></div><div class="sub b">They lost {g['w']}-{g['l']}.</div></div>
<div class="sc" id="brand"><h1 style="font-size:56px">The score tells you who won.</h1><h1 class="a" style="font-size:56px;margin-top:34px;color:{RED}">The fine print tells the story.</h1></div>
<div class="sc" id="ask"><h1 class="v" style="font-size:52px">Which loss do you still not believe?</h1><div class="v" style="font:800 30px/1.2 Inter;color:{RED};margin-top:22px">Name the game. I’ll replay one of yours next.</div>
<div class="v" style="margin-top:36px;display:flex;align-items:center;gap:16px;font:700 40px Lora,FinePrintLora,serif">{mark(74, "hockey")}The Fine Print</div></div>
<div class="ft">{wn} {g['w']}, {ln} {g['l']}. {day}. Replays use each shot’s chance of going in, from our model.</div>"""
    data = json.dumps(dict(scenes=[(n, b * BAR) for n, b in BARS], bpm=BPM, fps=FPS, frames=frames, nights=d["team_nights"], red="#E4553F"))
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS % dict(paper=PAPER, ink=INK)}</style>{wordmark_font()}<body>{body}<script>{JS % data}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("recap"); ap.add_argument("odds"); ap.add_argument("--day", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--stills", action="store_true"); ap.add_argument("--audio", help="finished soundtrack file")
    a = ap.parse_args(argv)
    g, d = load(a.recap), json.loads(pathlib.Path(a.odds).read_text())
    r = replays(d, IDS[TEAMS[g["W"]][0]], IDS[TEAMS[g["L"]][0]]); bad = check(g, d, r)
    if bad:
        raise SystemExit("This game doesn't fit the story: " + ", ".join(bad))
    html, out = page(g, d, r, a.day), pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        return shoot(html, [1.5, 3, 6, 9.65, 13.8, 19, 25.5, 31.5, 35.8, 41], out.with_name(out.name + "-stills"))
    film(html, sum(b for _, b in BARS) * BAR, out.with_suffix(".mp4"), a.audio)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
