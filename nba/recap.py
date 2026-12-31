"""NBA game recap one-pager (Press Box style), built on the house models in models.py.
Usage: python3 nba/recap.py GAME_ID      (story copy from nba/stories/GAME_ID.json if present)
Writes graphics/nba/<date>/NBA Recap AWAY at HOME.png and nba/raw/facts/GAME_ID.json (for the Reporter)."""
import re, io, sys, json, math, base64, colorsys, subprocess, pathlib
import numpy as np, pandas as pd
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT.parent))
import models as M
import play_text
import cup
from brand import masthead_html, team_logo_em
from teams import ESPN_ABBR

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
from teams import team_inks   # house team colours: exact brand hexes, perceptual clash check, secondary fallback (same as NHL)
_ca, _ch = team_inks(A, H)
COL = {H: _ch, A: _ca}; COL.update(STORY.get("colors", {}))
sg = lambda x, d=1: (f"{x:+.{d}f}" if round(x, d) != 0 else f"{0:.{d}f}").replace("-", "−")
pct = lambda x: "&gt;99%" if .995 <= x < 1 else "&lt;1%" if 0 < x < .005 else f"{100 * x:.0f}%"

# ---------------------------------------------------------------- hold: play-by-play must add up to the official final
# Every running score below comes from models.plays(), which rebuilds it from the scoring plays. If that rebuilt final
# differs from the official final, the swings, runs, low point and win-chance curve can't be trusted: stop before rendering.
_ok, _got, _want = M.pbp_final_matches(GID)
if not _ok:
    sys.stderr.write(f"HELD {GID}: the play-by-play adds up to {A} {_got[1]}, {H} {_got[0]} but the official final is "
                     f"{A} {_want[1]}, {H} {_want[0]}. No recap rendered; check ESPN's play-by-play before posting.\n")
    sys.exit(3)

# ---------------------------------------------------------------- numbers
# Pregame number: the same call the tonight card makes for this game and date (shared rating, back-to-backs, the
# injury report cached when the card rendered), so the recap and the card print one chance.
import predict
PRE = predict.pregame(H, A, DATE)
OPENING = not (M.GAMES.date_et < DATE).any()      # no earlier game this season: ratings are last season's, halved
pre_h, pre_m = PRE["p_home"], PRE["margin"]
if not math.isfinite(pre_h):
    raise SystemExit(f"{GID}: pregame chance is not a number (ratings as of {DATE}); not rendering")
P = M.ingame(GID, pre_m)
P = play_text.say_three(P[P.type != "Substitution"].reset_index(drop=True))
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
swings5 = lead.sort_values("a", ascending=False).head(5).sort_index()
swings = lead.sort_values("a", ascending=False).head(4).sort_index()       # on the page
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
act_w = SC[WIN] - SC[LOSE]
comeback = M.comeback(GID)
RR = M.rarity(GID)
top = lambda q: f"No. {max(1, round(RR['n'] * q))}"
rare = lambda q: f'<em style="color:{ACCENT if q <= .10 else INK}">{top(q)}</em>'
_nth = lambda k: f"{k}{'th' if 10 <= k % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(k % 10, 'th')}"
_per = lambda q: {1: "the first", 2: "the second", 3: "the third", 4: "the fourth"}.get(q) or ("overtime" if int(P.period.max()) == 5 else {5: "the first overtime", 6: "the second overtime", 7: "the third overtime"}.get(q, f"overtime {q-4}"))
_when = lambda r: f"with {_mmss(r.clock)} left in {_per(int(r.period))}"
def _mmss(c): c = str(c); return c if ":" in c else f"0:{int(float(c)):02d}"
def told(t):
    """ESPN's play wording as a past-tense sentence: "Trae Young makes 29-foot three point step back jumpshot" becomes
    "Trae Young made a 29-foot step back three"."""
    t = re.sub(r"\s*\([^)]*\)", "", re.sub(r"\s+", " ", str(t))).strip().rstrip(".")
    an = lambda x: ("an " if re.match(r"(?:[aeio]|8|11|18)(?!\d)", x) else "a ") + x
    k = re.match(r"(.+?) (makes|misses) (.+)", t)
    if k:
        x = k[3]
        if "free throw" in x: x = f"{'technical ' if 'technical' in x else 'flagrant ' if 'flagrant' in x else ''}free throw"
        for a_, b_ in ((r"jump ?shot", "jumper"), ("pullup", "pull-up"), ("fade away", "fadeaway"), ("floating jumper", "floater"), ("tip shot", "tip-in"), ("tip in dunk", "tip dunk"),
                       (r"three point ((?:running )?pull-up|step back|running|fadeaway|turnaround|hook|jump bank) (?:jumper|shot)", r"\1 three"), ("jump bank", "bank"), (r"three point\w* ?\w*", "three"), ("two point shot", "two")): x = re.sub(a_, b_, x)
        return f"{k[1]} {'made' if k[2] == 'makes' else 'missed'} {an(x)}".replace("-foot", "\u2011foot")
    for end_, verb in (("rebound", "grabbed"), ("bad pass turnover", "threw"), ("turnover", "committed"), ("violation", "was called for"), ("foul", "was called for"), ("charge", "was called for")):
        k = re.match(r"((?:[^a-z\s]\S*\s+)+)([a-z].*" + end_ + r")$", t)
        if k: return f"{k[1].strip()} {verb} {an(k[2])}".replace("threw an out of bounds bad pass turnover", "threw a pass out of bounds").replace("threw a bad pass turnover", "threw a bad pass")
    return t
def game_story():
    """What happened, in plain sentences, for each How rare measure. Everything is counted from the scoring plays."""
    sc = P[P.scoring == True]; m = (sc.home_score - sc.away_score) * (1 if WIN == H else -1); m = m.astype(int).tolist(); R = list(sc.itertuples())
    end = M.elapsed(int(P.period.max()), 0); t = [r.mins for r in R]; w_, l_ = NICK[WIN], NICK[LOSE]; won = m[-1]; OT = int(P.period.max()) - 4
    s_ = [0] + m; led = sum((b - a) for a, b, v in zip([0] + t, t + [end], s_) if v > 0)
    sign, changes, ch_i = 0, 0, []                          # a lead change: the other team goes ahead (ties in between don't count)
    for k, v in enumerate(m):
        if v and np.sign(v) != sign:
            if sign: changes += 1; ch_i.append(k)
            sign = np.sign(v)
    ties = sum(1 for v in m if v == 0)
    good = max([k for k, v in enumerate(m) if v <= 0], default=-1) + 1      # the basket that put the winner ahead to stay
    n_s = lambda n, a: f"{n or 'No'} {a}{'' if n == 1 else 's'}"
    worst = min(m); wk = m.index(worst); lm = int(LOW.home_score - LOW.away_score) * (1 if WIN == H else -1)
    if worst >= 0: back = f"{w_} never trailed and led by as many as {max(m)}."
    elif lm >= 0: back = f"{w_} never trailed by more than {-worst}."
    else: back = f"{w_} down {-lm} {_when(LOW)}" + (", their biggest deficit." if lm == worst else f". Biggest deficit: {-worst}, in {_per(int(R[wk].period))}.")
    i5 = [k for k, a in enumerate(t) if a <= 43]; m5 = m[i5[-1]] if i5 else 0; after = [v for a, v in zip(t, m) if a > 43]
    lch = sum(1 for k in ch_i if t[k] > 43)
    if OT > 0: late = f"{ {1: 'Overtime', 2: 'Two overtimes', 3: 'Three overtimes'}.get(OT, f'{OT} overtimes')} and {n_s(lch, 'lead change').lower()} after 5:00 left in the fourth."
    elif lch: late = f"{n_s(lch, 'lead change')} in the last 5 minutes. {w_} ahead for good {_when(R[good])}."
    elif m5 <= 0: late = f"{'Tied' if m5 == 0 else f'{w_} down {-m5}'} with 5:00 left. {w_} ahead for good {_when(R[good])}."
    else:
        lo = min([m5] + after)
        late = f"{w_} up {m5} with 5:00 left. {l_} " + ("tied it but never led again." if lo == 0 else f"got no closer than {lo}." if lo < m5 else "never cut into it.")
    b = lead.sort_values("a", ascending=False).iloc[0]; tx_ = told(b.text)
    pre = b.hwp - b.dwp; wb, wa = (pre, b.hwp) if WIN == H else (1 - pre, 1 - b.hwp)
    tx_ = re.sub(r"^(.+?) made an? ", lambda z: f"{z[1]}'s ", tx_)
    big = f"{tx_} {_when(b)}. {w_}: {pct(wb)} to {pct(wa)}."
    see = f"{n_s(changes, 'lead change')} and {n_s(ties, 'tie').lower()}. {w_} led " + ("nearly wire to wire." if round(led) >= round(end) else f"for {led:.0f} of {end:.0f} minutes.")
    return {"p_low": back, "p_late": late, "p_big": big, "p_swing": see}
def rare_panel():
    """What happened, then where it ranks on one common-to-rare scale. Same picture for every measure and every game."""
    w, story, out = 258, game_story(), []
    for name, k in (("Comeback", "p_low"), ("Late drama", "p_late"), ("Biggest play", "p_big"), ("Seesaw", "p_swing")):
        x = 6 + (w - 12) * (1 - (max(1, round(RR["n"] * RR[k])) - 1) / max(1, RR["n"] - 1)); x9 = 6 + (w - 12) * .9; c = ACCENT if RR[k] <= .10 else INK
        out.append(f'<div><div class="rr"><b>{name}</b><span>{rare(RR[k])} of {RR["n"]}</span></div><div class="rt_">{story[k]}</div>'
                   f'<svg width="{w}" height="30" viewBox="0 0 {w} 30" style="display:block;margin-top:auto"><line x1="6" x2="{x9:.1f}" y1="9" y2="9" stroke="{INK}" stroke-opacity=".3" stroke-width="2"/>'
                   f'<line x1="{x9:.1f}" x2="{w-6}" y1="9" y2="9" stroke="{ACCENT}" stroke-width="4"/><circle cx="{x:.1f}" cy="9" r="6.5" fill="{c}" stroke="{PAPER}" stroke-width="2"/>'
                   f'<text x="0" y="27" class="ax">COMMON</text><text x="{w}" y="27" text-anchor="end" class="ax" style="fill:{ACCENT}">RARE</text></svg></div>')
    return "".join(out)
def rare_head():
    """The one line to take away: the measure where this game stood out most."""
    k = min(("p_low", "p_late", "p_big", "p_swing"), key=lambda z: RR[z]); n_ = max(1, round(RR["n"] * RR[k]))
    what = {"p_low": "biggest comeback", "p_late": "most late drama", "p_big": "biggest single play", "p_swing": "most back and forth"}[k]
    if n_ == 1: return f"The {what} of any game this season."
    if RR[k] <= .10: return f"The {_nth(n_)} {what} this season." if k in ("p_low", "p_big") else f"{_nth(n_)} in the league for {what.replace('most ', '')} this season."
    if RR[k] <= .25: return f"Stood out most for {({'p_low': 'the comeback', 'p_late': 'late drama', 'p_big': 'its biggest play', 'p_swing': 'back and forth'})[k]}: top {100*RR[k]:.0f}% this season."
    return "Nothing here reached the top quarter of this season's games."
# season context for the chips
def season_rank(col, team, val):
    s = TG[TG.team == team][col]; return int((s > val).sum()) + 1, len(s)

# ---------------------------------------------------------------- chart: win probability river
# one point per moment: plays at the same clock (a miss and its rebound, free-throw pairs) collapse to where they ended
CH = P.groupby(P.period.astype(str) + "|" + P.clock.astype(str), sort=False).last().sort_values("mins")
W_, H_, PADL, PADR, PADT, PADB = 600, 186, 40, 10, 12, 24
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
svg.append(f'<path d="{area_top}" fill="{COL[H]}" fill-opacity=".22"/><path d="{area_bot}" fill="{COL[A]}" fill-opacity=".22"/>')
svg.append(f'<polyline points="{pts}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')
svg.append(f'<text x="{PADL+6}" y="{PADT+12}" class="side" fill="{COL[H]}">▲ {NICK[H].upper()}</text>')
svg.append(f'<text x="{PADL+6}" y="{H_-PADB-8}" class="side" fill="{COL[A]}">▼ {NICK[A].upper()}</text>')
lx, ly = X(LOW.mins), Y(LOW.hwp)
svg.append(f'<circle cx="{lx}" cy="{ly}" r="5" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
# numbered swings, nudged apart
placed = []
for k, (_, r) in enumerate(swings.iterrows(), 1):
    x, y = X(r.mins), Y(r.hwp)
    free = lambda a, b: PADT + 8 <= b <= H_ - PADB - 8 and not any(abs(a - px) < 22 and abs(b - py) < 22 for px, py in placed)
    y0, sgn = min(max(y, PADT + 10), H_ - PADB - 10), 1 if r.hwp > .5 else -1
    y = next((y0 + d * sgn for d in (0, 22, -22, 44, -44, 66, -66, 88, -88) if free(x, y0 + d * sgn)), y0)
    placed.append((x, y))
    if abs(y - Y(r.hwp)) > 1: svg.append(f'<line x1="{x}" x2="{x}" y1="{Y(r.hwp)}" y2="{y}" stroke="{INK}" stroke-width="1.2"/><circle cx="{x}" cy="{Y(r.hwp)}" r="2.5" fill="{INK}"/>')
    svg.append(f'<circle cx="{x}" cy="{y}" r="10" fill="{INK}"/><text x="{x}" y="{y+4}" text-anchor="middle" class="num">{k}</text>')
# the low-point label goes where it covers the fewest swing markers and the least of the line
def _low_label():
    txt = f"{NICK[WIN]} low: {pct(low_w)}"; w = 7.6 * len(txt); best = None
    curve = [(X(m), Y(v)) for m, v in zip(CH.mins, CH.hwp)]
    for i, (dx, dy) in enumerate(((-8, 0), (8, 0), (-8, -1), (8, -1), (-8, 1), (8, 1), (-8, 2), (8, 2), (-8, -2), (8, -2))):
        x0 = lx + dx - (w if dx < 0 else 0); base = ly + {0: 4, -1: -14, 1: 22, 2: 52, -2: -44}[dy]
        x1, y0, y1 = x0 + w, base - 12, base + 3
        if x0 < PADL + 2 or x1 > W_ - PADR or y0 < PADT or y1 > H_ - PADB: continue
        hits = sum(x0 - 12 < px < x1 + 12 and y0 - 11 < py < y1 + 11 for px, py in placed)
        over = sum(x0 < px < x1 and y0 < py < y1 for px, py in curve)
        key = (hits, over, i)
        if best is None or key < best[0]: best = (key, lx + dx, base, "end" if dx < 0 else "start")
    _, x, y, anchor = best or (None, lx - 8, ly - 14, "end")
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="lowl" fill="{ACCENT}">{txt}</text>'
svg.append(_low_label())
svg.append("</svg>")
CHART = "".join(svg)

def _ck(c): c = str(c); return c if ":" in c else f"0:{int(float(c)):02d}"
def _pl(p): return f"Q{p}" if p <= 4 else f"OT{p-4 if p > 5 else ''}"
def clock(r): return f"{_pl(r.period)} {_ck(r.clock)}"
def short(t):
    """A play in full, never cut off: the assist and filler words go first, then the line wraps."""
    t = re.sub(r"\s+", " ", str(t)).replace(" 's ", "'s ").strip()
    if len(t) > 36: t = re.sub(r"\s*\([^)]* assists?\)", "", t)
    t = t.replace("three point jumper", "three").replace("three point ", "three ").replace("jump shot", "jumper")
    return t.replace("-foot", "\u2011foot")   # keeps "24-foot" on one line
swing_rows = []
for k, (_, r) in enumerate(swings.iterrows(), 1):
    before = r.hwp - r.dwp
    wb, wa = (before, r.hwp) if WIN == H else (1 - before, 1 - r.hwp)
    up = wa > wb
    swing_rows.append(f'<div class="sw"><span class="n">{k}</span><div class="st"><b>{clock(r)}</b> {short(r.text)}</div>'
                      f'<div class="sv">{pct(wb)} → <b style="color:{COL[WIN] if up else COL[LOSE]}">{pct(wa)}</b></div></div>')

# ---------------------------------------------------------------- scoring runs
runs, cur, pts_, st_ = [], None, 0, None
for r in P[P.scoring == True].itertuples():
    if r.team == cur: pts_ += int(r.value)
    else:
        if cur: runs.append((pts_, cur, st_, prev))
        cur, pts_, st_ = r.team, int(r.value), r
    prev = r
if cur: runs.append((pts_, cur, st_, prev))
runs = sorted(runs, key=lambda x: -x[0])[:3]
def _sc(r, t): return (r.home_score, r.away_score) if t == H else (r.away_score, r.home_score)
def run_row(n, t, a, b):
    m0, o0 = _sc(a, t); m0 -= int(a.value); m1, _ = _sc(b, t); o = A if t == H else H
    sc = lambda m: f'<b style="color:{COL[t]}">{m}</b>–<b style="color:{COL[o]}">{o0}</b>'
    return (f'<div class="rw"><span class="rn" style="background:{COL[t]}">{n}–0</span><div><b style="color:{COL[t]}">{NICK[t]}</b> · '
            f'{clock(a)}–{_ck(b.clock) if b.period == a.period else clock(b)}</div><div class="rs">{sc(m0)} → {sc(m1)}</div></div>')
run_rows = "".join(run_row(*x) for x in runs)

# ---------------------------------------------------------------- where it was won: more shots vs better shots
SHG, TRIES_OK = M.box_shots(GID)      # tries as the box score counts them, so the rows add up to the SHOTS column
made_of = lambda t, made, tried: f"{made} of {tried}" if TRIES_OK[t] else f"{made}"      # the two still disagree: makes only
FG = {t: tw.loc[t, "fgm"] / tw.loc[t, "fga"] for t in (H, A)}      # the box score's field-goal percentage
CHN = {t: tw.loc[t, "fga"] + 0.44 * tw.loc[t, "fta"] for t in (H, A)}      # scoring chances: shots plus trips to the line
PPC = {t: SC[t] / CHN[t] for t in (H, A)}
more = max((H, A), key=lambda t: CHN[t]); better = max((H, A), key=lambda t: PPC[t])
if abs(PPC[H] - PPC[A]) < .015: where_head = f"{NICK[more]} got more chances. Both teams scored at the same rate."
elif more == better: where_head = f"{NICK[more]} got more chances and made more of them count."
elif more == WIN: where_head = "More chances beat better shooting."
else: where_head = "Better shooting beat more chances."
def dots(t):
    s_ = SHG[SHG.team == t].sort_values(["is3", "made"], ascending=[True, False]); c = COL[t]
    per, r_, gap = 43, 4.6, 12.1; out = []
    for i, z in enumerate(s_.itertuples()):
        x, y = 7 + (i % per) * gap, 7 + (i // per) * gap
        if z.is3:
            out.append(f'<rect x="{x-r_:.1f}" y="{y-r_:.1f}" width="{2*r_:.1f}" height="{2*r_:.1f}" fill="{c if z.made else PAPER}" stroke="{c}" stroke-width="1.6"/>')
        else:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r_}" fill="{c if z.made else PAPER}" stroke="{c}" stroke-width="1.6"/>')
    rows = (len(s_) - 1) // per + 1
    return f'<svg width="{per*gap+2:.0f}" height="{rows*gap+2:.0f}">{"".join(out)}</svg>'
# shot sequence: every try in order, quarter by quarter (circle = 2, square = 3, small diamond = free throw; filled = made)
SEQ = M.plays(); SEQ = SEQ[(SEQ.game_id == GID) & ((SEQ.shooting == True) & (SEQ.pts_att >= 1))].copy()
SEQ["mins"] = [M.elapsed(a, M.secs_left(a, b)) for a, b in zip(SEQ.period, SEQ.clock)]
SEQ["kind"] = np.where(SEQ.pts_att == 3, 3, np.where(SEQ.pts_att == 2, 2, 1)); SEQ["made"] = SEQ.scoring.astype(bool)
def cold(t):
    """Longest run of straight missed field goals (free throws don't break or extend it)."""
    best, cur, start, out = 0, 0, None, None
    for r in SEQ[(SEQ.team == t) & (SEQ.kind > 1)].itertuples():
        if r.made: cur = 0; continue
        if cur == 0: start = r
        cur += 1
        if cur > best: best, out = cur, (start, r)
    return best, out
COLD = {t: cold(t) for t in (H, A)}
# the floor as a heatmap: where each team's points came from
COURT_W, COURT_H = 1104, 208
HREF = 14.0      # smoothed points per spot that print as full color; fixed, so every recap reads on the same scale
halo = f"paint-order:stroke;stroke:{PAPER};stroke-width:5px;stroke-linejoin:round"
T = lambda x, y, s, px, c=INK, a="middle", w=800, ex="": f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{a}" style="font:{w} {px}px Inter;{ex}" fill="{c}">{s}</text>'
def spot(S):
    """Which part of the floor each try came from."""
    ang = np.degrees(np.arctan2(S.x - 25, S.y.clip(lower=.1)))
    no_xy = pd.to_numeric(S.x, errors="coerce").isna()   # a made-up spot would be wrong, so a three without one gets its own row
    return np.select([~S.is3 & (S.dist < 4), ~S.is3, no_xy, (S.corner == True) & (S.x < 25), S.corner == True, ang < -22, ang > 22],
                     ["rim", "two", "unk", "cl", "cr", "wl", "wr"], "top")
def heat(S, c, side_):
    """Points scored per square foot, smoothed, in the team's color: the deeper the color, the more points came from there."""
    mk_ = S[S.made & (S.y <= 44)]; res = 4; gx = (np.arange(47 * res) + .5) / res; gy = (np.arange(50 * res) + .5) / res
    d = np.zeros((len(gy), len(gx))); bw = 2.3
    for r in mk_.itertuples():
        d += r.pts_att * np.exp(-((gx - (r.y + 5.25)) ** 2)[None] / (2 * bw ** 2)) * np.exp(-((gy - r.x) ** 2)[:, None] / (2 * bw ** 2))
    v = np.clip(d / HREF, 0, 1) ** .62
    rgb = np.array([int(c[i:i+2], 16) for i in (1, 3, 5)], float); deep = rgb * .62
    t_ = np.clip((v - .7) / .3, 0, 1)[..., None]; col = rgb * (1 - t_) + deep * t_
    im = np.dstack([col, 255 * np.clip(v * 1.08, 0, .95)]).astype("uint8")
    if side_ == -1: im = im[::-1, ::-1]
    b = io.BytesIO(); Image.fromarray(im, "RGBA").save(b, "PNG"); return base64.b64encode(b.getvalue()).decode()
def court():
    """The floor as a heatmap: where each team's points came from, one team per end, points printed at each spot."""
    h = COURT_H - 6; k = (h - 4) / 50; cw = 94 * k; cx0 = (COURT_W - cw) / 2; out = []; hoop = 5.25
    for t, sd in ((WIN, 1), (LOSE, -1)):
        px = (lambda f: cx0 + f * k) if sd == 1 else (lambda f: cx0 + cw - f * k); py = (lambda f: 2 + f * k) if sd == 1 else (lambda f: 2 + (50 - f) * k)
        c = COL[t]; S = SHG[SHG.team == t].copy(); S["spot"] = spot(S); Z = {z: S[S.spot == z] for z in ("rim", "two", "cl", "cr", "wl", "wr", "top", "unk")}
        P_ = {z: int((v.made * v.pts_att).sum()) for z, v in Z.items()}; ft = int(pb[pb.team == t].ftm.sum()); fta = int(pb[pb.team == t].fta.sum())
        out.append(f'<image href="data:image/png;base64,{heat(S, c, sd)}" x="{min(px(0), px(47)):.1f}" y="2" width="{47*k:.1f}" height="{50*k:.1f}" preserveAspectRatio="none"/>')
        xa = hoop + math.sqrt(23.75**2 - 22**2); r3 = 23.75 * k; ln = f'fill="none" stroke="{INK}" stroke-opacity=".6" stroke-width="1.4"'
        out.append(f'<path d="M{px(0):.1f},{py(3):.1f}L{px(xa):.1f},{py(3):.1f}A{r3:.1f},{r3:.1f} 0 0 1 {px(xa):.1f},{py(47):.1f}L{px(0):.1f},{py(47):.1f}" {ln}/>')
        out.append(f'<rect x="{min(px(0), px(19)):.1f}" y="{min(py(17), py(33)):.1f}" width="{19*k:.1f}" height="{16*k:.1f}" {ln}/><path d="M{px(19):.1f},{py(19):.1f}A{6*k:.1f},{6*k:.1f} 0 0 1 {px(19):.1f},{py(31):.1f}" {ln}/>')
        for z, (a, b) in {"rim": (hoop, 25), "two": (15, 25), "cl": (7, 1.9), "cr": (7, 48.1), "wl": (27.5, 9.5), "wr": (27.5, 40.5), "top": (34, 25)}.items():
            if P_[z]: out.append(T(px(a), min(max(py(b) + 7, 17), h - 3), P_[z], 18 if z in ("cl", "cr") else 21, INK, ex=halo))
        w = cx0 - 22; xl = 0 if sd == 1 else COURT_W - w; yy = 18; j = lambda *z: pd.concat([Z[q] for q in z])
        out.append(T(xl, yy, NICK[t], 19, c, "start") + T(xl + w - 46, yy, "MADE", 11, MUTED, "end") + T(xl + w, yy, "PTS", 11, MUTED, "end")); no_spot = (spot(SHG) == "unk").any(); lh = (h - 26) / (6 + no_spot)   # both sides get the row, so they line up
        tot = 0
        for lab, z in (("At the rim", j("rim")), ("Other twos", j("two")), ("Corner threes", j("cl", "cr")), ("Wing threes", j("wl", "wr")), ("Top threes", j("top")), *([("Threes, spot not listed", j("unk"))] if no_spot else []), ("Free throws", None)):
            md, v = (f"{ft} of {fta}", ft) if z is None else (made_of(t, int(z.made.sum()), len(z)), int((z.made * z.pts_att).sum())); tot += v
            out.append(f'<line x1="{xl:.1f}" x2="{xl+w:.1f}" y1="{yy+8:.1f}" y2="{yy+8:.1f}" stroke="{INK}" stroke-opacity=".2"/>'); yy += lh
            out.append(T(xl, yy, lab, 14.5, INK, "start", 600) + T(xl + w - 46, yy, md, 14.5, INK, "end", 600) + T(xl + w, yy, v, 19, c, "end"))
        assert tot == SC[t], (t, tot, SC[t])
    out.append(f'<rect x="{cx0:.1f}" y="2" width="{cw:.1f}" height="{50*k:.1f}" fill="none" stroke="{INK}" stroke-width="2"/><line x1="{COURT_W/2}" x2="{COURT_W/2}" y1="2" y2="{2+50*k:.1f}" stroke="{INK}" stroke-width="2"/><circle cx="{COURT_W/2}" cy="{2+25*k:.1f}" r="{6*k:.1f}" fill="none" stroke="{INK}" stroke-opacity=".6" stroke-width="1.4"/>')
    return f'<svg width="{COURT_W}" height="{COURT_H}" viewBox="0 0 {COURT_W} {COURT_H}" style="display:block;margin-top:6px">{"".join(out)}</svg>'

def side(t):
    n3 = int(tw.loc[t, "tpa"]); m = int(tw.loc[t, "fgm"])
    return (f'<div class="sd"><div class="sdh"><b style="color:{COL[t]}">{NICK[t]}</b><span>{int(tw.loc[t,"fga"])} shots · made {m} · '
            f'{int(tw.loc[t,"fta"])} free throws · <b>{PPC[t]:.2f}</b> pts per chance</span></div>{dots(t)}</div>')
def zone(t, cond):
    z = SHG[(SHG.team == t) & cond(SHG)]; return made_of(t, int(z.made.sum()), len(z))
ZONES = [("At the rim (0–3 ft)", lambda d: d.dist < 4), ("Paint and mid-range", lambda d: (d.dist >= 4) & ~d.is3), ("Threes", lambda d: d.is3)]
zone_html = ('<table class="zt"><tr><th></th>' + "".join(f'<th>{z[0].upper()}</th>' for z in ZONES) + "</tr>"
             + "".join(f'<tr><td style="color:{COL[t]}"><b>{NICK[t]}</b></td>' + "".join(f"<td>{zone(t, z[1])}</td>" for z in ZONES) + "</tr>" for t in (WIN, LOSE)) + "</table>")
dto, dorb = int(tw.loc[LOSE if more == WIN else WIN, "tov"] - tw.loc[more, "tov"]), int(tw.loc[more, "orb"] - tw.loc[LOSE if more == WIN else WIN, "orb"])
oth = A if more == H else H
TGc = TG.assign(ch=TG.fga + 0.44 * TG.fta)
dch = TGc.merge(TGc[["game_id", "team", "ch"]], on="game_id").query("team_x != team_y")
gap_ch = CHN[more] - CHN[oth]; p_gap = float(((dch.ch_x - dch.ch_y).abs() >= gap_ch).mean())
why = []
if dto > 0: why.append(f"{dto} fewer turnover{'s' if dto != 1 else ''} ({int(tw.loc[more,'tov'])} to {int(tw.loc[oth,'tov'])})")
if dorb > 0: why.append(f"{dorb} more offensive rebound{'s' if dorb != 1 else ''} ({int(tw.loc[more,'orb'])} to {int(tw.loc[oth,'orb'])})")
where_note = (f"<b>{NICK[more]} had {gap_ch:.0f} more scoring chance{'s' if round(gap_ch) != 1 else ''}</b>" + (f" from {' and '.join(why)}" if why else "") +
              f", a bigger edge than in {100*(1-p_gap):.0f}% of games. "
              + (f"<b>{NICK[better]} scored {PPC[better]-PPC[more if better != more else oth]:.2f} more per chance.</b>" if better != more else ""))

# ---------------------------------------------------------------- deserve-to-win: expected points from the shots each team took
EXP = M.expected_points(GID)          # FG% and expected FG%; the points come from the possession replay
for _t, _v in M.replay_points(GID).items(): EXP[_t]["xpts"] = _v
xm = EXP[WIN]["xpts"] - EXP[LOSE]["xpts"]; act_w = SC[WIN] - SC[LOSE]
x_lead = WIN if xm >= 0 else LOSE
verdict = STORY.get("verdict", (f"On the shots they took, {NICK[x_lead]} by {abs(xm):.0f}." if round(abs(xm)) >= 1 else "On the shots they took, a coin flip."))
fpm_w = xm; fpm_lead = x_lead
def xrow(t):
    e = EXP[t]; mk_ = e["shot_pts"] - e["shot_x"]; ftl = e["ftm"] - e["ft_x"]
    return (f'<tr><td style="color:{COL[t]}"><b>{NICK[t]}</b></td><td>{100*e["xfg"]:.0f}%</td><td>{100*FG[t]:.0f}%</td>'
            f'<td>{sg(mk_)}</td><td>{sg(ftl)}</td><td><b>{e["xpts"]:.1f}</b></td><td><b>{SC[t]}</b></td></tr>')
def board():
    def one(label, a_, b_, fill):
        hi_ = WIN if a_ >= b_ else LOSE
        return (f'<div class="bd"><div class="bl">{label}</div><div class="bs"><span style="color:{COL[WIN]}">{WIN} <b>{a_}</b></span>'
                f'<span style="color:{COL[LOSE]}">{LOSE} <b>{b_}</b></span></div></div>')
    return (one("FINAL SCORE", SC[WIN], SC[LOSE], True) +
            one("EXPECTED FROM SHOTS TAKEN", f"{EXP[WIN]['xpts']:.1f}", f"{EXP[LOSE]['xpts']:.1f}", False))
LUCK = M.replay_luck()
luck_g = act_w - xm
p_luck = float((LUCK.luck.abs() >= abs(luck_g)).mean())
margins = (M.GAMES.home_score - M.GAMES.away_score).values
flips = float((np.sign(margins - LUCK.luck.values) != np.sign(margins)).mean())
RM, RPROB, DTW = M.replay_margin(GID, WIN)      # the same shots replayed at average shooting: every final margin and its chance
DTW_T = WIN if DTW >= .5 else LOSE
DTW5 = int(5 * round(20 * max(DTW, 1 - DTW)))      # to the nearest 5: the replay ignores who shot and how open the shot was
def dtw_line():
    """Percentage and what it means. Even games name no team, and the season's first week (shaky make rates) shows the margin."""
    exp = f"Expected: {NICK[x_lead]} by {abs(xm):.0f}" if round(abs(xm)) >= 1 else "Expected: even"; end = f"{exp} · Final: {NICK[WIN]} by {act_w}"
    nm = f'<b style="color:{COL[DTW_T]}">{NICK[DTW_T]}</b>'
    if len(M.GAMES) < 50: return "", f"Percentages start once 50 games are in.<br>{end}"
    if DTW5 == 50: return f'<b style="color:{INK}">Even</b>', f"A toss-up if both teams shot at average rates<br>Expected: even · Final: {NICK[WIN]} by {act_w}"
    return f'<b style="color:{COL[DTW_T]}">{min(95, DTW5)}%{"+" if DTW5 > 95 else ""}</b>', f"{nm}, if both teams shot at average rates<br>{end}"
def replay_curve(w=476, h=142):
    """How the final margin spreads out when the same shots are replayed: the winner's side on the left, the real final marked."""
    lim = 45; X_ = lambda v: w / 2 - (w / 2 - 6) * v / lim; base = h - 20
    sm = np.convolve(RPROB, np.exp(-.5 * (np.arange(-6, 7) / 2.0) ** 2), "same"); top_ = sm.max(); Y_ = lambda q: base - (base - 30) * q / top_
    pt = [(X_(m), Y_(q), m) for m, q in zip(RM, sm) if -lim <= m <= lim]; out = []
    for t, f in ((WIN, lambda m: m >= 0), (LOSE, lambda m: m <= 0)):
        z = [(x, y) for x, y, m in pt if f(m)]
        out.append(f'<polygon points="{z[0][0]:.1f},{base} {" ".join(f"{x:.1f},{y:.1f}" for x, y in z)} {z[-1][0]:.1f},{base}" fill="{COL[t]}" fill-opacity=".3"/>')
    out.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pt)}" fill="none" stroke="{INK}" stroke-width="1.6"/><line x1="0" x2="{w}" y1="{base}" y2="{base}" stroke="{INK}" stroke-opacity=".5"/>')
    out.append(f'<line x1="{w/2}" x2="{w/2}" y1="{Y_(sm[list(RM).index(0)]):.1f}" y2="{base}" stroke="{INK}" stroke-opacity=".4"/>')
    for v in (40, 20, 0, -20, -40): out.append(f'<text x="{X_(v):.1f}" y="{h-5}" text-anchor="middle" class="ax">{abs(v) or "EVEN"}</text>')
    out.append(f'<text x="0" y="12" class="side" fill="{COL[WIN]}">◀ {NICK[WIN].upper()} BY</text><text x="{w}" y="12" text-anchor="end" class="side" fill="{COL[LOSE]}">{NICK[LOSE].upper()} BY ▶</text>')
    x = X_(min(act_w, lim)); y = float(np.interp(min(act_w, lim), [m for *_, m in pt], [b for _, b, _ in pt]))
    ht = lambda lo, hi: min(b for a, b, _ in pt if lo <= a <= hi)      # the curve's highest point under a label there
    near = x > 100 and (x + 100 > w - 6 or ht(x - 95, x - 8) >= ht(x + 8, x + 95))      # the label goes on the side where the curve is lower
    side = lambda t: 11 * (len(NICK[t]) + 5)      # room the "◀ RAPTORS BY" and "PELICANS BY ▶" labels take in the top corners
    ly = lambda n: min(y - 6, (ht(x - 105, x - 8) if n else ht(x + 8, x + 105)) - 7)      # above the curve wherever the label sits
    if near and ly(True) < 36 and x - 105 < side(WIN): near = False      # never on top of the corner label (TOR 108, NO 95, Dec 28)
    elif not near and ly(False) < 36 and x + 105 > w - side(LOSE): near = True
    out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y-10:.1f}" y2="{base}" stroke="{ACCENT}" stroke-width="3"/><circle cx="{x:.1f}" cy="{y-10:.1f}" r="4.5" fill="{ACCENT}"/>')
    out.append(f'<text x="{x + (-9 if near else 9):.1f}" y="{ly(near):.1f}" text-anchor="{"end" if near else "start"}" class="lowl" fill="{ACCENT}">Final: by {act_w}</text>')
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block">{"".join(out)}</svg>'

# ---------------------------------------------------------------- the rotation: who played when, starters one by one, bench as a group
ST = M.stints(GID, pre_m)
pb["line"] = pb.apply(lambda r: f"{int(r.PTS)} pts · {int(r.REB)} reb · {int(r.AST)} ast" + (f" · {int(r.TO)} TO" if r.TO >= 3 else ""), axis=1)
pm = dict(zip(pb.player_id, pd.to_numeric(pb["+/-"], errors="coerce").fillna(0)))
GEND = M.elapsed(int(P.period.max()), 0)
TW_, TH_ = 196, 24
tx = lambda m: TW_ * m / GEND
def timeline(rows, bench=False, c=INK):
    out = [f'<line x1="{tx(q):.1f}" x2="{tx(q):.1f}" y1="0" y2="{TH_}" stroke="{INK}" stroke-opacity=".25"/>' for q in (12, 24, 36)]
    out.append(f'<rect x="0" y="{TH_/2-1}" width="{TW_}" height="2" fill="{INK}" fill-opacity=".12"/>')
    if not bench:
        for r in rows.itertuples():
            won = r.pf - r.pa
            out.append(f'<rect x="{tx(r.on):.1f}" y="3" width="{max(1, tx(r.off) - tx(r.on)):.1f}" height="{TH_-6}" fill="{c}" fill-opacity="{1 if won > 0 else .3 if won < 0 else .6}"/>')
    else:   # how many bench players were on the floor, minute by minute (0 to 5)
        grid = np.linspace(0, GEND, 241); n = np.array([((rows.on <= m) & (rows.off > m)).sum() for m in grid])
        pts_ = " ".join(f"{tx(m):.1f},{TH_ - 2 - (TH_ - 4) * k / 5:.1f}" for m, k in zip(grid, n))
        out.append(f'<polygon points="0,{TH_-2} {pts_} {TW_},{TH_-2}" fill="{c}" fill-opacity=".55"/>')
    return f'<svg width="{TW_}" height="{TH_}" viewBox="0 0 {TW_} {TH_}">{"".join(out)}</svg>'
def fit_name(n):
    """Full name when it fits one line, else the first initial ("N. Alexander-Walker")."""
    n = n if len(n) <= 18 else f"{n[0]}. {n.split(' ', 1)[1]}"
    return n if len(n) <= 18 else f'<span style="font-size:14.5px;font-weight:700;color:inherit">{n}</span>'
def rotation(t):
    c = COL[t]; st = ST[ST.team == t]; me = pb[pb.team == t]
    starters = me[me.starter == True].assign(mins=lambda d: pd.to_numeric(d.MIN, errors="coerce")).sort_values("mins", ascending=False)
    bench = me[(me.starter != True)]
    rows = []
    for _, r in starters.iterrows():
        rows.append(f'<tr><td class="pn" style="color:{c}">{fit_name(r["name"])}</td><td class="mn">{int(r.mins)}</td><td class="mn">{int(r.PTS)}</td>'
                    f'<td>{timeline(st[st.player_id == r.player_id], c=c)}</td><td class="wv">{sg(pm.get(r.player_id, 0),0)}</td>'
                    f'<td class="wv" style="color:{c}">{sg(100*r.wpa,0)}%</td></tr>')
    bmins = pd.to_numeric(bench.MIN, errors="coerce").fillna(0)
    bst = st[~st.starter]
    lead_b = bench.sort_values("wpa", ascending=False).iloc[0] if len(bench) else None
    bpm = int(sum(pm.get(i, 0) for i in bench.player_id))   # box score, like the starters, so the column adds up to five times the margin
    who = f'({len(bench)})'
    rows.append(f'<tr class="bn"><td class="pn" style="color:{c}">Bench <span>{who}</span></td><td class="mn">{int(bmins.sum())}</td><td class="mn">{int(bench.PTS.sum())}</td>'
                f'<td>{timeline(bst, bench=True, c=c)}</td><td class="wv">{sg(bpm,0)}</td><td class="wv" style="color:{c}">{sg(100*bench.wpa.sum(),0)}%</td></tr>')
    share = starters.mins.sum() / 240
    q = (M.PB.assign(m=pd.to_numeric(M.PB.MIN, errors="coerce").fillna(0)).groupby(["game_id", "team"])
         .apply(lambda x: x[x.starter == True].m.sum() / max(1, x.m.sum())))
    return (f'<table class="rt"><colgroup><col style="width:164px"><col style="width:36px"><col style="width:36px"><col style="width:204px"><col style="width:40px"><col></colgroup><tr><th style="color:{c}">{NICK[t].upper()}</th><th>MIN</th><th>PTS</th>'
            f'<th class="tl"><span>1ST</span><span>2ND</span><span>3RD</span><span>4TH</span></th><th>+/−</th><th>WPA</th></tr>{"".join(rows)}</table>'), share, float((q < share).mean())
ROT_W, SH_W, Q_W = rotation(WIN); ROT_L, SH_L, Q_L = rotation(LOSE)
best = pb.sort_values("wpa", ascending=False).iloc[0]
gsl = pb.sort_values("gs", ascending=False).iloc[0]
worst = pb.sort_values("wpa").iloc[0]
twist = ""
if gsl["name"] != best["name"]:
    twist = (f'<b>The fine print:</b> {gsl["name"]} had the best Game Score ({gsl.gs:.1f}), '
             + (f'and the worst WPA ({sg(100*worst.wpa,0)}).' if worst["name"] == gsl["name"] else
                f'yet {best["name"]} moved the win chance most ({sg(100*best.wpa,0)} points).'))
ext_rot = (WIN, SH_W, Q_W) if abs(Q_W - .5) >= abs(Q_L - .5) else (LOSE, SH_L, Q_L)
rot_note = (f"{NICK[ext_rot[0]]}{chr(39) if NICK[ext_rot[0]].endswith('s') else chr(39) + 's'} starters played {100*ext_rot[1]:.0f}% of the minutes, "
            + (f"more than in {min(99, 100*ext_rot[2]):.0f}% of games." if ext_rot[2] >= .5 else f"less than in {min(99, 100*(1-ext_rot[2])):.0f}% of games."))

# ---------------------------------------------------------------- chips
to_rank, to_n = season_rank("tov", LOSE, tw.loc[LOSE, "tov"])
late_to = P[(P.period >= 4) & (P.t <= 90) & P.type.str.contains("Turnover", na=False) & (P.team == LOSE)]
late_by = late_to.p1.value_counts()
low_m = int(LOW.margin if WIN == H else -LOW.margin)          # winner's score margin at its low point
low_txt = (f"Down {-low_m}" if low_m < 0 else "Tied" if low_m == 0 else f"Up {low_m}") + f", {clock(LOW)}"   # e.g. "Down 2, Q1 11:41"
glass = WIN if ff["orbr"] >= 0 else LOSE                       # the team the offensive-rebound factor favored
glass_txt = (f"Worth {abs(ff['orbr']):.1f} points to the {NICK[glass]}" if round(abs(ff["orbr"]), 1) >= 0.1
             else "Even on the offensive glass")
chips = [(pct(low_w), "WINNER'S LOW POINT", f"{low_txt}. {RR['n_low']} of {RR['n']} winners got this low"),
         (f"{int(tw.loc[WIN,'orb'])}–{int(tw.loc[LOSE,'orb'])}", "OFFENSIVE REBOUNDS", glass_txt),
         (f"{int(tw.loc[LOSE,'tov'])}", f"{NICK[LOSE].upper()} TURNOVERS", f"Their {'most' if to_rank == 1 else str(to_rank) + ('nd' if to_rank == 2 else 'rd' if to_rank == 3 else 'th') + ' most'} in {to_n} games{f"; {len(late_to)} in the last 90 seconds" if len(late_to) else ""}"),
         (f"+{abs(fpm_w):.1f}", "FINE PRINT MARGIN", f"{NICK[fpm_lead]}, from the shots both teams took")]   # leader's margin, always +
chip_html = "".join(f'<div class="chip"><div class="cv" style="color:{ACCENT if i in (0, 3) else INK}">{v}</div><div><div class="ck">{k}</div><div class="cs">{s}</div></div></div>' for i, (v, k, s) in enumerate(chips))

lines_h, lines_a = g.home_lines.split("|"), g.away_lines.split("|")
qh = "".join(f"<th>{i+1 if i < 4 else 'OT'}</th>" for i in range(len(lines_h)))
lsc = (f'<table class="ls"><tr><th></th>{qh}<th>T</th></tr>'
       + "".join(f'<tr><td style="color:{COL[t]}">{t}</td>' + "".join(f"<td>{x}</td>" for x in L) + f'<td class="t">{SC[t]}</td></tr>'
                 for t, L in sorted(((A, lines_a), (H, lines_h)), key=lambda x: x[0] != WIN)) + "</table>")
sys.path.append(str(ROOT.parent / "social")); import claims
def _counted(t):   # wins and losses in our own season table, this game included
    x = M.GAMES[(M.GAMES.date_et <= DATE) & ((M.GAMES.home == t) | (M.GAMES.away == t))]
    w = int(((x.home_score > x.away_score) == (x.home == t)).sum()); return f"{w}-{len(x) - w}"
REC = {H: claims.fuller_record(g.home_record, _counted(H)), A: claims.fuller_record(g.away_record, _counted(A))}
def odds(t):
    # whole percents (Model Reviewer, Dec 12 2026: a pregame chance is not known to a tenth of a point); the odds and
    # the moneyline are worked from the rounded percent so the three agree
    p = min(99, max(1, round(100 * (pre_h if t == H else 1 - pre_h)))) / 100
    r_ = (1 - p) / p                     # odds against
    f = lambda x: f"{x:.1f}".rstrip("0").rstrip(".")
    frac = f"{f(r_)}:1" if r_ >= 1 else f"1:{f(1 / r_)}"
    ml = f"+{100 * r_:.0f}" if r_ >= 1 else f"−{100 / r_:.0f}"
    return f'<b style="color:{COL[t]}">{NICK[t]}</b> {100 * p:.0f}% ({frac}, {ml})'
when = pd.Timestamp(DATE).strftime("%A, %B %-d, %Y")
kicker = STORY.get("kicker", f"{NICK[WIN]} win").upper()
_gf = ROOT / "data" / f"gotn_{DATE}.json"
_gd = json.loads(_gf.read_text()) if _gf.exists() else {}
_nm = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH", "PHO": "PHX", "BRK": "BKN"}
GOTN = {_nm.get(_gd.get("away"), _gd.get("away")), _nm.get(_gd.get("home"), _gd.get("home"))} == {H, A}
CUP = cup.neutral(DATE, H, A)
if CUP: kicker = f'<span style="background:{ACCENT};color:{PAPER};padding:2px 8px;margin-right:10px">NBA CUP FINAL</span>{kicker}'
elif GOTN: kicker = f'<span style="background:{ACCENT};color:{PAPER};padding:2px 8px;margin-right:10px">GAME OF THE NIGHT</span>{kicker}'

deck = STORY.get("deck", "")
head = f'<span style="color:{COL[WIN]}"><i>{team_logo_em("nba", ESPN_ABBR.get(WIN, WIN))}{NICK[WIN]} {SC[WIN]}</i></span>, <span style="color:{COL[LOSE]}">{team_logo_em("nba", ESPN_ABBR.get(LOSE, LOSE))}{NICK[LOSE]} {SC[LOSE]}</span>'

rot_head = f' <span class="rh2">{rot_note}</span>'
luck_txt = f"bigger than in {min(99, 100*(1-p_luck)):.0f}% of games" if p_luck < .5 else f"smaller than in {min(99, 100*p_luck):.0f}% of games"
SWING = (f"<b>{abs(luck_g):.0f}-point</b> shooting swing to the {NICK[WIN] if luck_g > 0 else NICK[LOSE]}, {luck_txt}" if round(abs(luck_g)) else
         "<b>No shooting swing:</b> the final margin matches the expected one")
def edge_table():
    """The two teams' scoring chances side by side, the better number in heavy type."""
    cols = [("SHOTS", "fga", 1), ("FREE THROWS", "fta", 1), ("OFF. REBOUNDS", "orb", 1), ("TURNOVERS", "tov", -1)]
    v = {t: [int(tw.loc[t, c]) for _, c, _ in cols] + [PPC[t]] for t in (WIN, LOSE)}; sign = [k for *_, k in cols] + [1]
    cell = lambda t, o, i: f'<td class="{"up" if sign[i] * (v[t][i] - v[o][i]) > 0 else ""}">{v[t][i] if i < 4 else f"{v[t][i]:.2f}"}</td>'
    return ('<table class="ex"><tr><th></th>' + "".join(f"<th>{c[0]}</th>" for c in cols) + "<th>PTS PER CHANCE</th></tr>" + "".join(
        f'<tr><td style="color:{COL[t]}">{NICK[t]}</td>' + "".join(cell(t, o, i) for i in range(5)) + "</tr>" for t, o in ((WIN, LOSE), (LOSE, WIN))) + "</table>")
def exrow(t):
    e = EXP[t]; o = LOSE if t == WIN else WIN; up = lambda a, b: "up" if a > b else ""
    return (f'<tr><td style="color:{COL[t]}">{NICK[t]}</td><td class="{up(e["xpts"], EXP[o]["xpts"])}">{e["xpts"]:.0f}</td><td class="{up(SC[t], SC[o])}">{SC[t]}</td>'
            f'<td>{100*FG[t]:.0f}%</td><td>{100*e["xfg"]:.0f}%</td></tr>')

html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1200px;height:1500px;background:{PAPER};color:{INK};font-family:Inter,sans-serif;padding:20px 48px 0;position:relative;font-variant-numeric:tabular-nums}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-end;margin-top:14px}}
.kick{{font-weight:800;letter-spacing:.14em;font-size:14px;color:{ACCENT};margin-bottom:6px}}
h1 *,.potg .nm{{font-style:normal!important}}
h1{{font-family:Inter,sans-serif;font-weight:800;font-size:50px;letter-spacing:-.03em;line-height:1}}
.sub{{font-size:15px;margin-top:8px}} .sub b{{font-weight:700}}
.ls{{border-collapse:collapse;font-size:18px;line-height:1.25;margin-left:auto}} .ls th{{font-size:11px;font-weight:700;padding:0 8px}} .ls td{{padding:0 8px;text-align:center}} .hbox{{display:flex;flex-direction:column;justify-content:space-between;align-self:stretch}}
.ls td:first-child{{font-weight:800;text-align:left;padding-left:0}} .ls .t{{font-weight:800;border-left:1.5px solid {INK}}}
.rec{{font-size:19px;text-align:right;margin-top:6px;font-weight:700;letter-spacing:.02em}}
.dbl{{border-top:3px solid {INK};border-bottom:1px solid {INK};height:6px;margin:14px 0 12px}}
.deck{{font-family:Inter,sans-serif;font-size:18px;line-height:1.35}}
.chips{{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid {INK}40;border-bottom:1px solid {INK}40;margin-top:14px}}
.chip{{display:flex;gap:12px;align-items:center;padding:12px 14px;border-left:1px solid {INK}30}} .chip:first-child{{border-left:none;padding-left:4px}}
.cv{{font-family:Inter,sans-serif;font-weight:700;font-size:38px;white-space:nowrap}} .ck{{font-weight:800;font-size:12.5px;letter-spacing:.06em;white-space:nowrap}} .cs{{font-size:13px;line-height:1.3;margin-top:2px}}
.sec{{border-top:4px solid {INK};padding:9px 0 0;margin-top:14px}}
.sh{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:8px}} .sh h2{{font-weight:800;letter-spacing:.12em;font-size:14px}} .sh span{{font-size:12.5px}}
.two{{display:grid;grid-template-columns:600px 1fr;gap:28px}}
.rp{{display:grid;grid-template-columns:repeat(4,258px);justify-content:space-between}} .rr{{display:flex;justify-content:space-between;align-items:baseline;font-size:15px}} .rr b{{font-weight:800}} .rr span{{font-size:12.5px}} .rr em{{font-style:normal;font-weight:800;font-size:17px}} .rt_{{font-size:13.5px;line-height:1.3;margin:2px 0 4px}} .rp>div{{display:flex;flex-direction:column}}
.wh .ex td{{font-size:20px;padding:2px 0}} .wh .ex td:first-child{{font-size:17px}}
.big{{font-weight:800;font-size:29px;letter-spacing:-.03em;line-height:1.08;margin-bottom:7px}}
.wh{{display:grid;grid-template-columns:1fr 590px;gap:30px;align-items:center;margin:2px 0 8px}} .dw{{display:grid;grid-template-columns:1fr 372px 330px;gap:28px;align-items:center}}
.ex{{width:100%;border-collapse:collapse}} .ex th{{font-size:11.5px;font-weight:800;letter-spacing:.05em;text-align:right;padding:0 0 4px 6px;border-bottom:1.5px solid {INK}}} .ex td{{font-size:23px;font-weight:500;text-align:right;padding:4px 0;border-bottom:1px solid {INK}20}} .ex td:first-child{{text-align:left;font-weight:800;font-size:18px;white-space:nowrap}} .ex .up{{font-weight:800}}
.swh{{display:flex;justify-content:space-between;font-size:12.5px;padding:4px 0 3px;border-bottom:1.5px solid {INK}}} .swh b{{font-size:14px;font-weight:800}}
.dt{{display:flex;gap:14px;align-items:center;font-size:14.5px;line-height:1.4;margin-bottom:8px}} .dt>b{{font-size:50px;font-weight:800;letter-spacing:-.04em;line-height:1}} .lk1{{font-size:14px;margin-top:7px}} .lk1 b{{font-weight:800}}
.lk{{display:flex;gap:10px;align-items:baseline;font-size:13.5px;line-height:1.25}} .lk b{{font-size:27px;font-weight:800;letter-spacing:-.03em;white-space:nowrap}}
.sh h2 .rh2{{font-weight:600;letter-spacing:0;font-size:14px;margin-left:12px}} svg text.ax{{font:700 10.5px Inter;fill:{MUTED};letter-spacing:.06em}} svg text.side{{font:800 11px Inter;letter-spacing:.12em;paint-order:stroke;stroke:{PAPER};stroke-width:3px}}
svg text.num{{font:800 11px Inter;fill:{PAPER}}} svg text.lowl{{font:800 12px Inter;paint-order:stroke;stroke:{PAPER};stroke-width:4px}}
.sw{{display:grid;grid-template-columns:26px 1fr auto;gap:8px;align-items:center;padding:5px 0;border-bottom:1px solid {INK}25;font-size:14px;line-height:1.3}}
.sw .n{{width:22px;height:22px;border-radius:50%;background:{INK};color:{PAPER};font-weight:800;font-size:11.5px;display:flex;align-items:center;justify-content:center}}
.sw .sv{{white-space:nowrap;font-size:14px}} .rw{{display:grid;grid-template-columns:52px 1fr auto;gap:8px;align-items:center;padding:5px 0;border-bottom:1px solid {INK}25;font-size:13.5px;white-space:nowrap}} .fpbox{{margin-top:10px;border-left:4px solid {ACCENT};padding:4px 0 4px 12px;font-size:14px;line-height:1.4}} .rn{{color:{PAPER};font-weight:800;font-size:13px;padding:2px 6px;min-width:44px;text-align:center}} .pre{{font-size:13.5px;line-height:1.4;margin-top:10px}}
.ff{{padding:4px 0;border-bottom:1px solid {INK}20}} .fn{{font-weight:800;font-size:14px;display:flex;justify-content:space-between;align-items:baseline;white-space:nowrap}} .fn span{{font-weight:500;font-size:12.5px}}
.ft{{position:relative;height:18px;margin-top:5px}} .bar{{position:absolute;top:2px;height:14px}} .mid{{position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1.5px solid {INK}}}
.fv{{position:absolute;top:0;font-weight:800;font-size:13.5px;white-space:nowrap}}
.verdict{{font-family:Inter,sans-serif;font-weight:800;letter-spacing:-.02em;font-size:22px;line-height:1.2;margin:2px 0 10px}}
.fp{{width:100%;border-collapse:collapse;font-size:14.5px}} .fp th{{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-align:left;padding:4px 6px;border-bottom:1.5px solid {INK}}}
.fp td{{padding:6px 6px;border-bottom:1px solid {INK}20}} .fp2 td{{padding:4px 6px}}
.meter{{display:flex;height:34px;margin:12px 0 6px;font-weight:800;color:{PAPER};font-size:15px}} .meter div{{display:flex;align-items:center;padding:0 10px}}
.note{{font-size:15px;line-height:1.4}}
.rare{{margin-top:6px;border-top:1.5px solid {INK};padding-top:6px;flex:1;display:flex;flex-direction:column}} .rare .rg{{flex:1;margin-top:8px;margin-bottom:0}} .rare .rg>div{{align-content:center}} .two>.sec:first-child{{display:flex;flex-direction:column}} .rs{{font-size:14px;font-variant-numeric:tabular-nums;text-align:right}} .rg{{grid-template-columns:repeat(4,1fr)!important}}
.sd{{margin-top:6px}} .sqv{{font-size:12px;line-height:1.4;margin-bottom:2px;white-space:nowrap}} .wtx .note{{font-size:12.5px;line-height:1.35}} .sqh{{display:flex;justify-content:space-between;font-size:12.5px;margin:2px 0 6px}} svg text.ql2{{font:800 17px Inter;fill:{INK}}} svg text.qs{{font:800 17px Inter}} svg text.rl{{paint-order:stroke;stroke:#F4EFE6;stroke-width:4px;font:800 13px Inter}} svg text.pt_{{font:800 20px Inter}} .zt{{width:100%;border-collapse:collapse;margin-top:8px;font-size:14px}} .zt th{{font-size:11px;font-weight:800;letter-spacing:.06em;text-align:left;padding:3px 6px;border-bottom:1.5px solid {INK}}} .zt td{{padding:4px 6px;border-bottom:1px solid {INK}20}} .sdh{{display:flex;justify-content:space-between;align-items:baseline;font-size:12.5px;margin-bottom:3px}} .sdh b{{font-size:15px}}
.bds{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:2px 0 8px}} .bd{{border:1.5px solid {INK};padding:6px 10px}} .bl{{font-size:11px;font-weight:800;letter-spacing:.08em}}
.bs{{display:flex;justify-content:space-between;font-size:14px;font-weight:800}} .bs b{{font-family:Inter,sans-serif;font-size:22px;margin-left:6px}} .rh{{font-weight:800;font-size:12.5px;letter-spacing:.1em}} .rh span{{font-weight:500;letter-spacing:0;font-size:12px;margin-left:4px}}
.rg{{display:grid;grid-template-columns:1fr 1fr;gap:6px 16px;margin-top:6px}} .rg div{{display:grid;grid-template-columns:1fr auto;align-items:baseline;border-top:1px solid {INK}30;padding-top:3px}}
.rg b{{font-size:13px;font-weight:800}} .rg em{{font-style:normal;font-family:Inter,sans-serif;font-weight:700;font-size:18px;color:{ACCENT}}} .rg span{{grid-column:1/3;font-size:12px;line-height:1.25}}
.pt{{width:100%;border-collapse:collapse}} .pt th{{font-size:11.5px;font-weight:800;letter-spacing:.06em;text-align:left;padding:2px 6px 5px;border-bottom:1.5px solid {INK}}}
.pt td{{padding:6px 6px;border-bottom:1px solid {INK}20;vertical-align:middle}} .pn{{font-family:Inter,sans-serif;font-weight:700;font-size:18px;white-space:nowrap}} .pn span{{display:block;font-family:Inter;font-weight:500;font-size:12.5px;color:{INK}}}
.gs{{font-weight:700;font-size:16px;text-align:right;width:70px}} .wb{{width:150px}} .wv{{font-weight:800;font-size:16px;text-align:right;width:56px}}
.potg{{display:flex;justify-content:space-between;align-items:center;border-left:5px solid {COL[best.team]};padding:8px 14px;margin-top:12px;background:{INK}08}}
.potg .k{{font-size:12px;font-weight:800;letter-spacing:.1em;color:{ACCENT}}} .potg .nm{{font-family:Inter,sans-serif;font-style:italic;font-weight:700;font-size:26px;color:{COL[best.team]}}}
.potg .v{{font-weight:800;font-size:28px;color:{COL[best.team]};text-align:right;line-height:1}} .potg .v small{{display:block;font-size:11px;letter-spacing:.08em;color:{INK}}}
.ffr{{padding:4px 0 3px;border-bottom:1px solid {INK}20}} .fq{{font-size:12.5px;margin-top:1px}} svg text.sl{{font:800 11.5px Inter}} svg text.nl{{font:800 13px Inter;fill:{INK}}} svg text.axl{{font:800 10.5px Inter;letter-spacing:.08em}}
.rt{{width:100%;border-collapse:collapse;table-layout:fixed}} .rt td{{padding-top:2px!important;padding-bottom:2px!important}} .rt th{{font-size:11px;font-weight:800;letter-spacing:.05em;text-align:right;padding:2px 4px 4px;border-bottom:1.5px solid {INK};white-space:nowrap}} .rt th:first-child{{text-align:left}}
.rt th.tl span{{display:inline-block;width:25%;text-align:center;color:{MUTED}}} .rt td{{padding:2px 4px;border-bottom:1px solid {INK}20;vertical-align:middle}}
.rt .pn{{font-size:16.5px;letter-spacing:-.03em;white-space:nowrap}} .rt .pn span{{display:inline;font-family:Inter;font-size:12px;font-weight:500}} .mn{{text-align:right;font-weight:700;font-size:16px}} .rt .wv{{font-size:16px;text-align:right}} .rt tr.bn td{{border-top:1.5px solid {INK}60;background:{INK}06}}
.foot{{position:absolute;left:48px;right:48px;bottom:16px;border-top:1px solid {INK};padding-top:7px;display:flex;justify-content:space-between;gap:30px;font-size:11.5px;line-height:1.4}}
</style></head><body>
{masthead_html("basketball", right=None, center=when)}
<div class="hdr"><div><div class="kick">{kicker}</div><h1>{head}</h1>
<div class="sub"><b>Pregame win chance:</b> {odds(WIN)} · {odds(LOSE)}{" · opening night, rated on last season" if OPENING else ""}</div></div>
<div class="hbox">{lsc}<div class="rec"><span style="color:{COL[WIN]}">{WIN}</span> {REC[WIN]} · <span style="color:{COL[LOSE]}">{LOSE}</span> {REC[LOSE]}</div></div></div>
<div class="dbl"></div>
<div class="deck">{deck}</div>
<div class="two">
 <div class="sec"><div class="sh"><h2>HOW IT SWUNG</h2><span>{NICK[H]} win chance after every play</span></div>{CHART}
  <div class="swh"><b>The biggest swings</b><span>{NICK[WIN]} win chance</span></div>{"".join(swing_rows)}</div>
 <div class="sec"><div class="sh"><h2>DESERVED TO WIN?</h2><span>The same shots, average shooting</span></div>
  <div class="dt">{dtw_line()[0]}<div>{dtw_line()[1]}</div></div>
  {replay_curve()}
  <table class="ex" style="table-layout:fixed;margin-top:8px"><tr><th style="width:120px"></th><th>EXPECTED</th><th>FINAL</th><th>FG%</th><th>EXP. FG%</th></tr>{exrow(WIN)}{exrow(LOSE)}</table>
  <div class="lk1">{SWING}</div></div>
</div>
<div class="sec"><div class="sh"><h2>HOW RARE<span class="rh2">{rare_head()}</span></h2><span>Rank among {RR['n']} games this season · red = top 10%</span></div>
 <div class="rp">{rare_panel()}</div></div>
<div class="sec"><div class="sh"><h2>WHERE IT WAS WON</h2><span>Where the points came from · deeper color = more points · free throws listed at the side</span></div>
 <div class="wh"><div><div class="big">{where_head}</div><div class="note">{where_note}</div></div>{edge_table()}</div>
 {court()}</div>
<div class="sec"><div class="sh"><h2>THE ROTATION{rot_head}</h2><span>Solid = outscored the other team in that stint, faded = outscored by them</span></div>
{f'<div class="note" style="margin-bottom:6px">{twist}</div>' if twist else ""}
<div style="display:grid;grid-template-columns:1fr 1fr;gap:28px">{ROT_W}{ROT_L}</div>
</div>
<div class="foot"><div><b>Win chance</b>: score, time, possession, ratings. <b>WPA</b>: win chance a player's plays added. <b>+/−</b>: margin with the player on. <b>Chances</b>: shots + .44 FTA.<br>
<b>Expected</b>: the same shots at league make rates, own FT%. <b>Deserved to win</b>: replays won, nearest 5%. Putbacks need a miss; shooter skill ignored.</div>
<div style="text-align:right;white-space:nowrap">Data: ESPN · NBA play-by-play<br>Models: The Fine Print · {len(M.GAMES)} games, 2026–27</div></div>
</body></html>'''

OUT = ROOT.parent / f"graphics/nba/{DATE}/NBA Recap {A} at {H}.png"; OUT.parent.mkdir(parents=True, exist_ok=True)
HT = ROOT / "raw/html" / f"{GID}.html"; HT.parent.mkdir(parents=True, exist_ok=True); HT.write_text(html)
_lead = (P.home_score - P.away_score) * (1 if WIN == H else -1)
CLAIM_FAILS = claims.never_trailed(html, _lead.dropna().tolist())
js = f'''const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage({{viewport:{{width:1200,height:1500}},deviceScaleFactor:2}});
await p.goto('file://{HT.resolve()}');await p.waitForTimeout(300);
/* long team names ("Thunder 114, Timberwolves 107") wrap the headline onto a second line and push the page into the footer: shrink it until it is one line */
await p.evaluate(async()=>{{await document.fonts.ready;const h=document.querySelector('h1');let f=50;while(f>34&&h.offsetHeight>f*1.6){{f-=1;h.style.fontSize=f+'px';}}}});
await p.evaluate(()=>{{const ft=document.querySelector('.foot').getBoundingClientRect().top;const s=[...document.querySelectorAll('.sec')];
const gap=ft-6-Math.max(...s.map(e=>e.getBoundingClientRect().bottom));const top=[...document.body.querySelectorAll(':scope > .two, :scope > .sec, :scope > div > .two, :scope > div > .sec')].slice(1);
if(gap>8&&top.length){{const add=Math.min(gap/top.length,30);top.forEach(e=>{{e.style.marginTop=(parseFloat(getComputedStyle(e).marginTop)+add)+'px';}});}}}});
const measure=()=>p.evaluate(()=>Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom))-document.querySelector('.foot').getBoundingClientRect().top);
let ov=await measure();
/* a two-line deck or a long name list can push the rotation into the footer: squeeze spacing in steps until it clears by 3px (a held recap never posts) */
for(const css of ['.rt td{{padding-top:1px!important;padding-bottom:1px!important}} .sec{{margin-top:9px!important}} .big{{font-size:26px!important}}','.deck{{font-size:18px!important;line-height:1.3!important}} .note{{font-size:14px!important;line-height:1.3!important}}','.rt td{{padding-top:0!important;padding-bottom:0!important}} .sec{{margin-top:7px!important}} .dbl{{margin:10px 0 8px!important}}','.sec{{margin-top:6px!important;padding-top:6px!important}} .sh{{margin-bottom:4px!important}} .big{{margin-bottom:3px!important}}']){{
 if(ov<=-3)break; await p.addStyleTag({{content:css}}); ov=await measure();}}
console.log('overlap px',ov.toFixed(1));await p.screenshot({{path:{json.dumps(str(OUT))}}});await b.close();}})();'''
subprocess.run(["node", "-e", js], check=True)
html_text = lambda v: v.replace("&gt;", ">").replace("&lt;", "<")
facts = {"claim_fails": CLAIM_FAILS, "game": GID, "date": DATE, "score": SC, "pregame_home": round(pre_h, 2), "pregame_margin_home": int(round(pre_m)),
         # pregame_margin_home in whole points, like every number the card prints (Model Reviewer C4, Dec 12 2026)
         "pregame_injuries": {H: PRE["inj_home"], A: PRE["inj_away"]}, "low": [low_w, clock(LOW), int(LOW.margin)],
         "swings": [(clock(r), r.text, round(r.dwp, 3)) for _, r in swings5.iterrows()], "four_factors": ff,
         "fine_print_margin": {"team": fpm_lead, "points": round(abs(float(xm)), 1)}, "luck3": luck3, "luckft": luckft, "win": WIN, "lose": LOSE, "how_rare": {k: html_text(v) for k, v in game_story().items()}, "nick": NICK, "gotn": GOTN,
         "records": REC, "line_scores": {H: g.home_lines, A: g.away_lines},
         "biggest_runs": [f"{n}-0 {t} {clock(a)} to {clock(b)}" for n, t, a, b in runs],
         "cold_spells": {t: [COLD[t][0], clock(COLD[t][1][0]), clock(COLD[t][1][1])] for t in (H, A) if COLD[t][1]},
         "expected_points": {t: round(float(EXP[t]["xpts"]), 1) for t in (H, A)},
         "rarity_top_pct": {k: round(100 * float(RR[k]), 1) for k in ("p_low", "p_late", "p_big", "p_swing")}, "players": pb[["name", "team", "line", "gs", "wpa"]].round(3).values.tolist()}
(ROOT / "raw/facts").mkdir(parents=True, exist_ok=True)
json.dump(facts, open(ROOT / f"raw/facts/{GID}.json", "w"), indent=1, default=float)
print(OUT)
if "--cards" in sys.argv:   # the four phone cards, from this same run so every number matches the page
    from visual.phone import nba_recap_cards, recap_cards
    recap_cards.attempt(nba_recap_cards.cards, globals(), ROOT / f"raw/cards/{GID}.json")
