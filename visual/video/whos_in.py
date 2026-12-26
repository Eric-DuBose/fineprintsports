"""Vertical video, "Who's Really In?": one team out of the playoffs that a three-point win in 60 minutes would put in.

    python3 -m visual.video.whos_in data/standings_2026-12-24.csv --up NYR --down NYI --through 2026-12-24 --out out/video/whos_in
    ... --stills        only a few frames, to check the layout before a full render

Writes <out>.mp4 (1080x1920, 30 fps, silent track) and <out>-stills/. Every number comes from the standings CSV, and main()
refuses to render if the story the scenes tell isn't true in that file. Scene lengths are in SCENES: match them to the voice take.
"""
import argparse, base64, datetime as dt, json, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build, logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402

FPS = 30
SCENES = [("claim", 5.0), ("why", 8.0), ("rule", 9.0), ("swap", 4.5), ("ask", 3.5)]
NICK = {"NYR": "Rangers", "NYI": "Islanders", "ANA": "Ducks", "SJS": "Sharks"}
ROW = 62   # table row pitch, CSS px; the playoff line sits in a wider gap after third place

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:540px;height:960px;overflow:hidden;background:%(paper)s;color:%(ink)s;font-family:Inter,sans-serif;font-feature-settings:"tnum" 1}
.mh{position:absolute;left:36px;right:36px;top:112px;display:flex;align-items:center;gap:8px;border-bottom:2px solid %(ink)s;padding-bottom:8px;font:700 21px Lora,FinePrintLora,serif}
.mh span{margin-left:auto;font:800 16px Inter;color:%(red)s}
.sc{position:absolute;left:36px;right:36px;top:172px;height:520px;opacity:0}
.ft{position:absolute;left:36px;right:36px;top:704px;border-top:1px solid %(ink)s66;padding-top:7px;font:500 16px/1.3 Inter;color:#4A4239}
h1{font:800 45px/1.06 Inter;letter-spacing:-.025em}
.sub{font:600 23px/1.3 Inter;margin-top:10px;color:#4A4239}
.team{position:relative;display:flex;align-items:center;gap:14px;height:132px;border-top:2px solid %(ink)s26}
.team img{width:88px;height:88px;object-fit:contain}
.nm{font:800 32px/1.1 Inter}
.nm small{display:block;font:600 21px/1.3 Inter;color:#4A4239;margin-top:2px}
.big{margin-left:auto;font:800 84px/1 Inter;letter-spacing:-.04em}
.tag{width:92px;margin-left:auto;text-align:center;font:800 32px/1 Inter;padding:10px 0;border-radius:6px;color:#fff}
.in{background:#1D7A3A}.out{background:#B4361B}
.pts{display:flex;gap:7px;margin-top:9px;height:36px}
.pts i{font:800 21px/36px Inter;font-style:normal;width:42px;text-align:center;border-radius:5px;background:%(ink)s;color:%(paper)s}
.tb{position:absolute;left:0;right:0;top:186px}
.hd{position:absolute;right:0;top:158px;font:700 18px Inter;color:#4A4239}
.r{position:absolute;left:0;right:0;height:54px;display:flex;align-items:center;gap:12px;font:700 27px Inter}
.r img{width:44px;height:44px;object-fit:contain}.r b{margin-left:auto;font:800 34px Inter}
.r.hot{background:#fff;box-shadow:0 0 0 2px %(ink)s1f;border-radius:6px;z-index:2}
.r{padding:0 12px}
.cut{position:absolute;left:0;right:0;border-top:3px dashed %(red)s;z-index:1}
.cut span{position:absolute;right:12px;top:-12px;background:%(paper)s;padding:0 8px;font:800 17px Inter;color:%(red)s}
.pick{margin-top:22px;padding:16px 18px;border:2px solid %(ink)s;border-radius:8px;display:flex;align-items:center;gap:14px}
.pick img{width:76px;height:76px;object-fit:contain}
.pick div{font:800 27px/1.15 Inter}.pick small{display:block;font:600 20px/1.3 Inter;color:#4A4239;margin-top:3px}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q),$$=q=>[...document.querySelectorAll(q)];
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),io=x=>{x=cl(x);return x*x*(3-2*x)};
const pos=i=>i*%d+(i>2?22:0);
const pop=(e,x)=>{const k=cl(x);e.style.opacity=k?1:0;e.style.transform='scale('+(k<1?.6+.55*ez(k)-.15*io(k):1)+')'};
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const count=(e,x)=>{e.textContent=Math.round(ez(x)*+e.dataset.n)};
window.seek=t=>{
 let s=0;D.scenes.forEach(([n,d],i)=>{const u=t-s,last=i==D.scenes.length-1,e=$('#'+n);
  const inn=i?io(u/.25):1,out=last?1:1-io((u-d+.2)/.2);
  e.style.opacity=(u>=0&&(u<d||last))?Math.min(inn,out):0;s+=d;
  if(u<-.1||u>d+.1&&!last)return;const f=u/d;
  if(n=='claim'){$$('#claim .tag').forEach((g,j)=>{const k=cl((u-1.6-j*.4)/.35);g.style.transform='scale('+(1+.22*Math.sin(Math.PI*k))+')'});}
  if(n=='why'){$$('#why .team').forEach((g,j)=>{const a=d*(j?.76:.55);
    g.querySelectorAll('i').forEach((p,k)=>pop(p,(u-a-k*.13)/.2));});rise($('#why .sub'),(u-.9)/.4)}
  if(n=='rule'){rise($('#rule .sub'),(u-d*.28)/.4);$$('#rule .team').forEach((g,j)=>{const a=d*(j?.78:.5);const b=g.querySelector('.big');pop(b,(u-a)/.25);count(b,(u-a)/.7)})}
  if(n=='swap'){const k=io((u-.7)/1.0);D.rows.forEach((r,j)=>{const g=$('#r'+j);g.style.top=pos(r.from)+(pos(r.to)-pos(r.from))*k+'px';
    g.querySelector('b').textContent=Math.round(r.p0+(r.p1-r.p0)*k)});
    $('.hd').textContent=u<.7?'NHL points':'With 3 for a win in 60';
    $('#swap .a').style.opacity=1-cl((u-.9)/.2);$$('#swap .b span').forEach((g,j)=>rise(g,(u-(j?2.1:1.2))/.35))}
  if(n=='ask')$$('.pick').forEach((g,j)=>rise(g,(u-.5-j*.3)/.35));
 })};
seek(0);
"""


def logo(t):
    return "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"assets/logos_tight/nhl/{t}.svg").read_bytes()).decode()


def load(csv, up, down):
    divs = build.compute(build.load_csv(csv))
    by = {t["team"]: t for ts in divs.values() for t in ts}
    return divs, by[up], by[down]


def check(u, d):
    """The claims the scenes and the script make. Returns the ones this file's numbers don't support."""
    want = {"same division": u["division"] == d["division"], "up team is out": not u["in_off"], "down team is in": d["in_off"],
            "up team in under 3-2-1": u["in_321"], "down team out under 3-2-1": not d["in_321"], "up team has more wins": u["w"] > d["w"],
            "down team has more overtime-loss points": d["otl"] > u["otl"], "up team has more wins in 60": u["rw"] > d["rw"],
            "at most eight overtime-loss points": max(u["otl"], d["otl"]) <= 8}
    return [k for k, ok in want.items() if not ok]


def page(divs, u, d, through):
    U, N = NICK[u["team"]], NICK[d["team"]]
    ink = dict(zip((u["team"], d["team"]), logo_ink.inks("nhl", u["team"], d["team"])))
    div = divs[u["division"]]
    n = max(u["rank"], d["rank"], u["adj"], d["adj"])
    rows = [dict(t=t, p0=t["pts"], p1=t["p321"], **{"from": t["rank"] - 1, "to": t["adj"] - 1})
            for t in div if t["rank"] <= n or t["adj"] <= n]
    img = lambda t: f'<img src="{logo(t["team"])}">'
    nm = lambda t, small: f'<div class="nm" style="color:{ink[t["team"]]}">{NICK[t["team"]]}<small>{small}</small></div>'
    ot = lambda t: (f'<div class="team">{img(t)}<div class="nm" style="color:{ink[t["team"]]}">{NICK[t["team"]]}'
                    f'<div class="pts">{"<i>+1</i>" * t["otl"]}</div></div></div>')
    trs = "".join(f'<div class="r{" hot" if r["t"] in (u, d) else ""}" id="r{j}">{img(r["t"])}'
                  f'<span>{NICK.get(r["t"]["team"], r["t"]["name"])}</span><b></b></div>' for j, r in enumerate(rows))
    body = f"""
<div class="sc" id="claim"><h1>The {U} have more wins. They’re still out.</h1><div class="sub">Of the playoffs, if the season ended today</div>
 <div style="margin-top:26px"><div class="team">{img(u)}{nm(u, f'{u["w"]} wins')}<div class="tag out">OUT</div></div>
 <div class="team">{img(d)}{nm(d, f'{d["w"]} wins')}<div class="tag in">IN</div></div></div></div>
<div class="sc" id="why"><h1>Lose in overtime, still get a point.</h1><div class="sub">Points for losing past 60 minutes</div>
 <div style="margin-top:26px">{ot(d)}{ot(u)}</div></div>
<div class="sc" id="rule"><h1>Now make a win in 60 minutes worth 3.</h1><div class="sub">Past 60 minutes: win 2, loss 1.</div>
 <div style="margin-top:26px"><div class="team">{img(u)}{nm(u, "wins in 60 minutes")}<div class="big" data-n="{u['rw']}"></div></div>
 <div class="team">{img(d)}{nm(d, "wins in 60 minutes")}<div class="big" data-n="{d['rw']}"></div></div></div></div>
<div class="sc" id="swap"><h1 class="a" style="position:absolute">Same games.<br>New math.</h1><h1 class="b"><span style="display:block">{U} in.</span><span style="display:block">{N} out.</span></h1>
 <div class="hd"></div><div class="tb">{trs}<div class="cut" style="top:{3 * ROW + 5}px"><span>Playoff line</span></div></div></div>
<div class="sc" id="ask"><h1>Which way would you keep it?</h1>
 <div class="pick">{img(d)}<div>The NHL’s way<small>{N} in</small></div></div>
 <div class="pick">{img(u)}<div>3 for a win in 60<small>{U} in</small></div></div><div class="sub" style="margin-top:22px">Tell me in the comments.</div></div>"""
    data = json.dumps(dict(scenes=SCENES, rows=[{k: r[k] for k in ("from", "to", "p0", "p1")} for r in rows]))
    foot = f'Through {through:%b} {through.day}. {U} {u["gp"]} games, {N} {d["gp"]}.'
    css = CSS % dict(paper=PAPER, ink=INK, red=RED, row=ROW)
    return (f'<!doctype html><meta charset="utf-8"><style>{css}</style>{wordmark_font()}<body><div class="mh">{mark(27, "hockey")}The Fine Print'
            f'<span>Who’s Really In?</span></div>{body}<div class="ft">{foot}</div><script>{JS % (data, ROW)}</script></body>')


NODE = """
const {chromium}=require('playwright');const fs=require('fs');const [,,html,dir,times]=process.argv;
(async()=>{const T=JSON.parse(fs.readFileSync(times)),N=Math.min(3,T.length);
await Promise.all([...Array(N).keys()].map(async w=>{const b=await chromium.launch();
const p=await b.newPage({viewport:{width:540,height:960},deviceScaleFactor:2});
await p.goto('file://'+html);await p.evaluate(()=>document.fonts.ready);
for(let i=w;i<T.length;i+=N){await p.evaluate(t=>seek(t),T[i]);
 await p.screenshot({path:dir+'/'+String(i).padStart(5,'0')+'.jpg',type:'jpeg',quality:95});}
await b.close()}))})().catch(e=>{console.error(e);process.exit(1)});
"""


def shoot(html, times, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / "p.html").write_text(html); (td / "t.json").write_text(json.dumps(times)); (td / "s.js").write_text(NODE)
        subprocess.run(["node", td / "s.js", td / "p.html", folder.resolve(), td / "t.json"], check=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv"); ap.add_argument("--up", required=True); ap.add_argument("--down", required=True)
    ap.add_argument("--through", required=True); ap.add_argument("--out", required=True); ap.add_argument("--stills", action="store_true")
    a = ap.parse_args(argv)
    divs, u, d = load(a.csv, a.up, a.down)
    bad = check(u, d)
    if bad:
        raise SystemExit("This story isn't true in these standings: " + ", ".join(bad))
    html = page(divs, u, d, dt.date.fromisoformat(a.through))
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    total = sum(s for _, s in SCENES)
    if a.stills:
        shoot(html, [0, 2, 12.5, 21.5, 22.4, 23.1, 26, 29.5], out.with_name(out.name + "-stills"))
        return
    with tempfile.TemporaryDirectory() as td:
        shoot(html, [i / FPS for i in range(round(total * FPS))], pathlib.Path(td))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{td}/%05d.jpg", "-f", "lavfi", "-i",
                        "anullsrc=r=48000:cl=stereo", "-shortest", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                        "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-colorspace", "bt709", "-color_primaries", "bt709",
                        "-color_trc", "bt709", "-c:a", "aac", "-movflags", "+faststart", out.with_suffix(".mp4")], check=True)
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
