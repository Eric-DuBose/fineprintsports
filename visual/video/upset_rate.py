"""Vertical video, "Guess the sport": how often the team with the better record loses, in the NFL, NBA and NHL this season.

    python3 -m visual.video.upset_rate --nfl games.csv --season 2026 --out out/video/upset_rate [--stills]

games.csv is nflverse's schedule file (raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv). NBA and NHL results come from
nba/data/games.csv and data/history/games.csv. A game counts when both teams had played MIN_GAMES and their win rates differed.
UPSETS names one real upset per league; facts() finds the game in the results and fails if it isn't there or isn't an upset.
"""
import argparse, base64, csv, datetime as dt, json, pathlib, sys
from collections import defaultdict
from itertools import groupby

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import logo_ink   # noqa: E402
from brand import mark, wordmark_font, INK, PAPER, RED   # noqa: E402
from visual.video.film import film, shoot   # noqa: E402

MIN_GAMES = 5
SCENES = [("hook", 4.5), ("NFL", 7.5), ("NBA", 7.5), ("NHL", 8.0), ("why", 5.5), ("ask", 4.0)]
UPSETS = {"NFL": ("SF", "49ers", "ATL", "Falcons"), "NBA": ("SA", "Spurs", "MIL", "Bucks"), "NHL": ("CAR", "Hurricanes", "CGY", "Flames")}
ART = {"NFL": "logos/nfl_full/{}.png", "NBA": "logos_tight/nba/{}.svg", "NHL": "logos_tight/nhl/{}.svg"}
LONG = {"SA": "SAS"}   # results file code -> logo and color code


def results(league, nfl_csv, season):
    """[(when, home, home score, away, away score)] for this season's finished regular-season games, oldest first."""
    if league == "NFL":
        gs = [(r["gameday"], r["home_team"], r["home_score"], r["away_team"], r["away_score"]) for r in csv.DictReader(open(nfl_csv))
              if r["season"] == str(season) and r["game_type"] == "REG" and r["home_score"]]
    elif league == "NBA":
        et = lambda s: (dt.datetime.fromisoformat(s) - dt.timedelta(hours=5)).isoformat()   # the file is in UTC
        gs = [(et(r["date"]), r["home"], r["home_score"], r["away"], r["away_score"]) for r in csv.DictReader(open(ROOT / "nba/data/games.csv"))]
    else:
        gs = [(r["date"], r["home"], r["home_goals"], r["away"], r["away_goals"]) for r in csv.DictReader(open(ROOT / "data/history/games.csv"))]
    return sorted((w, h, int(float(hs)), a, int(float(as_))) for w, h, hs, a, as_ in gs)


def tally(games):
    """(games the better record lost, games counted, every game as (when, better, worse, better's score, worse's score, records going in),
    season records). Games on the same date or start time all use the records from before it."""
    rec = defaultdict(lambda: [0, 0, 0])
    rate = lambda t: (rec[t][0] + rec[t][2] / 2) / sum(rec[t])
    lost = n = 0
    log = []
    for _, day in groupby(games, key=lambda g: g[0]):
        day = list(day)
        for w, h, hs, a, as_ in day:
            if min(sum(rec[h]), sum(rec[a])) < MIN_GAMES or hs == as_ or rate(h) == rate(a):
                continue
            b, c, bs, cs = (h, a, hs, as_) if rate(h) > rate(a) else (a, h, as_, hs)
            n += 1; lost += bs < cs
            log.append((w, b, c, bs, cs, tuple(rec[b]), tuple(rec[c])))
        for _, h, hs, a, as_ in day:
            for t, d in ((h, hs - as_), (a, as_ - hs)):
                rec[t][0 if d > 0 else 1 if d < 0 else 2] += 1
    return lost, n, log, rec


def nhl_record(team, before):
    """(wins, losses in 60 minutes, overtime and shootout losses) going into a date, the way hockey records are written."""
    w = l = o = 0
    for r in csv.DictReader(open(ROOT / "data/history/games.csv")):
        if team in (r["home"], r["away"]) and r["date"] < before:
            won = (int(r["home_goals"]) > int(r["away_goals"])) == (r["home"] == team)
            w += won; l += not won and r["decision"] == "REG"; o += not won and r["decision"] != "REG"
    return w, l, o


def facts(nfl_csv, season):
    out = {}
    for lg, (good, gn, bad, bn) in UPSETS.items():
        gs = results(lg, nfl_csv, season)
        lost, n, log, rec = tally(gs)
        hit = [g for g in log if g[1] == good and g[2] == bad and g[3] < g[4]]
        if not hit:
            raise SystemExit(f"{lg}: no {bn} upset of the {gn} in the results")
        g = hit[0]
        out[lg] = dict(pct=round(100 * lost / n), lost=lost, n=n, through=gs[-1][0][:10], score=(g[4], g[3]), then=(g[5], g[6]),
                       now=(tuple(rec[good]), tuple(rec[bad])))
    h = results("NHL", nfl_csv, season)
    when = next(g[0] for g in hit)
    out["NHL"]["then"] = tuple(nhl_record(t, when) for t in (good, bad))
    out["one_goal"] = round(100 * sum(abs(g[2] - g[4]) == 1 for g in h) / len(h))
    out["only_loss"] = out["NFL"]["now"][0][1] == 1
    if not out["NFL"]["pct"] < out["NBA"]["pct"] < out["NHL"]["pct"]:
        raise SystemExit("The reveal order NFL, NBA, NHL no longer runs low to high")
    return out


CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:540px;height:960px;overflow:hidden;background:%(paper)s;color:%(ink)s;font-family:Inter,sans-serif;font-feature-settings:"tnum" 1}
.mh{position:absolute;left:36px;right:36px;top:112px;display:flex;align-items:center;gap:8px;border-bottom:2px solid %(ink)s;padding-bottom:8px;font:700 21px Lora,FinePrintLora,serif}
.pl{position:absolute;left:36px;right:36px;top:170px;display:flex;gap:10px}
.pl b{flex:1;text-align:center;font:800 27px/50px Inter;border:2px solid %(ink)s;border-radius:8px}
.sc{position:absolute;left:36px;right:36px;top:240px;height:455px;opacity:0}
.ft{position:absolute;left:36px;right:36px;top:704px;border-top:1px solid %(ink)s66;padding-top:7px;font:500 16px/1.35 Inter;color:#4A4239}
h1{font:800 45px/1.06 Inter;letter-spacing:-.025em}
.huge{font:800 196px/.95 Inter;letter-spacing:-.06em;color:%(red)s;margin:4px 0 6px -8px;transform-origin:0 60%%}
.sub{font:600 23px/1.3 Inter;color:#4A4239;margin-top:8px}
.num{font:800 120px/.95 Inter;letter-spacing:-.05em;transform-origin:0 60%%}
.t{display:flex;align-items:center;gap:16px;height:112px;border-top:2px solid %(ink)s26}
.t img{width:80px;height:80px;object-fit:contain}
.t div{font:800 30px/1.15 Inter}.t small{display:block;font:600 21px/1.3 Inter;color:#4A4239}
.t i{margin-left:auto;font:800 50px/1 Inter;font-style:normal}
"""

JS = """
const D=%s;const $=q=>document.querySelector(q);
const cl=x=>Math.max(0,Math.min(1,x)),ez=x=>1-Math.pow(1-cl(x),3),io=x=>{x=cl(x);return x*x*(3-2*x)};
const rise=(e,x)=>{const k=ez(x);e.style.opacity=k;e.style.transform='translateY('+(1-k)*24+'px)'};
const punch=(e,x)=>{e.style.transform='scale('+(1+.10*Math.sin(Math.PI*cl(x)))+')'};
window.seek=t=>{let s=0;const L=['NFL','NBA','NHL'];
 D.scenes.forEach(([n,d],i)=>{const u=t-s,last=i==D.scenes.length-1,e=$('#'+n);s+=d;
  if(!i)L.forEach((l,j)=>{$('#p'+l).style.transform='scale('+(1+.06*Math.sin(Math.PI*cl((u-2.6-j*.22)/.35)))+')'});
  const inn=i?io(u/.2):1,out=last?1:1-io((u-d+.15)/.15);e.style.opacity=(u>=0&&(u<d||last))?Math.min(inn,out):0;
  if(L.includes(n)){const p=$('#p'+n);const on=u>=0&&u<d||n=='NHL'&&u>=d;p.style.background=on?(n=='NHL'?D.red:D.ink):'';p.style.color=on?D.paper:'';
    p.style.opacity=u>=d&&n!='NHL'?.3:1;}
  if(u<0||u>d&&!last)return;
  if(n=='hook'){punch($('.huge'),(u-.9)/.4)}
  else if(L.includes(n)){const m=e.querySelector('.num');m.textContent=Math.round(ez((u-.3)/.8)*m.dataset.n)+'%%';punch(m,(u-1.1)/.35);
    const a=d*.36;[...e.querySelectorAll('.t')].forEach((g,j)=>rise(g,(u-a-j*d*.22)/.35))}
  else [...e.querySelectorAll('.v')].forEach((g,j)=>rise(g,(u-.1-j*1.5)/.35));
 })};
seek(0);
"""


def rec_text(r, lg):
    return f"{r[0]}-{r[1]}" + (f"-{r[2]}" if r[2] else "")


def page(f):
    def art(lg, t):
        p = ROOT / "assets" / ART[lg].format(LONG.get(t, t))
        return f'<img src="data:image/{"png" if p.suffix == ".png" else "svg+xml"};base64,{base64.b64encode(p.read_bytes()).decode()}">'

    def reveal(lg):
        good, gn, bad, bn = UPSETS[lg]
        x = f[lg]; inks = logo_ink.inks(lg.lower(), LONG.get(good, good), LONG.get(bad, bad))
        # hockey rows show the records going into the game, the others the records now
        gr, br = (x["now"] if lg != "NHL" else x["then"])
        red = f' style="color:{RED}"' if lg == "NHL" else ""
        tail = ("" if lg != "NHL" else " going in")
        note = ". Their only loss." if lg == "NFL" and f["only_loss"] else ""
        return (f'<div class="sc" id="{lg}"><div class="num" data-n="{x["pct"]}"{red}></div><div class="sub">of games, the better record lost</div>'
                f'<div style="margin-top:24px"><div class="t">{art(lg, good)}<div style="color:{inks[0]}">{gn}<small>{rec_text(gr, lg)}{tail}{note}</small></div><i>{x["score"][1]}</i></div>'
                f'<div class="t">{art(lg, bad)}<div style="color:{inks[1]}">{bn}<small>{rec_text(br, lg)}{tail}</small></div><i>{x["score"][0]}</i></div></div></div>')

    day = lambda s: f"{('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')[int(s[5:7]) - 1]} {int(s[8:10])}"
    body = f"""<div class="sc" id="hook"><h1>The better team loses</h1><div class="huge">{f['NHL']['pct']}%</div><h1>of the time.<br>Guess the sport.</h1></div>
{reveal('NFL')}{reveal('NBA')}{reveal('NHL')}
<div class="sc" id="why"><div class="v"><h1>Why hockey?</h1></div><div class="v" style="margin-top:20px"><div class="num" style="color:{RED}">{f['one_goal']}%</div>
<h1 style="margin-top:8px">of NHL games end one goal apart.</h1></div><div class="v sub" style="font-size:27px;margin-top:20px">One bounce can flip it.</div></div>
<div class="sc" id="ask"><h1 style="font-size:58px">What’s the worst loss your team took this year?</h1><div class="v sub" style="font-size:27px;margin-top:24px">Tell me in the comments.</div></div>"""
    foot = (f"Better team: better record going in, {MIN_GAMES}+ games played. This season: NFL through {day(f['NFL']['through'])}, "
            f"NBA {day(f['NBA']['through'])}, NHL {day(f['NHL']['through'])}.")
    css = CSS % dict(paper=PAPER, ink=INK, red=RED)
    pills = "".join(f'<b id="p{lg}">{lg}</b>' for lg in UPSETS)
    return (f'<!doctype html><meta charset="utf-8"><style>{css}</style>{wordmark_font()}<body><div class="mh">{mark(27, "hockey")}The Fine Print</div>'
            f'<div class="pl">{pills}</div>{body}<div class="ft">{foot}</div>'
            f'<script>{JS % json.dumps(dict(scenes=SCENES, ink=INK, paper=PAPER, red=RED))}</script></body>')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--nfl", required=True); ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--stills", action="store_true")
    a = ap.parse_args(argv)
    f = facts(a.nfl, a.season)
    print(json.dumps(f))
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    if a.stills:
        return shoot(page(f), [0, 3, 6, 11.5, 19, 27, 32.5, 36.5], out.with_name(out.name + "-stills"))
    film(page(f), sum(s for _, s in SCENES), out.with_suffix(".mp4"))
    print("wrote", out.with_suffix(".mp4"))


if __name__ == "__main__":
    main()
