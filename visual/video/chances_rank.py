"""Vertical video, "Second in the NHL. On chances, 18th": one team's place in the standings against its place on expected points.

    python3 -m visual.video.chances_rank visual/video/data/chances_EDM.json --out out/video/oilers [--audio FILE] [--stills]

The numbers come from nhl/review/points_vs_chances.py; rerun it on the day the video posts. check() refuses a team the story no longer fits.
"""
import argparse, base64, datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402
from visual.video.film import film, shoot   # noqa: E402
from visual.video.replay import CSS as BASE   # noqa: E402

BPM = 120
BAR = 4 * 60 / BPM
BARS = [("hook", 2), ("drop", 5), ("points", 3), ("stars", 4), ("past", 3), ("ask", 4)]
NAMES = {"EDM": "Oilers"}


def nth(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def check(d):
    me = next(t for t in d["teams"] if t["team"] == d["team"]); w = d["widest"]
    want = {"32 teams": len(d["teams"]) == 32, "top three in the standings": me["rank"] <= 3, "middle of the pack on chances": 13 <= me["xrank"] <= 22,
            "level with the 2022-23 Bruins for the widest gap": {(x["season"], x["team"]) for x in w[:2]} == {("2026-27", d["team"]), ("2022-23", "BOS")} and w[0]["gap"] - w[1]["gap"] < 1,
            "both stars are ahead of their chances": all(p["goals"] - p["xg"] >= 5 for p in d["shooters"]),
            "opponents are behind their chances": d["against"]["xg"] - d["against"]["goals"] >= 5}
    return [k for k, ok in want.items() if not ok]


CSS = BASE + """
#drop .win{position:absolute;left:0;right:0;top:64px;height:452px;overflow:hidden}
.t{position:absolute;left:0;right:0;height:68px;display:flex;align-items:center;gap:16px;border-top:2px solid #F1ECE226;font:700 27px Inter}
.t i{font:800 34px Inter;width:58px;text-align:right}.t img{width:72px;height:50px;object-fit:contain}
.t.me{background:%(paper)s;color:%(ink)s;border-radius:9px;border:0;z-index:2;font-weight:800}
.pr{display:flex;justify-content:space-between;align-items:flex-end;margin-top:34px}.pr div{font:700 25px/1.2 Inter}.pr b{display:block;font:800 178px/.95 Inter;letter-spacing:-.06em}
.st{border-top:2px solid #1A161226;padding:13px 0 9px}.st h2{font:800 32px Inter;letter-spacing:-.02em}.st div{display:flex;justify-content:space-between;align-items:baseline;font:600 25px Inter;margin-top:6px}.st b{font:800 58px/1 Inter;letter-spacing:-.05em;margin-right:10px}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),io=x=>{x=cl(x);return x*x*(3-2*x)},B=60/D.bpm;
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const punch=(e,x,a)=>{e.style.transform='scale('+(1+(a||.08)*Math.sin(Math.PI*cl(x)))+')'};
window.seek=t=>{let s=0;D.scenes.forEach(([n,d],i)=>{const u=t-s+1e-6,last=i==D.scenes.length-1,e=$('#'+n),on=u>=0&&(u<d||last);s+=d;
  e.style.visibility=on?'visible':'hidden';if(!on)return;
  document.body.className=i>1?'lt':'';
  if(n=='hook'){punch($('#hook .big'),(u-B)/.35,.08);rise($('#hook .a'),(u-4*B)/.3)}
  if(n=='drop'){ // every team slides from its place on points to its place on chances, and the view follows ours down
    const k=io((u-3*B)/(11*B)),pos=r=>r[0]+(r[1]-r[0])*k,me=pos(D.pos[D.me]),top=Math.max(0,Math.min(32*68-452,(me-1)*68-192));
    $('#drop .p').style.opacity=k<.02?1:0;$('#drop .q').style.opacity=k<.02?0:1;
    $$('.t').forEach((g,j)=>{const y=pos(D.pos[j]);g.style.top=(y-1)*68-top+'px';g.firstChild.textContent=k<.002?D.rank[j][0]:k>.998?D.rank[j][1]:j==D.me?Math.round(y):''});
    punch($('.t.me'),(u-14*B)/.35,.05)}
  if(n=='points')$$('#points .v').forEach((g,j)=>rise(g,(u-j*3*B)/.3));
  if(n=='stars')$$('#stars .v').forEach((g,j)=>rise(g,(u-[1,5,10][j]*B)/.3));
  if(n=='past')$$('#past .v').forEach((g,j)=>rise(g,(u-(3+j*4)*B)/.3));
  if(n=='ask')$$('#ask .v').forEach((g,j)=>rise(g,(u-[0,3,8][j]*B)/.3));
 })};
seek(0);
"""


def page(d):
    svg = lambda t: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nhl/{t}.svg").read_bytes()).decode()
    T = d["teams"]; i = next(k for k, t in enumerate(T) if t["team"] == d["team"]); me, nm = T[i], NAMES[d["team"]]
    ink = logo_ink.inks("nhl", d["team"], "LAK")[0]
    by_x = sorted(range(32), key=lambda k: (T[k]["xrank"], k))
    pos = [(k + 1, by_x.index(k) + 1) for k in range(32)]   # tied teams still get a row each
    rows = "".join(f'<div class="t{" me" if k == i else ""}"><i></i><img src="{svg(t["team"])}">{nm if k == i else t["team"]}</div>' for k, t in enumerate(T))
    stars = "".join(f'<div class="st v"><h2>{p["name"]}</h2><div><span><b style="color:{ink}">{p["goals"]}</b>goals</span><span><b>{round(p["xg"])}</b>on chances</span></div></div>' for p in d["shooters"])
    day = dt.date.fromisoformat(d["through"])
    body = f"""<div class="mh">{mark(27, "hockey")}The Fine Print</div>
<div class="sc" id="hook"><h1>The {nm} are</h1><div style="display:flex;align-items:center;justify-content:space-between"><div class="big" style="font-size:186px;margin-left:-8px">{nth(me['rank'])}</div><img src="{svg(d['team'])}" style="flex:none;width:136px;height:136px;object-fit:contain"></div><h1>in the NHL.</h1><h1 class="a" style="margin-top:26px;color:#E4553F">Their chances say middle of the pack.</h1></div>
<div class="sc" id="drop"><h1 class="p" style="font-size:34px;position:absolute;white-space:nowrap">The standings, on points</h1><h1 class="q" style="font-size:34px;position:absolute;white-space:nowrap">The standings, on chances</h1><div class="win">{rows}</div></div>
<div class="sc" id="points"><h1>Same {me['gp']} games.</h1><div class="pr"><div class="v"><b>{me['pts']}</b>points they have</div><div class="v"><b style="color:{RED}">{round(me['xpts'])}</b>points on chances</div></div></div>
<div class="sc" id="stars"><h1>So how are they doing it?</h1><div style="margin-top:18px">{stars}</div><div class="st v"><h2>Their opponents</h2><div><span><b>{d["against"]["goals"]}</b>goals</span><span><b>{round(d["against"]["xg"])}</b>on chances</span></div></div></div>
<div class="sc" id="past"><h1>The last team about this far ahead after {me['gp']} games?</h1><div class="v" style="display:flex;align-items:center;gap:20px;margin-top:26px"><img src="{svg('BOS')}" style="width:112px;height:112px;object-fit:contain"><div style="font:800 34px/1.15 Inter">2022-23 Bruins.<br>135 points, an NHL record.</div></div><h1 class="v" style="margin-top:30px;color:{RED}">Out in the first round.</h1></div>
<div class="sc" id="ask"><h1 class="v" style="font-size:60px">Skill or luck?</h1><div class="v" style="font:800 32px/1.2 Inter;color:{RED};margin-top:20px">{nm} fans, make your case.</div>
<div class="v" style="margin-top:44px;display:flex;align-items:center;gap:16px;font:700 40px Lora,FinePrintLora,serif">{mark(74, "hockey")}The Fine Print</div></div>
<div class="ft">Through {day:%b} {day.day}, ranked by points percentage. On chances: every shot goes in at its normal rate, from our model, with no credit for finishing or goaltending. Data: NHL.</div>"""
    data = json.dumps(dict(scenes=[(n, b * BAR) for n, b in BARS], bpm=BPM, me=i, pos=pos, rank=[(t["rank"], t["xrank"]) for t in T]))
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS % dict(paper=PAPER, ink=INK, red=RED, rx=0, ry=0, rw=0, rh=0)}</style>{wordmark_font()}<body>{body}<script>{JS % data}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("data"); ap.add_argument("--out", required=True)
    ap.add_argument("--stills", action="store_true"); ap.add_argument("--audio", help="finished soundtrack file")
    a = ap.parse_args(argv)
    d = json.loads(pathlib.Path(a.data).read_text()); bad = check(d)
    if bad:
        raise SystemExit("The numbers no longer fit the story: " + ", ".join(bad))
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        return shoot(page(d), [1, 3, 4.8, 8, 12.5, 18.5, 23, 27, 33, 40], out.with_name(out.name + "-stills"))
    film(page(d), sum(b for _, b in BARS) * BAR, out.with_suffix(".mp4"), a.audio)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
