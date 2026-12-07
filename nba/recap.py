"""NBA game recap one-pager (Press Box style), built on the house models in models.py.
Usage: python3 nba/recap.py GAME_ID      (story copy from nba/stories/GAME_ID.json if present)
Writes graphics/nba/<date>/NBA Recap AWAY at HOME.png and nba/raw/facts/GAME_ID.json (for the Reporter)."""
import sys, json, math, colorsys, subprocess, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT.parent))
import models as M
from brand import masthead_html

GID = sys.argv[1]
STORY = json.loads((ROOT / f"stories/{GID}.json").read_text()) if (ROOT / f"stories/{GID}.json").exists() else {}
g = M.GAMES.set_index("game_id").loc[GID]
H, A = g.home, g.away
HS, AS = int(g.home_score), int(g.away_score)
WIN, LOSE = (H, A) if HS > AS else (A, H)
NICK = {H: g.home_nick, A: g.away_nick}
SC = {H: HS, A: AS}
DATE = g.date_et

# ---------------------------------------------------------------- colors (same rules as the NFL recap)
PAPER, INK, MUTED, ACCENT = "#F4EFE6", "#1A1612", "#3A342D", "#B4361B"
def hx(c): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
def lum(rgb):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g_, b = map(f, rgb); return .2126 * r + .7152 * g_ + .0722 * b
def contrast(a, b): la, lb = sorted([lum(hx(a)), lum(hx(b))], reverse=True); return (la + .05) / (lb + .05)
def to_hex(rgb): return "#%02x%02x%02x" % tuple(int(v * 255) for v in rgb)
def ink(c):
    r, g_, b = hx(c); h_, l, s = colorsys.rgb_to_hls(r, g_, b)
    if lum((r, g_, b)) < .012 and s > .15: l = max(l, .26)
    while contrast(to_hex(colorsys.hls_to_rgb(h_, l, s)), PAPER) < 4.5 and l > .05: l -= .02
    return to_hex(colorsys.hls_to_rgb(h_, l, s))
def hued(c): r, g_, b = hx(c); return max(r, g_, b) - min(r, g_, b) >= .08
def dist(a, b):
    (r1, g1, b1), (r2, g2, b2) = [tuple(v * 255 for v in hx(x)) for x in (a, b)]; rm = (r1 + r2) / 2
    return (((512 + rm) * (r1 - r2) ** 2 / 256) + 4 * (g1 - g2) ** 2 + ((767 - rm) * (b1 - b2) ** 2 / 256)) ** .5
def palette(p, a):
    out = [ink("#" + c) for c in (p, a) if isinstance(c, str) and hued("#" + c)]
    return list(dict.fromkeys(out)) or [INK]
HP, AP = palette(g.home_color, g.home_alt), palette(g.away_color, g.away_alt)
pair = next(((h, a) for h in HP for a in AP if dist(h, a) >= 150), (HP[0], AP[-1]))
COL = {H: pair[0], A: pair[1]}; COL.update(STORY.get("colors", {}))
sg = lambda x, d=1: (f"{x:+.{d}f}" if round(x, d) != 0 else f"{0:.{d}f}").replace("-", "−")
pct = lambda x: f"{100 * x:.0f}%"

# ---------------------------------------------------------------- numbers
RT = M.power(DATE)
pre_h, pre_m = M.pregame_wp(H, A, RT)
P = M.ingame(GID, pre_m)
P = P[P.type != "Substitution"].reset_index(drop=True)
P["mins"] = 48 - P.t / 60
P.loc[P.period > 4, "mins"] = 48 + (P.period - 5) * 5 + 5 - P.t / 60
wwp = P.hwp if WIN == H else 1 - P.hwp
low_i = int(wwp[P.t > 0].idxmin()); LOW = P.loc[low_i]
low_w = float(wwp[low_i])
# biggest swings (one per play cluster), most recent 5 shown on the chart
cand = P[(P.type.str.contains("Timeout|End|Review|Substitution", na=False) == False) & P.p1.notna()].copy()
cand["sw"] = np.where(cand.team == WIN, cand.dwp if WIN == H else -cand.dwp, -(cand.dwp if WIN == H else -cand.dwp))
cand["key"] = cand.period.astype(str) + cand.clock.astype(str)
net = cand.groupby("key").dwp.sum()
lead = cand.loc[cand.dwp.abs().groupby(cand.key).idxmax()].copy()
lead["hwp"] = lead.key.map(cand.groupby("key").hwp.last()); lead["dwp"] = lead.key.map(net)
lead["a"] = lead.dwp.abs()
swings = lead.sort_values("a", ascending=False).head(5).sort_index()
TG = M.tg(); tw = TG[TG.game_id == GID].set_index("team")
FPM, LG3 = M.fine_print_margin(GID)
ftp, lgft = M.ft_pct_season()
pb = M.PB[(M.PB.game_id == GID) & (M.PB.dnp != True) & M.PB.FG.notna()].copy()
pb["gs"] = pb.apply(M.game_score, axis=1)
pb = pb.merge(M.player_wpa(GID, pre_m), on=["player_id", "team"], how="left").fillna({"wpa": 0})
pb[["ftm", "fta"]] = pb.FT.apply(lambda s: pd.Series(M.mk(s)))
pb["xft"] = pb.fta * pb.player_id.map(ftp).fillna(lgft)
ff = M.four_factor_points(GID, WIN)
luck3 = {t: 3 * (tw.loc[t, "tpm"] - LG3 * tw.loc[t, "tpa"]) for t in (H, A)}
luckft = {t: float(pb[pb.team == t].ftm.sum() - pb[pb.team == t].xft.sum()) for t in (H, A)}
fpm_w = FPM[WIN] - FPM[LOSE]; act_w = SC[WIN] - SC[LOSE]
comeback = M.comeback(GID)
RR = M.rarity(GID)
top = lambda q: f"Top {max(1, round(100 * q))}%"
# season context for the chips
def season_rank(col, team, val):
    s = TG[TG.team == team][col]; return int((s > val).sum()) + 1, len(s)

# ---------------------------------------------------------------- chart: win probability river
# one point per moment: plays at the same clock (a miss and its rebound, free-throw pairs) collapse to where they ended
CH = P.groupby(P.period.astype(str) + "|" + P.clock.astype(str), sort=False).last().sort_values("mins")
W_, H_, PADL, PADR, PADT, PADB = 700, 300, 44, 12, 16, 26
tmax = max(48, float(P.mins.max()))
X = lambda m: PADL + (W_ - PADL - PADR) * m / tmax
Y = lambda w: PADT + (H_ - PADT - PADB) * (1 - w)
pts = " ".join(f"{X(m):.1f},{Y(w):.1f}" for m, w in zip(CH.mins, CH.hwp))
area_top = f"M {X(0):.1f},{Y(.5):.1f} L " + " L ".join(f"{X(m):.1f},{Y(max(w, .5)):.1f}" for m, w in zip(CH.mins, CH.hwp)) + f" L {X(CH.mins.iloc[-1]):.1f},{Y(.5):.1f} Z"
area_bot = f"M {X(0):.1f},{Y(.5):.1f} L " + " L ".join(f"{X(m):.1f},{Y(min(w, .5)):.1f}" for m, w in zip(CH.mins, CH.hwp)) + f" L {X(CH.mins.iloc[-1]):.1f},{Y(.5):.1f} Z"
svg = [f'<svg width="{W_}" height="{H_}" viewBox="0 0 {W_} {H_}">']
for q in range(0, int(tmax) + 1, 12 if tmax <= 48 else 1):
    if q in (0, 12, 24, 36, 48) or (q > 48 and (q - 48) % 5 == 0):
        svg.append(f'<line x1="{X(q)}" x2="{X(q)}" y1="{PADT}" y2="{H_-PADB}" stroke="{INK}" stroke-opacity=".18"/>')
for i, lab in enumerate(["1ST", "2ND", "3RD", "4TH"]):
    svg.append(f'<text x="{X(6 + 12 * i)}" y="{H_-8}" text-anchor="middle" class="ax">{lab}</text>')
if tmax > 48: svg.append(f'<text x="{X((48 + tmax) / 2)}" y="{H_-8}" text-anchor="middle" class="ax">OT</text>')
for w in (.25, .5, .75):
    svg.append(f'<line x1="{PADL}" x2="{W_-PADR}" y1="{Y(w)}" y2="{Y(w)}" stroke="{INK}" stroke-opacity="{.5 if w == .5 else .15}" stroke-dasharray="{"" if w == .5 else "2 3"}"/>')
svg.append(f'<text x="{PADL-6}" y="{Y(.75)+4}" text-anchor="end" class="ax">75%</text><text x="{PADL-6}" y="{Y(.25)+4}" text-anchor="end" class="ax">75%</text>')
svg.append(f'<text x="{PADL+6}" y="{PADT+12}" class="side" fill="{COL[H]}">▲ {NICK[H].upper()}</text>')
svg.append(f'<text x="{PADL+6}" y="{H_-PADB-8}" class="side" fill="{COL[A]}">▼ {NICK[A].upper()}</text>')
svg.append(f'<path d="{area_top}" fill="{COL[H]}" fill-opacity=".22"/><path d="{area_bot}" fill="{COL[A]}" fill-opacity=".22"/>')
svg.append(f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')
lx, ly = X(LOW.mins), Y(LOW.hwp)
svg.append(f'<circle cx="{lx}" cy="{ly}" r="5" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
svg.append(f'<text x="{lx-8}" y="{ly + (16 if LOW.hwp > .5 else -9)}" text-anchor="end" class="lowl" fill="{ACCENT}">{NICK[WIN]} low: {pct(low_w)}</text>')
# numbered swings, nudged apart
placed = []
for k, (_, r) in enumerate(swings.iterrows(), 1):
    x, y = X(r.mins), Y(r.hwp)
    while any(abs(x - px) < 22 and abs(y - py) < 22 for px, py in placed): y += 22 if r.hwp > .5 else -22
    placed.append((x, y))
    svg.append(f'<circle cx="{x}" cy="{y}" r="10" fill="{INK}"/><text x="{x}" y="{y+4}" text-anchor="middle" class="num">{k}</text>')
svg.append("</svg>")
CHART = "".join(svg)

def clock(r): return f"Q{r.period} {r.clock}" if r.period <= 4 else f"OT{r.period-4 if r.period > 5 else ''} {r.clock}"
def short(t): t = str(t).replace("\n", " "); return t if len(t) < 52 else t[:50].rsplit(" ", 1)[0] + "…"
swing_rows = []
for k, (_, r) in enumerate(swings.iterrows(), 1):
    before = r.hwp - r.dwp
    wb, wa = (before, r.hwp) if WIN == H else (1 - before, 1 - r.hwp)
    up = wa > wb
    swing_rows.append(f'<div class="sw"><span class="n">{k}</span><div class="st"><b>{clock(r)}</b> {short(r.text)}</div>'
                      f'<div class="sv">{pct(wb)} → <b style="color:{COL[WIN] if up else COL[LOSE]}">{pct(wa)}</b></div></div>')

# ---------------------------------------------------------------- four factors (from the winner's side)
FFN = {"efg": ("Shooting", lambda t: f"{100*tw.loc[t,'efg']:.0f}% eFG"),
       "tovr": ("Turnovers", lambda t: f"{int(tw.loc[t,'tov'])} TO"),
       "orbr": ("Offensive boards", lambda t: f"{int(tw.loc[t,'orb'])} OREB"),
       "ftr": ("Free throws", lambda t: f"{int(tw.loc[t,'ftm'])}/{int(tw.loc[t,'fta'])} FT")}
mx = max(6, max(abs(v) for v in ff.values()))
ff_rows = []
for k, v in sorted(ff.items(), key=lambda kv: -abs(kv[1])):
    name, stat = FFN[k]; side = WIN if v >= 0 else LOSE; w = 46 * abs(v) / mx
    bar = (f'<div class="bar" style="left:50%;width:{w}%;background:{COL[WIN]}"></div>' if v >= 0 else
           f'<div class="bar" style="right:50%;width:{w}%;background:{COL[LOSE]}"></div>')
    ff_rows.append(f'<div class="ff"><div class="fn"><div>{name} <b style="color:{COL[side]}">{side} {sg(abs(v))}</b></div><span>{WIN} {stat(WIN)} · {LOSE} {stat(LOSE)}</span></div>'
                   f'<div class="ft">{bar}<div class="mid"></div></div></div>')

# ---------------------------------------------------------------- deserve-to-win
def fpm_line(t):
    return (f'<tr><td style="color:{COL[t]}"><b>{t}</b></td><td>{int(tw.loc[t,"tpm"])}/{int(tw.loc[t,"tpa"])} 3PT</td><td>{sg(luck3[t])}</td>'
            f'<td>{int(tw.loc[t,"ftm"])}/{int(tw.loc[t,"fta"])} FT</td><td>{sg(luckft[t])}</td><td><b>{sg(luck3[t] + luckft[t])}</b></td></tr>')
fpm_lead = WIN if fpm_w >= 0 else LOSE
verdict = STORY.get("verdict", f"On normal shooting, {NICK[fpm_lead]} by {abs(fpm_w):.0f}.")

def meter(label, v):
    m = max(8, abs(act_w), abs(fpm_w)); w = 46 * abs(v) / m; side = WIN if v >= 0 else LOSE
    bar = (f'<div class="bar" style="left:50%;width:{w}%;background:{COL[side]}"></div>' if v >= 0 else
           f'<div class="bar" style="right:50%;width:{w}%;background:{COL[side]}"></div>')
    return (f'<div class="ff"><div class="fn"><div>{label}</div><b style="color:{COL[side]}">{NICK[side]} {sg(abs(v))}</b></div>'
            f'<div class="ft">{bar}<div class="mid"></div></div></div>')

# ---------------------------------------------------------------- players
pb["line"] = pb.apply(lambda r: f"{int(r.PTS)} pts, {int(r.REB)} reb, {int(r.AST)} ast · {r.FG} FG" + (f" · {int(r.TO)} TO" if r.TO >= 3 else ""), axis=1)
def side_rows(t):
    x = pb[pb.team == t].sort_values("wpa", ascending=False)
    return pd.concat([x.head(3), x.tail(1)])
wmx = max(.3, pb.wpa.abs().max())
def prow(r):
    w = 48 * abs(r.wpa) / wmx; c = COL[r.team]
    bar = (f'<div class="bar" style="left:50%;width:{w}%;background:{c}"></div>' if r.wpa >= 0 else
           f'<div class="bar" style="right:50%;width:{w}%;background:{c};opacity:.55"></div>')
    return (f'<tr><td class="pn" style="color:{c}">{r["name"]}<span>{r.line}</span></td><td class="gs">{r.gs:.1f}</td>'
            f'<td class="wb"><div class="ft">{bar}<div class="mid"></div></div></td><td class="wv" style="color:{c}">{sg(100*r.wpa,0)}</td></tr>')
def ptable(t):
    return (f'<table class="pt"><tr><th style="color:{COL[t]}">{NICK[t].upper()}</th><th style="text-align:right">GM SCORE</th><th></th><th style="text-align:right">WPA</th></tr>'
            + "".join(prow(r) for _, r in side_rows(t).iterrows()) + "</table>")
best = pb.sort_values("wpa", ascending=False).iloc[0]
gsl = pb.sort_values("gs", ascending=False).iloc[0]
worst = pb.sort_values("wpa").iloc[0]
twist = ""
if gsl["name"] != best["name"]:
    twist = (f'<b>The fine print:</b> {gsl["name"]} had the best Game Score ({gsl.gs:.1f}), '
             + (f'but the worst win probability added on the floor ({sg(100*worst.wpa,0)} points).' if worst["name"] == gsl["name"] else
                f'yet {best["name"]} moved the win chance most ({sg(100*best.wpa,0)} points).'))

# ---------------------------------------------------------------- chips
to_rank, to_n = season_rank("tov", LOSE, tw.loc[LOSE, "tov"])
late_to = P[(P.period >= 4) & (P.t <= 90) & P.type.str.contains("Turnover", na=False) & (P.team == LOSE)]
late_by = late_to.p1.value_counts()
chips = [(pct(low_w), f"{NICK[WIN].upper()}' LOW POINT", f"Down {int(abs(LOW.margin))}, {LOW.clock} left. {RR['n_low']} of {RR['n']} winners got this low"),
         (f"{int(tw.loc[WIN,'orb'])}–{int(tw.loc[LOSE,'orb'])}", "OFFENSIVE REBOUNDS", f"{NICK[WIN]} won the glass, worth {sg(ff['orbr'])} points"),
         (f"{int(tw.loc[LOSE,'tov'])}", f"{NICK[LOSE].upper()} TURNOVERS", f"Their {'most' if to_rank == 1 else str(to_rank) + ('nd' if to_rank == 2 else 'rd' if to_rank == 3 else 'th') + ' most'} in {to_n} games; {len(late_to)} in the last 90 seconds"),
         (f"{'+' if fpm_w >= 0 else '−'}{abs(fpm_w):.1f}", "FINE PRINT MARGIN", f"{NICK[fpm_lead]} on normal 3PT and FT shooting")]
chip_html = "".join(f'<div class="chip"><div class="cv" style="color:{ACCENT if i in (0, 3) else INK}">{v}</div><div><div class="ck">{k}</div><div class="cs">{s}</div></div></div>' for i, (v, k, s) in enumerate(chips))

lines_h, lines_a = g.home_lines.split("|"), g.away_lines.split("|")
qh = "".join(f"<th>{i+1 if i < 4 else 'OT'}</th>" for i in range(len(lines_h)))
lsc = (f'<table class="ls"><tr><th></th>{qh}<th>T</th></tr>'
       + "".join(f'<tr><td style="color:{COL[t]}">{t}</td>' + "".join(f"<td>{x}</td>" for x in L) + f'<td class="t">{SC[t]}</td></tr>'
                 for t, L in ((A, lines_a), (H, lines_h))) + "</table>")
when = pd.Timestamp(DATE).strftime("%A, %B %-d, %Y")
kicker = STORY.get("kicker", f"{NICK[WIN]} win").upper()
deck = STORY.get("deck", "")
r_, hca_, pace_ = RT
head = f'<span style="color:{COL[WIN]}"><i>{NICK[WIN]} {SC[WIN]}</i></span>, <span style="color:{COL[LOSE]}">{NICK[LOSE]} {SC[LOSE]}</span>'

html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1200px;height:1500px;background:{PAPER};color:{INK};font-family:Inter,sans-serif;padding:20px 48px 0;position:relative;font-variant-numeric:tabular-nums}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-end;margin-top:14px}}
.kick{{font-weight:800;letter-spacing:.14em;font-size:14px;color:{ACCENT};margin-bottom:6px}}
h1{{font-family:Lora,serif;font-weight:700;font-size:58px;line-height:1}}
.sub{{font-size:15px;margin-top:8px}} .sub b{{font-weight:700}}
.ls{{border-collapse:collapse;font-size:21px;line-height:1.2}} .ls th{{font-size:12px;font-weight:700;padding:0 9px}} .ls td{{padding:0 9px;text-align:center}}
.ls td:first-child{{font-weight:800;text-align:left;padding-left:0}} .ls .t{{font-weight:800;border-left:1.5px solid {INK}}}
.rec{{font-size:13.5px;text-align:right;margin-top:4px;font-weight:600}}
.dbl{{border-top:3px solid {INK};border-bottom:1px solid {INK};height:6px;margin:14px 0 12px}}
.deck{{font-family:Lora,serif;font-style:italic;font-size:19.5px;line-height:1.38}}
.chips{{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid {INK}40;border-bottom:1px solid {INK}40;margin-top:14px}}
.chip{{display:flex;gap:12px;align-items:center;padding:12px 14px;border-left:1px solid {INK}30}} .chip:first-child{{border-left:none;padding-left:4px}}
.cv{{font-family:Lora,serif;font-weight:700;font-size:38px;white-space:nowrap}} .ck{{font-weight:800;font-size:12.5px;letter-spacing:.08em}} .cs{{font-size:13px;line-height:1.3;margin-top:2px}}
.sec{{border-top:4px solid {INK};padding:10px 0 0;margin-top:19px}}
.sh{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px}} .sh h2{{font-weight:800;letter-spacing:.12em;font-size:14px}} .sh span{{font-size:12.5px}}
.two{{display:grid;grid-template-columns:700px 1fr;gap:28px}}
svg text.ax{{font:700 10.5px Inter;fill:{MUTED};letter-spacing:.06em}} svg text.side{{font:800 11px Inter;letter-spacing:.12em}}
svg text.num{{font:800 11px Inter;fill:{PAPER}}} svg text.lowl{{font:800 12px Inter;paint-order:stroke;stroke:{PAPER};stroke-width:4px}}
.sw{{display:grid;grid-template-columns:26px 1fr auto;gap:8px;align-items:center;padding:5px 0;border-bottom:1px solid {INK}25;font-size:14px;line-height:1.3}}
.sw .n{{width:22px;height:22px;border-radius:50%;background:{INK};color:{PAPER};font-weight:800;font-size:11.5px;display:flex;align-items:center;justify-content:center}}
.sw .sv{{white-space:nowrap;font-size:14px}} .pre{{font-size:13.5px;line-height:1.4;margin-top:10px}}
.ff{{padding:4px 0;border-bottom:1px solid {INK}20}} .fn{{font-weight:800;font-size:14.5px;display:flex;justify-content:space-between;align-items:baseline}} .fn span{{font-weight:500;font-size:13px}}
.ft{{position:relative;height:18px;margin-top:5px}} .bar{{position:absolute;top:2px;height:14px}} .mid{{position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1.5px solid {INK}}}
.fv{{position:absolute;top:0;font-weight:800;font-size:13.5px;white-space:nowrap}}
.verdict{{font-family:Lora,serif;font-weight:700;font-size:25px;line-height:1.2;margin:2px 0 10px}}
.fp{{width:100%;border-collapse:collapse;font-size:14.5px}} .fp th{{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-align:left;padding:4px 6px;border-bottom:1.5px solid {INK}}}
.fp td{{padding:6px 6px;border-bottom:1px solid {INK}20}}
.meter{{display:flex;height:34px;margin:12px 0 6px;font-weight:800;color:{PAPER};font-size:15px}} .meter div{{display:flex;align-items:center;padding:0 10px}}
.note{{font-size:13.5px;line-height:1.4}}
.rare{{margin-top:8px}} .rh{{font-weight:800;font-size:12.5px;letter-spacing:.1em}} .rh span{{font-weight:500;letter-spacing:0;font-size:12px;margin-left:4px}}
.rg{{display:grid;grid-template-columns:1fr 1fr;gap:6px 16px;margin-top:6px}} .rg div{{display:grid;grid-template-columns:1fr auto;align-items:baseline;border-top:1px solid {INK}30;padding-top:3px}}
.rg b{{font-size:13px;font-weight:800}} .rg em{{font-style:normal;font-family:Lora,serif;font-weight:700;font-size:18px;color:{ACCENT}}} .rg span{{grid-column:1/3;font-size:12px;line-height:1.25}}
.pt{{width:100%;border-collapse:collapse}} .pt th{{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-align:left;padding:2px 6px 5px;border-bottom:1.5px solid {INK}}}
.pt td{{padding:6px 6px;border-bottom:1px solid {INK}20;vertical-align:middle}} .pn{{font-family:Lora,serif;font-weight:700;font-size:18px;white-space:nowrap}} .pn span{{display:block;font-family:Inter;font-weight:500;font-size:12.5px;color:{INK}}}
.gs{{font-weight:700;font-size:16px;text-align:right;width:70px}} .wb{{width:150px}} .wv{{font-weight:800;font-size:16px;text-align:right;width:56px}}
.potg{{display:flex;justify-content:space-between;align-items:center;border-left:5px solid {COL[best.team]};padding:8px 14px;margin-top:12px;background:{INK}08}}
.potg .k{{font-size:12px;font-weight:800;letter-spacing:.1em;color:{ACCENT}}} .potg .nm{{font-family:Lora,serif;font-style:italic;font-weight:700;font-size:26px;color:{COL[best.team]}}}
.potg .v{{font-weight:800;font-size:28px;color:{COL[best.team]};text-align:right;line-height:1}} .potg .v small{{display:block;font-size:11px;letter-spacing:.08em;color:{INK}}}
.foot{{position:absolute;left:48px;right:48px;bottom:16px;border-top:1px solid {INK};padding-top:7px;display:flex;justify-content:space-between;gap:30px;font-size:11.5px;line-height:1.4}}
</style></head><body>
{masthead_html("basketball", right=None)}
<div class="hdr"><div><div class="kick">{kicker}</div><h1>{head}</h1>
<div class="sub"><b>Fine Print pregame:</b> {NICK[H]} {pct(pre_h)} · {NICK[A]} {pct(1-pre_h)} · {when}</div></div>
<div>{lsc}<div class="rec">{A} {g.away_record} · {H} {g.home_record}</div></div></div>
<div class="dbl"></div>
<div class="deck">{deck}</div>
<div class="chips">{chip_html}</div>
<div class="two">
 <div class="sec"><div class="sh"><h2>HOW IT SWUNG</h2><span>{NICK[H]} win chance after every play · numbered plays at right</span></div>{CHART}</div>
 <div class="sec"><div class="sh"><h2>THE SWINGS</h2><span>{NICK[WIN]} win chance: before → after</span></div>{"".join(swing_rows)}
 <div class="rare"><div class="rh">HOW RARE <span>vs. all {RR['n']} games this season</span></div>
 <div class="rg">
  <div><b>Comeback</b><em>{top(RR['p_low'])}</em><span>Low point {pct(RR['low'])}</span></div>
  <div><b>Late drama</b><em>{top(RR['p_late'])}</em><span>Swing in the last 5 minutes</span></div>
  <div><b>Biggest play</b><em>{top(RR['p_big'])}</em><span>One play moved it {100*RR['big']:.0f} pts</span></div>
  <div><b>Back and forth</b><em>{top(RR['p_swing'])}</em><span>Swing over all 48 minutes</span></div>
 </div></div></div>
</div>
<div class="two" style="grid-template-columns:1fr 1fr">
 <div class="sec"><div class="sh"><h2>WHERE IT WAS WON</h2><span>Four Factors in points of margin</span></div>{"".join(ff_rows)}</div>
 <div class="sec"><div class="sh"><h2>DESERVED TO WIN?</h2><span>Points above normal shooting</span></div>
  <div class="verdict">{verdict}</div>
  <table class="fp"><tr><th>TEAM</th><th>3-POINTERS</th><th>VS NORMAL</th><th>FREE THROWS</th><th>VS NORMAL</th><th>TOTAL</th></tr>{fpm_line(WIN)}{fpm_line(LOSE)}</table>
  {meter("Final margin", act_w)}{meter("Fine Print Margin", fpm_w)}
  <div class="note" style="margin-top:6px">League 3-point rate {100*LG3:.1f}%. Free throws judged against each shooter's season rate.</div></div>
</div>
<div class="sec"><div class="sh"><h2>WHO MOVED IT</h2><span>Top three and bottom one per side · WPA = points of win chance added</span></div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:28px">{ptable(WIN)}{ptable(LOSE)}</div>
<div class="note" style="margin-top:8px">{twist}</div>
</div>
<div class="foot"><div><b>Win probability</b>: house model on score, time, possession and the pregame rating gap, calibrated on every 2026–27 play.
<b>WPA</b> credits each play's change to the player who made it. <b>Fine Print Margin</b>: the final margin with every 3-point try worth the league rate ({100*LG3:.1f}%) and every free throw worth the shooter's season rate.
<b>Four Factors</b>: Dean Oliver's, weighted by a fit to this season's games.</div>
<div style="text-align:right;white-space:nowrap">Data: ESPN · NBA play-by-play<br>Models: The Fine Print · {len(M.GAMES)} games, 2026–27</div></div>
</body></html>'''

OUT = ROOT.parent / f"graphics/nba/{DATE}/NBA Recap {A} at {H}.png"; OUT.parent.mkdir(parents=True, exist_ok=True)
HT = ROOT / "raw/html" / f"{GID}.html"; HT.parent.mkdir(parents=True, exist_ok=True); HT.write_text(html)
js = f'''const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage({{viewport:{{width:1200,height:1500}},deviceScaleFactor:2}});
await p.goto('file://{HT.resolve()}');await p.waitForTimeout(300);
const ov=await p.evaluate(()=>Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom))-document.querySelector('.foot').getBoundingClientRect().top);
console.log('overlap px',ov.toFixed(1));await p.screenshot({{path:{json.dumps(str(OUT))}}});await b.close();}})();'''
subprocess.run(["node", "-e", js], check=True)
facts = {"game": GID, "date": DATE, "score": SC, "pregame_home": pre_h, "low": [low_w, clock(LOW), int(LOW.margin)],
         "swings": [(clock(r), r.text, round(r.dwp, 3)) for _, r in swings.iterrows()], "four_factors": ff,
         "fpm": FPM, "luck3": luck3, "luckft": luckft, "players": pb[["name", "team", "line", "gs", "wpa"]].round(3).values.tolist()}
(ROOT / "raw/facts").mkdir(parents=True, exist_ok=True)
json.dump(facts, open(ROOT / f"raw/facts/{GID}.json", "w"), indent=1, default=float)
print(OUT)
