"""Model vs Eric: The Scorecard (layout approved by Eric, Dec 22 2026). One 4:5 card per NFL week: finals, closing line,
both score picks, and a light for each pick on the winner and on the spread.

    python nfl/scorecard.py --games nfl/raw/games.csv --week 15 --out card.png     # writes card.png, prints the facts as JSON

Grading: picks as posted on Wednesday (pick_ledger, eric_picks). Against the spread = the side a score pick takes against the
closing line in the nflverse schedule file; a pick equal to the line takes no side. Ties count only against the spread.
"""
import argparse, json, pathlib, subprocess, sys, warnings
import pandas as pd

warnings.filterwarnings("ignore")
R = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / "nfl")]
import brand, eric_picks as E, pick_record as PR, weekly as W  # noqa: E402
from visual import fit  # noqa: E402

PRIOR = .551     # Eric's own winning percentage before his picks were tracked here (his count, Dec 22 2026)
TRACKED = 15     # first week his picks are on file
ap = argparse.ArgumentParser(); ap.add_argument("--games", default=str(R / "nfl/raw/games.csv")); ap.add_argument("--week", type=int, required=True); ap.add_argument("--out", required=True)
a_ = ap.parse_args(); wk, out = a_.week, str(pathlib.Path(a_.out).resolve())
G=pd.read_csv(a_.games,low_memory=False)
left=G[(G.season==2026)&(G.week==wk)&G.home_score.isna()]
if len(left): sys.exit(f'Week {wk} is not over: '+', '.join(left.game_id))
L=PR.ledger(2026); add=PR.lock_posted(2026,dry=True)
if add: L=pd.concat([L,*add.values()],ignore_index=True)
X=E.grade(E.load(2026),G,L); X=X[(X.week==wk)&X.fh.notna()].copy()
miss=set(G[(G.season==2026)&(G.week==wk)].game_id)-set(X.game_id)
if miss: sys.exit(f'Week {wk}: no pick from Eric before kickoff for '+', '.join(sorted(miss)))
X['line']=X.game_id.map(G.set_index('game_id').spread_line); X=X.sort_values(['gameday','kick_et','game_id'],kind='stable')
logo=lambda t,h:f'<img src="{(R/"assets/logos/nfl_full"/(t+".png")).as_uri()}" style="height:{h}px;width:{h*1.35:.0f}px">'
AB=lambda t:'LAR' if t=='LA' else t
f1=lambda v:'pick' if v==0 else f'{v:+g}'.replace('-','\u2212')
def ats(p,x):
    """the score pick against the closing line; None when they are equal"""
    m=(p[1]-p[3])*(1 if p[0]==x.home else -1)
    return PR.spread_result(m,x.line,x.fh-x.fa) or None
COL={'W':'#45AD72','L':'#B3261E'}
def light(r): return f'<svg class=sh width=24 height=24 viewBox="0 0 24 24"><circle cx=12 cy=12 r=11 fill="{COL.get(r,"#CFC6B5")}"/></svg>'
tot={k:{'su':[],'ats':[]} for k in 'me'}; rows=''; led=L.set_index('game_id')
for x in X.itertuples():
    tie=x.fh==x.fa; win='' if tie else x.home if x.fh>x.fa else x.away
    ep=(x.home,int(x.home_score),x.away,int(x.away_score)) if x.home_score>x.away_score else (x.away,int(x.away_score),x.home,int(x.home_score))
    cells=''
    for k,p in (('m',E.model_score_pick(x.game_id)),('e',ep)):
        su='T' if tie else 'W' if p[0]==win else 'L'; a=ats(p,x); tot[k]['su'].append(su); tot[k]['ats'].append(a)
        assert k=='e' or led.loc[x.game_id,'pick']==p[0]
        cells+=f'<td class=b>{logo(p[0],32)}<span class=p>{p[1]}-{p[3]}</span></td><td class=c>{light(su)}</td><td class=c>{light(a)}</td>'
    fav,ln=(x.home,-x.line) if x.line>0 else (x.away,x.line)
    sc=lambda t,v:f'<b style="color:{W.ink(t)}">{int(v)}</b>' if t==win else f'<b>{int(v)}</b>'
    rows+=f'<tr><td class=f>{logo(x.away,34)}<span class=n>{sc(x.away,x.fa)}</span><span class=at>at</span>{logo(x.home,34)}<span class=n>{sc(x.home,x.fh)}</span></td><td class=ln>{AB(fav)} {f1(ln)}</td>{cells}</tr>'
def cnt(v): w,l,p=(v.count(z) for z in 'WLP'); return w,l,f'{w}-{l}'+(f'-{p}' if p else '')
res=G.set_index('game_id'); L=L.assign(r=L.game_id.map(res.home_score-res.away_score)); D=L[L.r.notna()&(L.r!=0)]
pc=lambda w,l:f'{w/(w+l):.3f}'.lstrip('0')
def rec(d): w=int(((d.pick==d.home)==(d.r>0)).sum()); return w,len(d)-w
n0=len(D[D.week<TRACKED]); e0=round(PRIOR*n0); e0=(e0,n0-e0)          # his percentage over every decided game before tracking began
XA=E.grade(E.load(2026),G,L); XA=XA[(XA.week<=wk)&XA.eric_su.notna()]; ew=int(XA.eric_su.sum()); eall=(e0[0]+ew,e0[1]+len(XA)-ew)
mall,mpr=rec(D[D.week<=wk]),rec(D[D.week<TRACKED])
su={k:cnt(tot[k]['su']) for k in 'me'}; at={k:cnt(tot[k]['ats']) for k in 'me'}
# the Wednesday preview prints the same record (pick_record.posted_record): stop if the two ever differ
R_=PR.posted_record(G,2026,wk+1)["last"]
for mine,theirs in ((su['m'][2],R_["su"]),(at['m'][2],R_["ats"].removesuffix("-0"))):
    if mine!=theirs: sys.exit(f'Week {wk}: the scorecard has the model at {mine}, the pick record has {theirs}')
def box(t,a,b,wa,wb,sub=('','')):
    q=lambda n,v,w,s:f'<div><span class=who>{n}</span><b class="{"up" if w else ""}">{v}</b><span class=pc>{s}</span></div>'
    return f'<div class=x><h2>{t}</h2><div class=two>{q("Model",a,wa>=wb,sub[0])}{q("Eric",b,wb>=wa,sub[1])}</div></div>'
v=lambda r:r[0]/(r[0]+r[1])
page=f"""<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;background:#F4EFE6;color:#1A1612;font-family:Inter;padding:32px 44px 20px;display:flex;flex-direction:column}}
h1{{font-size:46px;font-weight:800;letter-spacing:-.035em;line-height:1.05;margin:12px 0 14px;display:flex;justify-content:space-between;white-space:nowrap}}
.top{{display:grid;grid-template-columns:1fr 1fr 1.22fr;border-top:4px solid;border-bottom:4px solid;padding:13px 0 12px}}.x+.x{{border-left:1px solid #1A161240;padding-left:22px}}h2{{font-size:19px;font-weight:800;margin-bottom:7px}}.two{{display:grid;grid-template-columns:1fr 1fr}}.who,.pc{{display:block;font-size:17px;font-weight:500}}.two b{{display:block;font-size:42px;font-weight:500;letter-spacing:-.04em;line-height:1.15;white-space:nowrap}}.two b.up{{font-weight:800}}.x:last-child b{{font-size:36px;line-height:1.34}}
table{{width:100%;border-collapse:collapse;font-size:21px;flex:1;margin-top:8px}}th{{font-size:16px;font-weight:700;text-align:left;padding:0 0 6px}}th.c{{text-align:center}}tr.g{{height:32px}}tr.g th{{font-size:20px;font-weight:800;padding:0}}tr{{height:1px}}tbody tr{{height:47px}}td{{border-top:1px solid #1A161226;padding:0;white-space:nowrap;vertical-align:middle}}
td img{{object-fit:contain;vertical-align:middle}}.n{{display:inline-block;width:42px;text-align:right;padding-right:6px;vertical-align:middle}}.n b{{font-weight:900}}.at{{font-size:15px;margin:0 9px 0 8px;vertical-align:middle}}.f{{width:252px}}.ln{{width:136px;padding-left:4px}}.p{{font-weight:600;margin-left:9px;vertical-align:middle}}.b{{border-left:1px solid #1A161240!important;padding-left:18px!important;width:160px}}.c{{width:68px;text-align:center;font-size:15px}}tr.g th{{text-align:center!important;padding:0!important}}.sh{{display:block;margin:auto}}.key{{display:flex;gap:22px;align-items:center;font-size:16px;font-weight:500;padding:9px 0;border-top:1px solid #1A161226}}.key span{{display:flex;gap:8px;align-items:center}}
footer{{font-size:14.5px;line-height:1.4;display:flex;justify-content:space-between;align-items:flex-end;border-top:2px solid;padding-top:8px}}</style>
{brand.masthead_html('football',center='The Eric Equation vs. The Math')}
<h1><span>Model vs Eric: The Scorecard</span><span>Week {wk}</span></h1>
<div class=top>{box('Picking winners',su['m'][2],su['e'][2],v(su['m']),v(su['e']))}{box('Against the spread',at['m'][2],at['e'][2],v(at['m']),v(at['e']))}{box('Winners, full season','%d-%d'%mall,'%d-%d'%eall,v(mall),v(eall),(pc(*mall),pc(*eall)))}</div>
<table><thead><tr class=g><th colspan=2>Final Scores</th><th class=b colspan=3>Model Pick</th><th class=b colspan=3>Eric's Pick</th></tr>
<tr><th></th><th class=ln>Line</th><th class=b></th><th class=c>Winner</th><th class=c>Spread</th><th class=b></th><th class=c>Winner</th><th class=c>Spread</th></tr></thead><tbody>{rows}</tbody></table>
<div class=key><span>{light('W')}Hit</span><span>{light('L')}Missed</span><span>{light('')}No result: a tie (the third number), or a pick equal to the line (not counted)</span></div>
<footer><span>Line = closing spread. Spread is graded on each predicted score.<br>Weeks 1 to {TRACKED-1}: model {mpr[0]}-{mpr[1]} ({pc(*mpr)}), with Weeks 1 to 13 replayed.</span><span style="text-align:right">Data and lines: nflverse<br>Gamble responsibly. 21+.</span></footer>"""
h=pathlib.Path(out).with_suffix('.html');h.write_text(page)
fit.shot(h,out,1080,1350,'body')   # never saves a page that runs off the bottom
print(json.dumps({"week":wk,"games":len(X),"model":{"winners":su['m'][2],"spread":at['m'][2],"season":"%d-%d"%mall,"season_pct":pc(*mall)},
                  "eric":{"winners":su['e'][2],"spread":at['e'][2],"season":"%d-%d"%eall,"season_pct":pc(*eall)}, "no_side":{"model":tot['m']['ats'].count(None),"eric":tot['e']['ats'].count(None)}}))
