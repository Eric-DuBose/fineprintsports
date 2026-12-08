"""Generic NFL game recap one-pager (Press Box style).
Usage: python3 recap.py GAME_ID   (story overrides read from stories/GAME_ID.json if present)"""
import sys, json, re, asyncio, colorsys, warnings, pickle
import numpy as np, pandas as pd
from pathlib import Path
warnings.filterwarnings("ignore")

GID = sys.argv[1]
ROOT = Path(__file__).parent
STORY = json.loads((ROOT / f"stories/{GID}.json").read_text()) if (ROOT / f"stories/{GID}.json").exists() else {}

# ---------------------------------------------------------------- data
cache = ROOT / "data/pbp_2026_merged.pkl"
if not cache.exists() or cache.stat().st_mtime < (ROOT / "data/pbp_2026_house.pkl").stat().st_mtime:
    h = pd.read_pickle(ROOT / "data/pbp_2026_house.pkl")
    extra = ["passer_player_id", "rusher_player_id", "receiver_player_id", "interception_player_id", "sack_player_id",
             "half_sack_1_player_id", "half_sack_2_player_id", "solo_tackle_1_player_id", "solo_tackle_2_player_id",
             "assist_tackle_1_player_id", "assist_tackle_2_player_id", "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id",
             "pass_defense_1_player_id", "qb_hit", "return_team", "vegas_wpa", "yards_after_catch", "first_down",
             "third_down_converted", "third_down_failed", "fumble_recovery_1_team", "stadium", "fumbled_1_player_name", "fumbled_1_team"]
    f = pd.read_csv(ROOT / "raw/pbp_2026.csv.gz", low_memory=False, usecols=["game_id", "play_id"] + extra)
    h = h.drop(columns=[c for c in extra if c in h.columns]).merge(f, on=["game_id", "play_id"], how="left")
    h.to_pickle(cache)
D = pd.read_pickle(cache)
D["li"] = D.li.clip(lower=0)
GAMES = pd.read_csv(ROOT / "raw/games.csv")
TC = pd.read_csv(ROOT / "ref/teamcolors.csv").drop_duplicates("team").set_index("team")
TEAMS = pd.read_csv(ROOT / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")
RO = pd.read_csv(ROOT / "raw/rosters/rosters_2026.csv", low_memory=False).drop_duplicates("gsis_id").set_index("gsis_id")
M = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))

g = D[D.game_id == GID].reset_index(drop=True)
gm = GAMES[GAMES.game_id == GID].iloc[0]
HOME, AWAY = gm.home_team, gm.away_team
HS, AS = int(gm.home_score), int(gm.away_score)
WIN, LOSE = (HOME, AWAY) if HS > AS else (AWAY, HOME)
TEAMS2 = [WIN, LOSE]
OPP = {HOME: AWAY, AWAY: HOME}
NICK = {t: TEAMS.nickname.get(t, t) for t in (HOME, AWAY)}
LOC = {t: TEAMS.location.get(t, t) for t in (HOME, AWAY)}
SC = {HOME: HS, AWAY: AS}

# ---------------------------------------------------------------- colors
PAPER, INK, MUTED, ACCENT = "#F4EFE6", "#1A1612", "#3A342D", "#B4361B"
def hx(c): c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
def lum(rgb):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g_, b = map(f, rgb); return .2126 * r + .7152 * g_ + .0722 * b
def contrast(a, b): la, lb = sorted([lum(hx(a)), lum(hx(b))], reverse=True); return (la + .05) / (lb + .05)
def ink(c):
    r, g_, b = hx(c); h_, l, s = colorsys.rgb_to_hls(r, g_, b)
    while contrast("#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_, l, s)), PAPER) < 4.5 and l > .05: l -= .02
    return "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_, l, s))
def lift(c):
    """Very dark but colored (e.g. Browns brown, Bears navy): lighten until it reads as a color, not black."""
    r, g_, b = hx(c); h_, l, s_ = colorsys.rgb_to_hls(r, g_, b)
    if lum((r, g_, b)) < .012 and s_ > .15: l = max(l, .26)
    return "#%02x%02x%02x" % tuple(int(v * 255) for v in colorsys.hls_to_rgb(h_, l, s_))
def hued(c): r, g_, b = hx(c); return max(r, g_, b) - min(r, g_, b) >= .08   # not black / white / gray
def palette(t):
    out = []
    for k in ("color", "color2", "color3", "color4"):
        c = TC.loc[t, k]
        if isinstance(c, str) and hued(c):
            c = ink(lift(c))
            if c not in out: out.append(c)
    return out or [INK]
def dist(a, b):  # "redmean" perceptual approximation
    (r1, g1, b1), (r2, g2, b2) = [tuple(v * 255 for v in hx(x)) for x in (a, b)]; rm = (r1 + r2) / 2
    return (((512 + rm) * (r1 - r2) ** 2 / 256) + 4 * (g1 - g2) ** 2 + ((767 - rm) * (b1 - b2) ** 2 / 256)) ** .5
# Home keeps its primary when possible; the away team moves first, then the home team, until the pair is clearly distinct.
HP, AP = palette(HOME), palette(AWAY)
pair = next(((h, a) for h in HP for a in AP if dist(h, a) >= 150), (HP[0], AP[-1]))
COL = {HOME: pair[0], AWAY: pair[1]}
COL.update(STORY.get("colors", {}))
sg = lambda x, d=1: f"{x:+.{d}f}".replace("-", "−")
def last(n): n = str(n).replace(" Jr.", "").replace(" III", "").replace(" II", "").replace(" IV", ""); return n.split(" ")[-1]
def full(pid, fallback=""): return RO.full_name.get(pid, fallback) if isinstance(pid, str) else fallback
def pos_of(pid): return RO.position.get(pid, "?") if isinstance(pid, str) else "?"
nm_ = lambda s: last(re.sub(r"^\d+-", "", str(s)).replace(".", ". ").split(". ")[-1]) if isinstance(s, str) else ""

# ---------------------------------------------------------------- core play tables
SCRIM = D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()
P = D[SCRIM].copy()
P["db"] = P.qb_dropback == 1
P["succ"] = P.epa_h > 0
P["expl"] = (P.db & (P.yards_gained >= 20)) | (~P.db & (P.yards_gained >= 10))
P["designed"] = ~P.db
gp = P[P.game_id == GID]
g["hwpa"] = g.vegas_home_wpa.fillna(0)
g["t"] = 3600 - g.game_seconds_remaining
wp_of = lambda team, hw: hw if team == HOME else 1 - hw

# ---------------------------------------------------------------- season context
def shape(x):
    x = x[x.vegas_home_wp.notna()]
    hw = x.vegas_home_wp.values; hs, as_ = x.home_score.iloc[0], x.away_score.iloc[0]
    ww = hw if hs > as_ else 1 - hw
    return pd.Series({"pre": ww[0], "min": ww.min(), "tie": hs == as_})
done = D.groupby("game_id").filter(lambda x: x.desc.astype(str).str.contains("END GAME").any())
SH = done.groupby("game_id").apply(shape); SH = SH[~SH.tie.astype(bool)]
NG = len(SH)
rank_of = lambda col: int(SH[col].rank(method="min")[GID])
pre_w = float(SH.loc[GID, "pre"]); min_w = float(SH.loc[GID, "min"])
upset_rank = rank_of("pre")
D["a_wpa"] = D.vegas_home_wpa.abs()
season_swings = D[D.a_wpa.notna()].a_wpa.sort_values(ascending=False).values

# season series, records, streaks
gs = GAMES[(GAMES.season == 2026) & GAMES.home_score.notna()].copy()
gs = gs[pd.to_datetime(gs.gameday) <= pd.to_datetime(gm.gameday)]
def results(t):
    x = gs[(gs.home_team == t) | (gs.away_team == t)].sort_values("gameday")
    out = []
    for r in x.itertuples():
        mine, theirs = (r.home_score, r.away_score) if r.home_team == t else (r.away_score, r.home_score)
        out.append(("W" if mine > theirs else "L" if mine < theirs else "T", r.away_team if r.home_team == t else r.home_team, mine - theirs))
    return out
RES = {t: results(t) for t in (HOME, AWAY)}
rec = lambda t: f"{sum(r[0]=='W' for r in RES[t])}-{sum(r[0]=='L' for r in RES[t])}" + (f"-{sum(r[0]=='T' for r in RES[t])}" if any(r[0]=='T' for r in RES[t]) else "")
def streak_before(t):
    rs = RES[t][:-1]; n = 0; kind = rs[-1][0] if rs else None
    for r in reversed(rs):
        if r[0] == kind: n += 1
        else: break
    return kind, n

# ---------------------------------------------------------------- house EP helpers
VAL = np.array([7, 3, 2, 0, -2, -3, -7])

# ---------------------------------------------------------------- play descriptions
def ptitle(r, short=False):
    d = r.desc if isinstance(r.desc, str) else ""
    qb = nm_(r.passer_player_name) if isinstance(r.passer_player_name, str) else ""
    rec_ = nm_(r.receiver_player_name); ru = nm_(r.rusher_player_name)
    y = int(r.yards_gained) if pd.notna(r.yards_gained) else 0
    if r.interception == 1: return f"{last(full(r.interception_player_id, ''))} picks off {qb}".upper() if not short else f"{last(full(r.interception_player_id,''))} INT of {qb}"
    if r.fumble_lost == 1: return f"{r.posteam} fumble, {r.defteam} ball".upper() if not short else f"{r.posteam} fumble lost"
    if r.touchdown == 1 and r.pass_touchdown == 1: return f"{qb} to {rec_}, {y}-yd TD".upper() if not short else f"{qb} to {rec_}, {y}-yd TD"
    if r.touchdown == 1 and r.rush_touchdown == 1: return f"{ru} {y}-yd TD run".upper() if not short else f"{ru} {y}-yd TD run"
    if r.field_goal_attempt == 1:
        k = nm_(r.kicker_player_name); dd = int(r.kick_distance) if pd.notna(r.kick_distance) else 0
        s = f"{k} {dd}-yd FG" if r.field_goal_result == "made" else f"{k} misses from {dd}"
        return s.upper() if not short else s
    if r.down == 4 and r.play_type in ("pass", "run"):
        ok = (r.yards_gained or 0) >= r.ydstogo
        s = f"{'Converts' if ok else 'Stopped on'} 4th & {int(r.ydstogo)}"
        return s.upper() if not short else s + (f": {ru or qb}" if not ok else "")
    if r.sack == 1:
        s = f"{qb} sacked"; return s.upper() if not short else s
    if r.play_type == "pass" and rec_:
        s = f"{qb} to {rec_}, {y} yds" if r.complete_pass == 1 else f"{qb} incomplete"
        return s.upper() if not short else s
    if r.play_type == "run" and ru:
        s = f"{ru} {y}-yd run"; return s.upper() if not short else s
    if r.punt_attempt == 1: return "PUNT" if not short else "Punt"
    return (r.play_type or "PLAY").upper()

# ================================================================ HERO CALLOUTS (candidates, scored)
P_GAME = {}
hero = []
if pre_w < .45:
    hero.append((100 - upset_rank, (f"{upset_rank}{'st' if upset_rank%10==1 and upset_rank!=11 else 'nd' if upset_rank%10==2 and upset_rank!=12 else 'rd' if upset_rank%10==3 and upset_rank!=13 else 'th'}",
                 "BIGGEST UPSET OF 2026", f"{WIN} had a {pre_w*100:.0f}% pregame chance", WIN)))
sw = g.loc[g.hwpa.abs().idxmax()]
sw_rank = int((season_swings > abs(sw.hwpa) + 1e-9).sum()) + 1
if abs(sw.hwpa) >= .2:
    ben = HOME if sw.hwpa > 0 else AWAY
    hero.append((60 + abs(sw.hwpa) * 100 - sw_rank / 10, (f"{abs(sw.hwpa)*100:.0f}%", "SWING ON ONE SNAP", ptitle(sw, True), ben)))
if min_w < .25:
    hero.append((70 + (25 - min_w * 100), (f"{min_w*100:.0f}%", f"{NICK[WIN].upper()}’ LOW POINT", "Win chance before the comeback", WIN)))
h2h = [r for r in RES[WIN] if r[1] == LOSE]
if len(h2h) >= 2 and all(r[0] == "W" for r in h2h):
    others = [r for r in RES[LOSE] if r[1] != WIN]
    hero.append((85, (f"0–{len(h2h)}", f"{NICK[LOSE].upper()} VS. {NICK[WIN].upper()}", f"{sum(r[0]=='W' for r in others)}–{sum(r[0]=='L' for r in others)} against everyone else", LOSE)))
k, n = streak_before(LOSE)
if k == "W" and n >= 3: hero.append((55 + n, (str(n), f"STRAIGHT {NICK[LOSE].upper()} WINS, SNAPPED", f"{LOC[LOSE]} had won {n} in a row", LOSE)))
k, n = streak_before(WIN)
if k == "W" and n >= 2: hero.append((45 + n, (str(n + 1), f"STRAIGHT {NICK[WIN].upper()} WINS", "and counting", WIN)))
if k == "L" and n >= 3: hero.append((50 + n, (str(n), f"{NICK[WIN].upper()} LOSSES IN A ROW, SNAPPED", f"{LOC[WIN]} had lost {n} straight", WIN)))
margin = abs(HS - AS)
if margin >= 17: hero.append((40 + margin, (f"+{margin}", "MARGIN OF VICTORY", f"{NICK[WIN]} never trailed" if min_w > .5 else "", WIN)))

# ================================================================ WP CHART
W_, H_ = 736, 196
PADL, PADR, PADT, PADB = 40, 6, 10, 22
cw, ch = W_ - PADL - PADR, H_ - PADT - PADB
OT = g.qtr.max() >= 5
TMAX = 3600 + (600 if OT else 0)
X = lambda s: PADL + s / TMAX * cw
Y = lambda w: PADT + (1 - w) * ch
ser = [(r.t if r.qtr <= 4 else 3600 + (600 - r.game_seconds_remaining if pd.notna(r.game_seconds_remaining) else 0), r.vegas_home_wp)
       for r in g.itertuples() if pd.notna(r.vegas_home_wp) and pd.notna(r.game_seconds_remaining)]
ser.append((TMAX, 1.0 if HS > AS else 0.0))
line = " ".join(f"{X(s):.1f},{Y(w):.1f}" for s, w in ser)
area = f"{X(0):.1f},{Y(.5):.1f} " + line + f" {X(TMAX):.1f},{Y(.5):.1f}"
cand = g[g.play_type.notna() & (g.qb_kneel != 1) & (g.hwpa.abs() >= .015) & (g.play_type != 'no_play')].copy()
cand["a"] = cand.hwpa.abs()
chosen = []
amax = cand.a.max() if len(cand) else 0
cand = cand[cand.a >= max(.04, .3 * amax)]
for _, r in cand.sort_values("a", ascending=False).iterrows():
    if all(abs(r.t - c.t) > 300 for c in chosen): chosen.append(r)
    if len(chosen) == 4: break
chosen = sorted(chosen, key=lambda r: r.t)
boxes = [(PADL, PADT, PADL + 110, PADT + 18), (PADL, PADT + ch - 18, PADL + 110, PADT + ch)]
curve = [(X(s), Y(w)) for s, w in ser]
def hits(bx, strict=True):
    x0, y0, x1, y1 = bx
    if x0 < PADL or x1 > W_ - 2 or y0 < 0 or y1 > PADT + ch: return True
    if any(not (x1 < b[0] or x0 > b[2] or y1 < b[1] or y0 > b[3]) for b in boxes): return True
    return strict and any(x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2 for cx, cy in curve)
ann = []
for r in chosen:
    ben = HOME if r.hwpa > 0 else AWAY
    title = STORY.get("ann", {}).get(str(int(r.play_id)), {}).get("title") or ptitle(r)
    sub = STORY.get("ann", {}).get(str(int(r.play_id)), {}).get("sub") or f"{abs(r.hwpa)*100:.0f}% swing to {ben} · Q{min(int(r.qtr),5) if r.qtr<5 else 'OT'} {r.time}"
    px, py = X(r.t), Y(r.vegas_home_wp + r.hwpa)
    wt = max(len(title) * 7.6, len(sub) * 6.1)
    best = None
    for strict in (True, False):  # first avoid the line itself; then allow crossing it (labels have a paper halo)
        for dy in (-34, 34, -60, 60, -90, 90, -120, 120):
            for anc, off in (("middle", 0), ("end", 6), ("start", -6)):
                ty = py + dy
                x0 = px - wt / 2 if anc == "middle" else px - wt + off if anc == "end" else px + off
                bx = (x0, ty - 22, x0 + wt, ty + 12)
                if not hits(bx, strict): best = (anc, px + (off if anc != "middle" else 0), ty, bx); break
            if best: break
        if best: break
    if not best: continue  # no clean spot: leave this play unlabeled rather than overlap another label
    anc, tx, ty, bx = best; boxes.append(bx)
    ann.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{tx:.1f}" y2="{ty+(10 if ty>py else -22):.1f}" stroke="{INK}"/>'
               f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
               f'<text x="{tx:.1f}" y="{ty-8:.1f}" text-anchor="{anc}" class="at" fill="{COL[ben]}" stroke="{PAPER}" stroke-width="5" paint-order="stroke">{title}</text>'
               f'<text x="{tx:.1f}" y="{ty+6:.1f}" text-anchor="{anc}" class="as" stroke="{PAPER}" stroke-width="5" paint-order="stroke">{sub}</text>')
grid = []
for wv in (0, .25, .5, .75, 1):
    yv = Y(wv)
    grid.append(f'<line x1="{PADL}" x2="{W_-PADR}" y1="{yv:.1f}" y2="{yv:.1f}" stroke="{INK}" stroke-opacity="{.55 if wv==.5 else .12}" {"" if wv==.5 else "stroke-dasharray=\"2 4\""}/>')
    if 0 < wv < 1: grid.append(f'<text x="{PADL-6}" y="{yv+4:.1f}" text-anchor="end" class="ax">{int(max(wv,1-wv)*100)}%</text>')
qs = [0, 900, 1800, 2700, 3600] + ([TMAX] if OT else [])
for q in qs[1:-1]: grid.append(f'<line x1="{X(q):.1f}" x2="{X(q):.1f}" y1="{PADT}" y2="{PADT+ch}" stroke="{INK}" stroke-opacity=".18"/>')
for i in range(len(qs) - 1): grid.append(f'<text x="{X((qs[i]+qs[i+1])/2):.1f}" y="{H_-5}" text-anchor="middle" class="ax">{"Q"+str(i+1) if i<4 else "OT"}</text>')
grid.append(f'<text x="{PADL+6}" y="{PADT+14}" class="side" fill="{COL[HOME]}">▲ {NICK[HOME].upper()}</text>')
grid.append(f'<text x="{PADL+6}" y="{PADT+ch-6}" class="side" fill="{COL[AWAY]}">▼ {NICK[AWAY].upper()}</text>')

# ================================================================ TURNING POINT window (winner perspective)
gw = g[g.vegas_home_wp.notna() & g.play_type.notna()].copy()
gw["w"] = [wp_of(WIN, v) for v in gw.vegas_home_wp]
gw["wa"] = gw.hwpa if WIN == HOME else -gw.hwpa
gw2 = gw[gw.qtr >= 3]
close = len(gw2) and (gw2.w.min() < .5)
if close:  # comeback / tight game: from the winner's last moment below 50% to when it passed 95%
    below = gw[gw.w < .5]
    blk_end = below.index[-1]; pos_ = gw.index.get_loc(blk_end); j = pos_
    while j > 0 and gw.iloc[j - 1].w < .5: j -= 1
    seg = gw.iloc[j:pos_ + 1]
    start_i = seg.w.idxmin()
    if gw2.w.min() < .25: start_i = gw2.w.idxmin()   # real comeback: start from the second-half low point
    after = gw.loc[start_i:]
    fin = after[(after.w + after.wa) >= .95]
    end_i = fin.index[0] if len(fin) else gw.index[-1]
    win_df = gw.loc[start_i:end_i]
    keyp = win_df[win_df.wa.abs() >= .03].copy()
    keyp = keyp.loc[keyp.wa.abs().sort_values(ascending=False).index[:5]].sort_values("t")
rout = (not close) and pre_w >= .85 and gw.w.min() >= .7
if close: pass
elif rout:  # never in doubt: show how the lead was built
    sc_ = gw[((gw.touchdown == 1) & gw.td_team.notna()) | (gw.field_goal_result == "made") | (gw.safety == 1)].copy()
    sc_["lead"] = [(r.total_home_score - r.total_away_score) * (1 if WIN == HOME else -1) for r in sc_.itertuples()]
    sc_ = sc_[[ (r.td_team == WIN) if r.touchdown == 1 else (r.posteam == WIN) for r in sc_.itertuples()]]
    keyp = sc_.head(5) if len(sc_) else gw.head(1)
    win_df = gw[gw.t <= keyp.t.max() + 30]
else:  # comfortable win: each scoring punch / takeaway until the winner was safe (90%+ for good)
    fin = gw[(gw.w + gw.wa) >= .9]
    end_i = next((i for i in fin.index if (gw.loc[i:, "w"] >= .85).all()), gw.index[-1])
    dv_ = gw.loc[end_i, "fixed_drive"]
    end_i = gw[gw.fixed_drive == dv_].index[-1] if pd.notna(dv_) else end_i
    win_df = gw.loc[:end_i]
    pun = win_df[((win_df.touchdown == 1) & (win_df.td_team == WIN)) | ((win_df.field_goal_result == "made") & (win_df.posteam == WIN)) |
                 ((win_df.posteam == LOSE) & ((win_df.interception == 1) | (win_df.fumble_lost == 1) | ((win_df.down == 4) & win_df.play_type.isin(["pass", "run"]) & (win_df.yards_gained < win_df.ydstogo))))]
    pun = pun[pun.wa >= .005]
    keyp = pun.copy() if len(pun) else win_df.loc[win_df.wa.sort_values(ascending=False).index[:4]].copy()
    if len(keyp) > 5: keyp = keyp.loc[keyp.wa.sort_values(ascending=False).index[:5]].sort_values("t")
    win_df = win_df[win_df.t >= keyp.t.min() - 60]
steps = []
if rout:
    final_lead = max(abs(HS - AS), 1)
    for r in keyp.itertuples():
        lead = int((r.total_home_score - r.total_away_score) * (1 if WIN == HOME else -1))
        steps.append((f"Q{int(r.qtr)} {r.time.lstrip('0')}", ptitle(r, True), max(min(lead / final_lead, 1), 0), None, f"+{lead}" if lead > 0 else str(lead)))
else:
    steps.append((f"Q{int(keyp.iloc[0].qtr)}", STORY.get("start_text", f"{NICK[WIN]} win chance before the run began" if not close else f"{NICK[WIN]} win chance at the low point"), float(keyp.iloc[0].w), None, None))
    for r in keyp.itertuples():
        steps.append((f"Q{int(r.qtr)} {r.time.lstrip('0')}" if r.qtr<5 else f"OT {r.time}", STORY.get("step_text", {}).get(str(int(r.play_id))) or ((f"{NICK[WIN]} stop: " if r.posteam == LOSE and r.interception != 1 and r.fumble_lost != 1 else "") + ptitle(r, True)), float(min(max(r.w + r.wa, 0), 1)), float(r.wa), None))
big = keyp.loc[keyp.wa.idxmax()]
flashy = keyp.loc[keyp.yards_gained.fillna(0).idxmax()]
if rout: tp_title = "THE ROUT"
elif close and gw2.w.min() < .15: tp_title = "THE COMEBACK"
elif not close: tp_title = "THE KNOCKOUT"
elif big.interception == 1 or big.fumble_lost == 1: tp_title = "THE TAKEAWAY"
elif big.posteam == LOSE and big.down == 4: tp_title = "THE STAND"
elif not close: tp_title = "THE KNOCKOUT"
elif big.posteam == WIN and big.touchdown == 1: tp_title = "THE DRIVE"
else: tp_title = "THE TURN"
tp_title = STORY.get("turning_title", tp_title)
# numbered key plays: markers on the main chart, story list on the right (no second chart)
qlab = lambda r: (f"Q{int(r.qtr)} {r.time.lstrip('0')}" if r.qtr < 5 else f"OT {r.time}")
kp = keyp.copy()
if not rout and len(kp) > 5: kp = kp.loc[kp.wa.abs().sort_values(ascending=False).index[:5]].sort_values("t")
if rout and len(kp) > 5: kp = kp.tail(5)
rows_, markers = [], []
for n, r in enumerate(kp.itertuples(), 1):
    lead = int((r.total_home_score - r.total_away_score) * (1 if WIN == HOME else -1))
    after = min(max(r.w + r.wa, 0), 1)
    txt = STORY.get("step_text", {}).get(str(int(r.play_id))) or ((f"{NICK[WIN]} stop: " if r.posteam == LOSE and r.interception != 1 and r.fumble_lost != 1 and r.sack != 1 else "") + ptitle(r, True))
    helped = COL[WIN] if r.wa >= 0 else COL[LOSE]
    chg = (f"<b>{WIN} +{lead}</b>" if rout else f"{r.w*100:.0f}% → <b style='color:{helped}'>{after*100:.0f}%</b>")
    rows_.append(f'<div class="kr"><span class="kn">{n}</span><span class="kt"><span class="kq">{qlab(r)}</span>{txt}</span><span class="kc">{chg}</span></div>')
    hw_after = r.vegas_home_wp + r.hwpa
    markers.append((r.t, hw_after, n))
stand_svg = f'<div class="klist">{"".join(rows_)}</div>'
if big.play_id != flashy.play_id and (big.yards_gained or 0) < (flashy.yards_gained or 0) and flashy.wa > 0 and big.wa >= .15 and big.wa / max(flashy.wa, .01) >= 1.5:
    w0 = big.w; w1 = big.w + big.wa
    tp_cap = (f"<b>The play nobody will remember:</b> {ptitle(big, True)} lifted {NICK[WIN]}’ win chance from {w0*100:.0f}% to {w1*100:.0f}%, "
              f"{'an' if str(round(big.wa*100))[0] == '8' or round(big.wa*100) in (11, 18) else 'a'} {big.wa*100:.0f}-point jump. {ptitle(flashy, True)} gained more yards but added only {flashy.wa*100:.0f} points, "
              f"so the shorter play mattered about {big.wa/max(flashy.wa,.01):.0f} times as much. " + STORY.get("turning_why", ""))
else:
    tp_cap = f"<b>The biggest swing:</b> {ptitle(big, True)} moved {NICK[WIN]}’ win chance {big.wa*100:+.0f} points, from {big.w*100:.0f}% to {(big.w+big.wa)*100:.0f}%. " + STORY.get("turning_why", "")
if rout:
    half = g[g.qtr <= 2]; hl = int((half.total_home_score.dropna().iloc[-1] - half.total_away_score.dropna().iloc[-1]) * (1 if WIN == HOME else -1))
    tp_cap = f"<b>Never in doubt:</b> {NICK[WIN]} started with a {pre_w*100:.0f}% win chance and never dropped below {gw.w.min()*100:.0f}%. They led by {hl} at halftime and won by {abs(HS-AS)}."
tp_cap = STORY.get("turning_caption", tp_cap)
shade = (X(win_df.t.min()), X(min(win_df.t.max() + 20, TMAX)))
if not rout: grid.append(f'<rect x="{shade[0]:.1f}" y="{PADT}" width="{shade[1]-shade[0]:.1f}" height="{ch}" fill="{INK}" fill-opacity=".055"/>')
ann = []
placed_ = []
for t_, hw_, n in markers:
    px_, py_ = X(t_), Y(min(max(hw_, 0), 1)); mx, my = px_, py_
    k_ = 0
    while any(abs(mx - a) < 19 and abs(my - b) < 19 for a, b in placed_) and k_ < 8:
        k_ += 1; mx = px_ - 22 * ((k_ + 1) // 2) if k_ % 2 else px_ - 22 * (k_ // 2); my = py_ + (22 if py_ < PADT + 30 else -22) * (1 if k_ % 2 else 0)
    placed_.append((mx, my))
    if (mx, my) != (px_, py_): ann.append(f'<line x1="{px_:.1f}" y1="{py_:.1f}" x2="{mx:.1f}" y2="{my:.1f}" stroke="{INK}"/><circle cx="{px_:.1f}" cy="{py_:.1f}" r="3" fill="{INK}"/>')
    ann.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="9" fill="{INK}" stroke="{PAPER}" stroke-width="2"/><text x="{mx:.1f}" y="{my+3.8:.1f}" text-anchor="middle" class="znum">{n}</text>')
wp_svg = f'''<svg viewBox="0 0 {W_} {H_}" width="{W_}" height="{H_}"><defs>
<clipPath id="a"><rect width="{W_}" height="{Y(.5):.1f}"/></clipPath><clipPath id="b"><rect y="{Y(.5):.1f}" width="{W_}" height="{H_}"/></clipPath></defs>
{"".join(grid)}<polygon points="{area}" fill="{COL[HOME]}" fill-opacity=".2" clip-path="url(#a)"/>
<polygon points="{area}" fill="{COL[AWAY]}" fill-opacity=".2" clip-path="url(#b)"/>
<polyline points="{line}" fill="none" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>{"".join(ann)}</svg>'''

# drive strip
dr = g[g.posteam.notna() & g.fixed_drive.notna() & g.down.notna()].groupby("fixed_drive").agg(team=("posteam", "first"), t0=("t", "min"), res=("fixed_drive_result", "first")).reset_index()
dr["t1"] = list(dr.t0.values[1:]) + [TMAX]
RM = {"Touchdown": ("TD", 1), "Field goal": ("FG", .7), "Punt": ("Punt", .25), "Turnover": ("TO", .25), "Turnover on downs": ("Downs", .25),
      "Missed field goal": ("Miss", .25), "Safety": ("Saf", .25), "End of half": ("", .12), "Opp touchdown": ("TO", .25)}
segs = []
for r in dr.itertuples():
    lab, op = RM.get(r.res, ("", .2)); x0, x1 = X(r.t0), X(r.t1); yy = 2 + (0 if r.team == HOME else 1) * 18
    segs.append(f'<rect x="{x0+1:.1f}" y="{yy}" width="{max(x1-x0-2,1):.1f}" height="15" fill="{COL[r.team]}" fill-opacity="{op}"/>')
    if lab in ("TO", "Downs", "Miss", "Saf"):
        segs.append(f'<rect x="{x0+1.5:.1f}" y="{yy+.5}" width="{max(x1-x0-3,1):.1f}" height="14" fill="none" stroke="{ACCENT}" stroke-width="1.5"/>')
    if lab and x1 - x0 > len(lab) * 6 + 4:
        segs.append(f'<text x="{(x0+x1)/2:.1f}" y="{yy+11}" text-anchor="middle" class="seg" fill="{PAPER if op>=.7 else INK}">{lab}</text>')
segs.append(f'<text x="{PADL-6}" y="13" text-anchor="end" class="ax" style="fill:{COL[HOME]};font-weight:800">{HOME}</text>')
segs.append(f'<text x="{PADL-6}" y="31" text-anchor="end" class="ax" style="fill:{COL[AWAY]};font-weight:800">{AWAY}</text>')
strip_svg = f'<svg viewBox="0 0 {W_} 38" width="{W_}" height="38">{"".join(segs)}</svg>'

# ================================================================ PLAYER CREDIT (EPA + win prob added) -- see credit.py
import credit as CR
lg_f = ROOT / "data/league_credit_v2.pkl"
if not lg_f.exists() or lg_f.stat().st_mtime < cache.stat().st_mtime:
    allc = CR.credit(P, M); allc["pos"] = [pos_of(i) for i in allc.pid]; allc.to_pickle(lg_f)
LG = pd.read_pickle(lg_f)
CB = CR.exchange_rate(LG)  # league win prob added per expected point
def pgroup(pos, side):
    if side == "D": return "DEF"
    return {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}.get(pos, "OTHER")
LG["grp"] = [pgroup(p_, s_) for p_, s_ in zip(LG.pos, LG.side)]
LG = LG[(LG.grp != "OTHER") & (((LG.grp == "QB") & (LG.n >= 10)) | ((LG.grp.isin(["RB", "WR", "TE"])) & (LG.n >= 3)) | (LG.grp == "DEF"))]
GLAB = {"QB": "QB", "RB": "RB", "WR": "WR", "TE": "TE", "DEF": "defender"}
PLY = CR.credit(gp, M).set_index("pid")
PLY["name"] = [full(i) for i in PLY.index]; PLY["pos"] = [pos_of(i) for i in PLY.index]
PLY[["epa", "wpa", "epa_c"]] = PLY[["epa", "wpa", "epa_c"]].astype(float)
PLY["imp"] = CR.impact(PLY, CB)

# ================================================================ BOX STATS per player
def box(pid):
    q = gp[(gp.passer_player_id == pid)]
    o = {}
    allp = g[g.passer_player_id == pid]
    if len(allp):
        att = int(allp.pass_attempt.sum() - allp.sack.sum())
        o["pass"] = (int(allp.complete_pass.sum()), att, int(allp.passing_yards.fillna(0).sum()), int(allp.pass_touchdown.sum()), int(allp.interception.sum()), int(allp.sack.sum()))
    ru = g[(g.rusher_player_id == pid) & (g.qb_kneel != 1)]
    if len(ru): o["rush"] = (int(ru.rush_attempt.sum()), int(ru.rushing_yards.fillna(0).sum()), int(ru.rush_touchdown.sum()))
    rc = g[(g.receiver_player_id == pid) & (g.pass_attempt == 1)]
    if len(rc): o["rec"] = (int(rc.complete_pass.sum()), len(rc), int(rc.receiving_yards.fillna(0).sum()), int(rc.pass_touchdown.sum()))
    return o
def fmt_line(b, kind):
    parts = []
    if kind == "QB" and "pass" in b:
        c, a, y, td, i, s = b["pass"]
        parts.append(f"{c} of {a}, {y} yds" + (f", {td} TD" if td else "") + (f", {i} INT" if i else ""))
        if "rush" in b and (b["rush"][1] >= 30 or b["rush"][2]): parts.append(f"{b['rush'][0]} carries, {b['rush'][1]} yds" + (f", {b['rush'][2]} TD" if b['rush'][2] else ""))
        if s >= 4: parts.append(f"sacked {s}×")
    else:
        if "rush" in b and b["rush"][0] >= 2: parts.append(f"{b['rush'][0]} carries, {b['rush'][1]} yds" + (f", {b['rush'][2]} TD" if b['rush'][2] else ""))
        if "rec" in b: parts.append(f"{b['rec'][0]} rec, {b['rec'][2]} yds" + (f", {b['rec'][3]} TD" if b['rec'][3] else "") + (f" ({b['rec'][1]} tgt)" if kind in ("WR", "TE") else ""))
    return " · ".join(parts) if parts else "—"
def sum_box(ids):
    tot = {"rec": [0, 0, 0, 0], "rush": [0, 0, 0]}
    for i in ids:
        b = box(i)
        for k in ("rec", "rush"):
            if k in b: tot[k] = [x + y for x, y in zip(tot[k], b[k])]
    return {k: tuple(v) for k, v in tot.items() if v[0] or v[1]}

# ================================================================ POSITION BATTLES (flexible groups)
offp = PLY[PLY.side == "O"].copy()
usage = {}
for pid in offp.index:
    b = box(pid); usage[pid] = (b.get("rush", (0,))[0], b.get("rec", (0, 0))[1])
offp["car"] = [usage[i][0] for i in offp.index]; offp["tgt"] = [usage[i][1] for i in offp.index]
rows = []
def grp(team, posn): return offp[(offp.team == team) & (offp.pos == posn)]
qb = {t: grp(t, "QB").assign(u=lambda x: x.n).sort_values("u").iloc[-1] for t in TEAMS2}
rows.append(("QB", {t: (last(qb[t]["name"]), fmt_line(box(qb[t].name), "QB"), qb[t].epa) for t in TEAMS2}))
# RBs: group when a second back had real work (>=6 touches)
rbrow = {}
for t in TEAMS2:
    rb = grp(t, "RB").assign(u=lambda x: x.car + x.tgt).sort_values("u", ascending=False)
    if len(rb) >= 2 and rb.u.iloc[1] >= 6:
        ids = list(rb.index[:2]); rbrow[t] = (" + ".join(last(rb.loc[i, "name"]) for i in ids), fmt_line(sum_box(ids), "RB"), rb.loc[ids, "epa"].sum())
    elif len(rb): rbrow[t] = (last(rb.iloc[0]["name"]), fmt_line(box(rb.index[0]), "RB"), rb.iloc[0].epa)
    else: rbrow[t] = ("—", "—", 0.0)
rows.append(("RB" if not any("+" in rbrow[t][0] for t in TEAMS2) else "RBs", rbrow))
wrs = {t: grp(t, "WR").sort_values(["tgt", "epa"], ascending=False) for t in TEAMS2}
for k in range(2):
    rr = {}
    for t in TEAMS2:
        w = wrs[t]
        rr[t] = (last(w.iloc[k]["name"]), fmt_line(box(w.index[k]), "WR"), w.iloc[k].epa) if len(w) > k else ("—", "—", 0.0)
    rows.append((f"WR{k+1}", rr))
terow = {}
for t in TEAMS2:
    te = grp(t, "TE").sort_values("tgt", ascending=False)
    if len(te) >= 2 and te.tgt.iloc[1] >= 2:
        ids = list(te.index[:3]); lab = last(te.loc[ids[0], "name"]) + (f" + {len(ids)-1}" if len(ids) > 2 else " + " + last(te.loc[ids[1], "name"]))
        terow[t] = (lab, fmt_line(sum_box(ids), "TE"), te.loc[ids, "epa"].sum())
    elif len(te): terow[t] = (last(te.iloc[0]["name"]), fmt_line(box(te.index[0]), "TE"), te.iloc[0].epa)
    else: terow[t] = ("—", "—", 0.0)
rows.append(("TE", terow))
defr = {}
for t in TEAMS2:
    o = gp[gp.defteam == t]; gg = g[g.defteam == t]
    sacks = int(gg.sack.sum()); ints = int(gg.interception.sum()); fl = int(gg.fumble_lost.sum())
    fds = int(((gg.down == 4) & gg.play_type.isin(["pass", "run"]) & (gg.yards_gained < gg.ydstogo) & (gg.touchdown != 1)).sum())
    bits = [f"{sacks} sack{'s' if sacks!=1 else ''}"]
    if ints + fl: bits.append(f"{ints + fl} takeaway{'s' if ints + fl != 1 else ''}")
    if fds: bits.append(f"{fds} 4th-down stop{'s' if fds>1 else ''}")
    defr[t] = ("Defense", " · ".join(bits), -o.epa_h.sum())
rows.append(("DEF", defr))
kr = {}
for t in TEAMS2:
    f_ = g[(g.posteam == t) & (g.field_goal_attempt == 1)]
    mk = int((f_.field_goal_result == "made").sum()); xm = f_.fg_xmake.sum()
    k = f_.kicker_player_name.dropna()
    kr[t] = (nm_(k.iloc[0]) if len(k) else "Kicker", f"{mk} of {len(f_)} FG" + (f", long {int(f_[f_.field_goal_result=='made'].kick_distance.max())}" if mk else ""), 3 * (mk - xm))
rows.append(("K", kr))
edges = [abs(r[1][WIN][2] - r[1][LOSE][2]) for r in rows[:-2]]
star_i = int(np.argmax(edges))
import re as _re
def short(st):
    st = _re.sub(r" · sacked \d+×", "", st)
    st = _re.sub(r"^(\d+) of (\d+), ", r"\1/\2, ", st)
    st = st.replace(" carries, ", " car, ")
    st = _re.sub(r" \((\d+) tgt\)", "", st)
    parts = st.split(" · ")
    return parts[0] + (" · " + parts[1] if len(parts) > 1 and len(parts[0]) + len(parts[1]) < 34 else "")
rows = [(pn, {t: (v[0], short(v[1]), v[2]) for t, v in d.items()}) for pn, d in rows]
PB = [f'<div class="tr th"><span></span><span class="r" style="color:{COL[WIN]}">{NICK[WIN].upper()}</span><span class="r">EPA</span><span>EDGE</span><span>EPA</span><span style="color:{COL[LOSE]}">{NICK[LOSE].upper()}</span></div>']
for i, (posn, d) in enumerate(rows):
    a, b = d[WIN], d[LOSE]; diff = a[2] - b[2]; wn = WIN if diff > 0 else LOSE
    fit = lambda t: t.split(' · ')[0] if len(t) > 26 else t
    nfit = lambda n: (n.split(' + ')[0] + f" + {n.count(' + ')}") if len(n) > 17 and ' + ' in n and not n.split(' + ')[-1].isdigit() else n
    a = (nfit(a[0]),) + tuple(a[1:]); b = (nfit(b[0]),) + tuple(b[1:])
    a = (a[0], fit(a[1]), a[2]); b = (b[0], fit(b[1]), b[2])
    ea = f'<span class="ev r" style="color:{COL[WIN] if wn==WIN else MUTED};font-weight:{800 if wn==WIN else 500}">{sg(a[2])}</span>'
    eb = f'<span class="ev" style="color:{COL[LOSE] if wn==LOSE else MUTED};font-weight:{800 if wn==LOSE else 500}">{sg(b[2])}</span>'
    pill = f'<span class="pill" style="background:{COL[wn]}">{"◀ " if wn==WIN else ""}{abs(diff):.1f}{" ▶" if wn==LOSE else ""}</span>'
    star = '<i class="st">★</i>' if i == star_i else ""
    PB.append(f'<div class="tr{" hl" if i==star_i else ""}"><span class="tp">{star}{posn}</span>'
              f'<span class="r"><b style="color:{COL[WIN]}">{a[0]}</b><em>{a[1]}</em></span>{ea}{pill}{eb}'
              f'<span><b style="color:{COL[LOSE]}">{b[0]}</b><em>{b[1]}</em></span></div>')
pb_html = "".join(PB)
pos_edge = rows[star_i]
pe_diff = pos_edge[1][WIN][2] - pos_edge[1][LOSE][2]
hero.append((52 + abs(pe_diff) * 2, (f"+{abs(pe_diff):.0f}", f"{pos_edge[0]} EDGE", "Biggest gap at any position", WIN if pe_diff > 0 else LOSE)))

# ================================================================ SCATTER (vs. league: EPA percentile × win-prob-added percentile, both at position)
SW_, SH_ = 520, 236
L, R_, Tp, B = 24, 6, 4, 34
pts = PLY[(PLY.n >= 1)].copy()
pts["grp"] = [pgroup(p_, s_) for p_, s_ in zip(pts.pos, pts.side)]
def lpct(r, col="epa"):
    ref = LG[LG.grp == r.grp][col].values
    return float((ref < getattr(r, col)).mean() * 100 + .5 * (ref == getattr(r, col)).mean() * 100) if len(ref) else 50.0
pts["pct"] = [min(max(lpct(r), 1), 99) for r in pts.itertuples()]
pts["wpct"] = [min(max(lpct(r, "wpa"), 1), 99) for r in pts.itertuples()]
xs = lambda p_: L + p_ / 100 * (SW_ - L - R_)
pad_y = 20  # keep dots out of the quadrant-label bands
ys = lambda p_: Tp + pad_y + (100 - p_) / 100 * (SH_ - Tp - B - 2 * pad_y)
pts["x"] = [xs(v) for v in pts.pct]; pts["y"] = [ys(w) for w in pts.wpct]
quad = lambda p: ("T" if p.wpct >= 50 else "B") + ("R" if p.pct >= 50 else "L")
pts["q"] = [quad(p) for _, p in pts.iterrows()]
pts["mag"] = abs(pts.pct - 50) / 50 + abs(pts.wpct - 50) / 50
call = []
for t in TEAMS2:
    tt = pts[(pts.team == t) & (pts.grp != "OTHER")]; pick_ = []
    dd_ = tt[tt.side == "D"]
    for idx in [tt.wpa.idxmax(), tt.wpa.idxmin(), tt.epa.idxmax()] + ([dd_.wpa.idxmax()] if len(dd_) else []):
        if idx not in pick_: pick_.append(idx)
    for idx in tt.sort_values("mag", ascending=False).index:
        if len(pick_) >= 4: break
        if idx not in pick_: pick_.append(idx)
    call += pick_[:4]
for qd in ("TR", "BR", "TL", "BL"):
    if not any(pts.loc[c, "q"] == qd for c in call):
        cand_ = pts[(pts.q == qd) & (pts.mag > .3) & (pts.grp != "OTHER")]
        if len(cand_): call.append(cand_.mag.idxmax())
call += [c for c in STORY.get("scatter_call", []) if c in pts.index]
call = list(dict.fromkeys(call))
cp = pts.loc[call].copy()
xy = cp[["x", "y"]].values.copy()
for _ in range(80):
    moved = False
    for i in range(len(xy)):
        for j in range(i + 1, len(xy)):
            dx, dy = xy[j] - xy[i]; dd = (dx * dx + dy * dy) ** .5
            if dd < 14:
                push = (14 - dd) / 2 + .01; ux, uy = (dx / dd, dy / dd) if dd > 0 else (1, 0)
                xy[i] -= (ux * push, uy * push); xy[j] += (ux * push, uy * push); moved = True
    if not moved: break
cp["x"], cp["y"] = xy[:, 0], np.clip(xy[:, 1], Tp + pad_y, SH_ - B - pad_y)
sc = []
x0_, y0_ = xs(50), ys(50)
sc.append(f'<rect x="{L}" y="{Tp}" width="{SW_-L-R_}" height="{SH_-Tp-B}" fill="{INK}" fill-opacity=".03"/>')
sc.append(f'<line x1="{L}" x2="{SW_-R_}" y1="{y0_:.1f}" y2="{y0_:.1f}" stroke="{INK}" stroke-opacity=".5"/><line x1="{x0_:.1f}" x2="{x0_:.1f}" y1="{Tp}" y2="{SH_-B}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="4 3"/>')
for p_, t_, a_ in ((0, "WORST", "start"), (25, "", "middle"), (50, "AVG", "middle"), (75, "", "middle"), (100, "BEST", "end")):
    sc.append(f'<text x="{xs(p_):.1f}" y="{SH_-B+13}" text-anchor="{a_}" class="ax">{t_ or p_}</text>')
sc.append(f'<text x="{(L+SW_)/2:.0f}" y="{SH_-4}" text-anchor="middle" class="axt">PRODUCTION: EPA VS. EVERY 2026 GAME AT HIS POSITION →</text>')
sc.append(f'<text x="10" y="{(Tp+SH_-B)/2:.0f}" text-anchor="middle" class="axt" transform="rotate(-90 10 {(Tp+SH_-B)/2:.0f})">WIN PROB ADDED →</text>')
for x, y, a_, t in [(SW_-R_-6, Tp+13, "end", "STAR TURN"), (SW_-R_-6, SH_-B-6, "end", "EMPTY STATS"),
                    (L+6, Tp+13, "start", "BIG MOMENTS"), (L+6, SH_-B-6, "start", "ROUGH DAY")]:
    sc.append(f'<text x="{x}" y="{y}" text-anchor="{a_}" class="ql">{t}</text>')
lab_boxes = [(SW_-R_-80, Tp, SW_-R_, Tp+17), (SW_-R_-90, SH_-B-17, SW_-R_, SH_-B), (L, Tp, L+86, Tp+17), (L, SH_-B-17, L+82, SH_-B)]
def free(bx): return all(bx[2] < o[0] or bx[0] > o[2] or bx[3] < o[1] or bx[1] > o[3] for o in lab_boxes) and bx[0] > L and bx[2] < SW_ - R_ and bx[1] > Tp and bx[3] < SH_ - B
for pid, p in cp.iterrows():
    c = COL[p.team]
    if p.side == "D": sc.append(f'<rect x="{p.x-5:.1f}" y="{p.y-5:.1f}" width="10" height="10" transform="rotate(45 {p.x:.1f} {p.y:.1f})" fill="{c}" stroke="{PAPER}" stroke-width="1.2"/>')
    else: sc.append(f'<circle cx="{p.x:.1f}" cy="{p.y:.1f}" r="6" fill="{c}" stroke="{PAPER}" stroke-width="1.2"/>')
    lab_boxes.append((p.x - 7, p.y - 7, p.x + 7, p.y + 7))
for pid, p in cp.sort_values("mag", ascending=False).iterrows():
    pc_ = int(round(p.pct)); rk = f"top {100-pc_}%" if pc_ >= 50 else f"bottom {pc_}%"
    nmx = f"{last(p['name'])} <tspan class='rk'>{rk}</tspan>"; wt = len(last(p['name'])) * 7.1 + len(rk) * 5.9 + 4; own = (p.x - 7, p.y - 7, p.x + 7, p.y + 7)
    lab_boxes.remove(own)
    for dx, dy, an in ((10, 4, "start"), (-10, 4, "end"), (0, -11, "middle"), (0, 19, "middle"), (10, -9, "start"), (-10, -9, "end"), (10, 16, "start"), (-10, 16, "end"),
                       (0, -22, "middle"), (0, 30, "middle"), (-10, 26, "end"), (-10, -20, "end"), (10, 26, "start"), (10, -20, "start"), (-24, 4, "end"), (24, 4, "start")):
        x0 = p.x + dx if an == "start" else p.x + dx - wt if an == "end" else p.x - wt / 2
        bx = (x0, p.y + dy - 10, x0 + wt, p.y + dy + 3)
        if free(bx):
            lab_boxes.append(bx)
            if abs(dy) > 16 or abs(dx) > 12:
                lx_ = p.x + dx + (-3 if an == "start" else 3 if an == "end" else 0); ly_ = p.y + dy + (-12 if dy > 0 else 2) if abs(dy) > 16 else p.y
                sc.append(f'<line x1="{p.x:.1f}" y1="{p.y:.1f}" x2="{lx_:.1f}" y2="{ly_:.1f}" stroke="{COL[p.team]}" stroke-width="1"/>')
            sc.append(f'<text x="{p.x+dx:.1f}" y="{p.y+dy:.1f}" text-anchor="{an}" class="sn" fill="{COL[p.team]}">{nmx}</text>'); break
    lab_boxes.append(own)
scat_note = "Right = more EPA than usual at his position · up = more win prob added"
scat_svg = f'<svg viewBox="0 0 {SW_} {SH_}" width="{SW_}" height="{SH_}">{"".join(sc)}</svg>'

# ================================================================ THREE PHASES (percentiles vs league team games)
def team_games():
    rows_ = []
    for (gid, t), x in P.groupby(["game_id", "posteam"]):
        dbk = x[x.db]; runs = x[x.designed]; comp = dbk[dbk.complete_pass == 1]
        rows_.append({"game_id": gid, "team": t,
                      "o_pass": dbk.yards_gained.mean(), "o_ypc": runs.yards_gained.mean(), "o_yac": comp.yards_after_catch.mean(),
                      "o_edb": dbk.epa_h.mean(), "o_erun": runs.epa_h.mean(), "o_sr": x.succ.mean()})
    off = pd.DataFrame(rows_)
    rows_ = []
    for (gid, t), x in P.groupby(["game_id", "defteam"]):
        dbk = x[x.db]; runs = x[x.designed]
        rows_.append({"game_id": gid, "team": t, "d_sack": dbk.sack.mean(), "d_stuff": (runs.yards_gained <= 0).mean()})
    de = pd.DataFrame(rows_)
    to = D[(D.interception == 1) | (D.fumble_lost == 1)].groupby(["game_id", "defteam"]).size().rename("d_to").reset_index().rename(columns={"defteam": "team"})
    de = de.merge(to, on=["game_id", "team"], how="left").fillna({"d_to": 0})
    tp = (-D[(D.interception == 1) | (D.fumble_lost == 1)].epa_h).groupby([D.game_id, D.defteam]).sum().rename("d_topts").reset_index().rename(columns={"defteam": "team"})
    de = de.merge(tp, on=["game_id", "team"], how="left").fillna({"d_topts": 0})
    fgx = D[D.field_goal_attempt == 1].assign(m=lambda x: (x.field_goal_result == "made").astype(int))
    st = fgx.groupby(["game_id", "posteam"]).apply(lambda x: 3 * (x.m.sum() - x.fg_xmake.sum())).rename("s_fg").reset_index().rename(columns={"posteam": "team"})
    fs = D[D.down.notna() & D.posteam.notna()].groupby(["game_id", "fixed_drive"]).first().reset_index()
    fs["start"] = 100 - fs.yardline_100
    sfp = fs.groupby(["game_id", "posteam"]).start.mean().rename("s_fp").reset_index().rename(columns={"posteam": "team"})
    rt = D[((D.kickoff_attempt == 1) | (D.punt_attempt == 1)) & D.return_team.notna()].groupby(["game_id", "return_team"]).return_yards.sum().rename("s_ret").reset_index().rename(columns={"return_team": "team"})
    return off.merge(de, on=["game_id", "team"]).merge(sfp, on=["game_id", "team"], how="left").merge(st, on=["game_id", "team"], how="left").merge(rt, on=["game_id", "team"], how="left").fillna({"s_fg": 0, "s_ret": 0})
TG = team_games()
def pct(col, v, hb=True):
    s = TG[col].dropna(); p = (s < v).mean() + .5 * (s == v).mean(); return float(p if hb else 1 - p)
CT = {}
for t in TEAMS2:
    r = TG[(TG.game_id == GID) & (TG.team == t)].iloc[0]
    CT[t] = {k: (float(r[k]), pct(k, r[k])) for k in ["o_pass", "o_ypc", "o_yac", "o_edb", "o_erun", "o_sr", "d_sack", "d_stuff", "d_to", "d_topts", "s_fg", "s_fp", "s_ret"]}
groups = [("OFFENSE", [("EPA per dropback", "o_edb", lambda v: sg(v, 2)), ("EPA per designed run", "o_erun", lambda v: sg(v, 2)), ("Success rate", "o_sr", lambda v: f"{v*100:.0f}%")]),
          ("DEFENSE", [("Sack rate", "d_sack", lambda v: f"{v*100:.0f}%"), ("Run stuff rate", "d_stuff", lambda v: f"{v*100:.0f}%"), ("Points from takeaways", "d_topts", lambda v: f"{v:.1f}")]),
          ("SPECIAL TEAMS", [("FG points vs. expected", "s_fg", lambda v: sg(v, 1)), ("Avg. drive start", "s_fp", lambda v: f"own {v:.0f}"), ("Return yards", "s_ret", lambda v: f"{v:.0f}")])]
PW = 480; tx0, tx1 = 172, 446
pc = []
for pv in (0, 25, 50, 75, 100):
    xx = tx0 + pv / 100 * (tx1 - tx0)
    pc.append(f'<text x="{xx:.1f}" y="9" text-anchor="middle" class="pt">{pv}</text>')

yy = 8
for gname, mets in groups:
    yy += 17
    pc.append(f'<text x="0" y="{yy}" class="pg">{gname}</text><line x1="{tx0}" x2="{tx1}" y1="{yy-4}" y2="{yy-4}" stroke="{INK}" stroke-opacity=".15"/>')
    for lab, k, fmt in mets:
        yy += 21
        pc.append(f'<text x="0" y="{yy+4}" class="pl">{lab}</text>')
        pc.append(f'<line x1="{tx0}" x2="{tx1}" y1="{yy}" y2="{yy}" stroke="{INK}" stroke-opacity=".14" stroke-width="7" stroke-linecap="round"/>')
        for pv in (25, 50, 75):
            xx = tx0 + pv / 100 * (tx1 - tx0)
            pc.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{yy-(6 if pv==50 else 4)}" y2="{yy+(6 if pv==50 else 4)}" stroke="{INK}" stroke-opacity="{.45 if pv==50 else .2}"/>')
        ps = sorted([(CT[t][k][1], t) for t in TEAMS2])
        for j, (p, t) in enumerate(ps):
            xx = tx0 + p * (tx1 - tx0)
            left = (j == 0 and xx > tx0 + 34) or (j == 1 and xx > tx1 - 30)
            if j == 1 and left and abs(ps[0][0] - p) * (tx1 - tx0) < 50: left = False
            lx, an = (xx - 10, "end") if left else (xx + 10, "start")
            pc.append(f'<circle cx="{xx:.1f}" cy="{yy}" r="6.5" fill="{COL[t]}" stroke="{PAPER}" stroke-width="2"/>')
            pc.append(f'<text x="{lx:.1f}" y="{yy+4}" text-anchor="{an}" class="pv" fill="{COL[t]}" stroke="{PAPER}" stroke-width="4" paint-order="stroke">{fmt(CT[t][k][0])}</text>')
    yy += 2
pct_svg = f'<svg viewBox="0 0 {PW} {yy+8}" width="{PW}" height="{yy+8}">{"".join(pc)}</svg>'

# ================================================================ VERDICT
rng = np.random.default_rng(7)
ep = {t: gp[gp.posteam == t].epa_h.values for t in TEAMS2}
Nn = 20000
sims = {t: rng.choice(ep[t], size=(Nn, len(ep[t])), replace=True).sum(1) for t in TEAMS2}
DW = float((sims[WIN] > sims[LOSE]).mean())
offe = {t: gp[gp.posteam == t].epa_h.mean() for t in TEAMS2}
defe = {t: gp[gp.defteam == t].epa_h.mean() for t in TEAMS2}
ste = {t: CT[t]["s_fg"][0] + (CT[t]["s_fp"][0] - 25) * .08 for t in TEAMS2}
ph_w = {"OFFENSE": max(TEAMS2, key=lambda t: offe[t]), "DEFENSE": min(TEAMS2, key=lambda t: defe[t]), "SPECIAL TEAMS": max(TEAMS2, key=lambda t: ste[t])}
won = sum(v == WIN for v in ph_w.values())
auto_head = {3: f"{NICK[WIN]} won all three units.", 2: f"{NICK[WIN]} won two of three units.", 1: f"{NICK[WIN]} won one unit, and the scoreboard.", 0: f"{NICK[LOSE]} won every unit and still lost."}[won]
def ph_text(ph):
    w = ph_w[ph]; o = OPP[w]
    if ph == "OFFENSE":
        if abs(offe[w] - offe[o]) < .01: return f"Dead even: both offenses averaged {sg(offe[w],2)} EPA per play. {NICK[w]} by a hair."
        return f"{NICK[w]} averaged {sg(offe[w],2)} EPA per play to {NICK[o]}’ {sg(offe[o],2)}."
    if ph == "DEFENSE": return f"{NICK[w]} allowed {sg(defe[w],2)} EPA per play. {int(g[g.defteam==w].sack.sum())} sacks, {int(g[g.defteam==w].interception.sum()+g[g.defteam==w].fumble_lost.sum())} takeaways."
    return f"Field goals {sg(CT[w]['s_fg'][0])} points vs. expected; drives started at own {CT[w]['s_fp'][0]:.0f} vs. {CT[o]['s_fp'][0]:.0f}."
DFMT = {"o_edb": lambda d: f"{d:.2f}", "o_erun": lambda d: f"{d:.2f}", "o_sr": lambda d: f"{d*100:.0f}%", "d_topts": lambda d: f"{d:.1f}", "o_pass": lambda d: f"{d:.1f}", "o_ypc": lambda d: f"{d:.1f}", "o_yac": lambda d: f"{d:.1f}", "d_sack": lambda d: f"{d*100:.0f}%",
        "d_stuff": lambda d: f"{d*100:.0f}%", "d_to": lambda d: f"{d:.0f}", "s_fg": lambda d: f"{d:.1f}", "s_fp": lambda d: f"{d:.0f}", "s_ret": lambda d: f"{d:.0f}"}
PH = [f'<div class="qr th"><span></span><span class="r" style="color:{COL[WIN]}">{NICK[WIN].upper()}</span><span>EDGE</span><span style="color:{COL[LOSE]}">{NICK[LOSE].upper()}</span></div>']
gaps = {k: abs(CT[WIN][k][1] - CT[LOSE][k][1]) for _, mets in groups for _, k, _ in mets}
star_k = max(gaps, key=gaps.get)
for gname, mets in groups:
    PH.append(f'<div class="qr qg"><span>{gname}</span></div>')
    for lab, k, fmt in mets:
        if k == "s_fp": lab, fmt = "Avg. drive start (own yd)", (lambda v: f"{v:.0f}")
        va, vb = CT[WIN][k][0], CT[LOSE][k][0]; d = va - vb
        if fmt(va) == fmt(vb): pill = '<span class="pill" style="background:#8a8478">EVEN</span>'; wn = None
        else:
            wn = WIN if d > 0 else LOSE
            pill = f'<span class="pill" style="background:{COL[wn]}">{"◀ " if wn==WIN else ""}{DFMT[k](abs(d))}{" ▶" if wn==LOSE else ""}</span>'
        sa = f'color:{COL[WIN]};font-weight:800' if wn == WIN else f'color:{MUTED};font-weight:500'
        sb = f'color:{COL[LOSE]};font-weight:800' if wn == LOSE else f'color:{MUTED};font-weight:500'
        st_ = '<i class="st">★</i>' if k == star_k else ""
        PH.append(f'<div class="qr{" hl" if k==star_k else ""}"><span class="ql2">{st_}{lab}</span><span class="r qv" style="{sa}">{fmt(va)}</span>{pill}<span class="qv" style="{sb}">{fmt(vb)}</span></div>')
pct_svg = "".join(PH)
# season context: net EPA per play (offense minus defense allowed), league rank, last-10 trend
_gd = GAMES.set_index("game_id").gameday
_Ps = P[P.game_id.map(_gd) <= gm.gameday]
_off = _Ps.groupby("posteam").epa_h.mean(); _def = _Ps.groupby("defteam").epa_h.mean()
NET = (_off - _def).dropna().sort_values(ascending=False)
_pg = (_Ps.groupby(["posteam", "game_id"]).epa_h.mean().rename("o").reset_index().rename(columns={"posteam": "team"})
       .merge(_Ps.groupby(["defteam", "game_id"]).epa_h.mean().rename("d").reset_index().rename(columns={"defteam": "team"}), on=["team", "game_id"]))
_pg["net"] = _pg.o - _pg.d; _pg["gd"] = _pg.game_id.map(_gd)
def spark(t):
    v = _pg[_pg.team == t].sort_values("gd").net.values[-10:]
    if len(v) < 2: return ""
    lo_, hi_ = min(v.min(), -.3), max(v.max(), .3); W2, H2 = 92, 22
    xy_ = [(2 + i * (W2 - 4) / (len(v) - 1), 2 + (hi_ - x) / (hi_ - lo_) * (H2 - 4)) for i, x in enumerate(v)]
    z = 2 + hi_ / (hi_ - lo_) * (H2 - 4)
    return (f'<svg width="{W2}" height="{H2}" viewBox="0 0 {W2} {H2}"><line x1="0" x2="{W2}" y1="{z:.1f}" y2="{z:.1f}" stroke="{INK}" stroke-opacity=".3" stroke-dasharray="2 2"/>'
            f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in xy_)}" fill="none" stroke="{COL[t]}" stroke-width="2" stroke-linejoin="round"/>'
            f'<circle cx="{xy_[-1][0]:.1f}" cy="{xy_[-1][1]:.1f}" r="2.6" fill="{COL[t]}"/></svg>')
_ord = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
season_html = ('<div class="ssn"><div class="ssk">SEASON NET EPA/PLAY<span>rank of 32 · last 10 games</span></div>' +
               "".join(f'<div class="ssr"><b style="color:{COL[t]}">{t}</b><span class="ssv">{sg(NET[t], 2)}</span><span class="ssp">{_ord(int(list(NET.index).index(t)) + 1)}</span>{spark(t)}</div>' for t in TEAMS2) + '</div>')
phase_html = "".join(f'<div class="ph"><div class="pk">{ph}<span class="pe" style="background:{COL[ph_w[ph]]}">EDGE {ph_w[ph]}</span></div><div class="pt2">{STORY.get("phase",{}).get(ph) or ph_text(ph)}</div></div>' for ph in ("OFFENSE", "DEFENSE", "SPECIAL TEAMS"))
potg_id, potg_why = CR.pick_potg(PLY, CB, WIN); potg = PLY.loc[potg_id]
_lz = PLY[(PLY.team == LOSE) & (PLY.epa > 0) & (PLY.wpa > 0)]
best_loss = _lz.loc[_lz.imp.idxmax()] if len(_lz) else None
best_loss_html = (f'<div class="bl">Best in a loss: <b style="color:{COL[LOSE]}">{best_loss["name"]}</b>, {sg(best_loss.epa)} EPA, {sg(best_loss.wpa*100,0)}% win prob'
                  + (' · top impact in the game' if best_loss.imp > potg.imp else '') + '</div>') if best_loss is not None and best_loss.imp >= .6 * potg.imp else ""

potg_stat = STORY.get("potg_line") or fmt_line(box(potg_id), "QB" if potg.pos == "QB" else ("WR" if potg.side == "O" else "DEF"))
if potg.side == "D":
    dd_ = g[(g.interception_player_id == potg_id) | (g.sack_player_id == potg_id) | (g.half_sack_1_player_id == potg_id) | (g.half_sack_2_player_id == potg_id)]
    bits_ = []
    if (dd_.interception_player_id == potg_id).sum(): bits_.append(f"{int((dd_.interception_player_id == potg_id).sum())} INT")
    sk_ = (dd_.sack_player_id == potg_id).sum() + .5 * ((dd_.half_sack_1_player_id == potg_id).sum() + (dd_.half_sack_2_player_id == potg_id).sum())
    if sk_: bits_.append(f"{sk_:g} sack{'s' if sk_ != 1 else ''}")
    potg_stat = STORY.get("potg_line") or (" · ".join(bits_) if bits_ else "key stops")
def wcol(t):
    x = PLY[PLY.team == t].sort_values("wpa", ascending=False)
    x = x[x.wpa.abs() >= .0005]
    top = x.head(3); bot = x.tail(3).iloc[::-1]
    shown = list(top["name"]) + list(bot["name"])
    def disp(n):
        l_ = last(n)
        return (n.split(" ")[0][0] + ". " + l_) if sum(last(m) == l_ for m in shown) > 1 else l_
    it = lambda r: f'<span class="wi"><b>{disp(r["name"])}</b> <i>{r["pos"]}</i> <em style="color:{COL[t] if r.wpa>0 else MUTED}">{sg(r.wpa*100, 0 if abs(r.wpa) >= .01 else 1)}%</em></span>'
    pad = lambda n: '<span class="wi"></span>' * (3 - n)
    return (f'<div class="wl"><span class="wk" style="color:{COL[t]}">{t} ▲</span>' + "".join(it(r) for _, r in top.iterrows()) + pad(len(top)) + '</div>' +
            f'<div class="wl"><span class="wk" style="color:{MUTED}">{t} ▼</span>' + "".join(it(r) for _, r in bot.iterrows()) + pad(len(bot)) + '</div>')
wtab_html = wcol(WIN) + wcol(LOSE)

# ================================================================ RARITY METER (this game vs. every game since 2022)
GT = pd.read_pickle(ROOT / "data/game_table.pkl")
me_ = GT[GT.game_id == GID].iloc[0]
lowrow = gw.iloc[1:].w.idxmin() if len(gw) > 1 else gw.index[0]
lr = gw.loc[lowrow]; low_v = float(lr.w)
lr_score = f"{int(lr.total_away_score)}–{int(lr.total_home_score)}" if AWAY else ""
fav = HOME if me_.spread > 0 else AWAY
cands = []
def share_of(col, v, low_rare):
    vals = GT[col].values
    return ((vals <= v + 1e-12).mean() if low_rare else (vals >= v - 1e-12).mean()), vals
if me_.winner_pre < .5:
    sh_, vals = share_of("winner_pre", me_.winner_pre, True)
    cands.append(("UPSET", sh_, vals, me_.winner_pre, True, f"{NICK[WIN]} won with a {me_.winner_pre*100:.0f}% pregame chance. Only {sh_*100:.0f}% of games were bigger upsets."))
sh_, vals = share_of("off_line", me_.off_line, False)
line_txt = f"Line: {NICK[fav]} by {abs(me_.spread):g}" if me_.spread != 0 else "Line: pick’em"
cands.append(("VS. THE SPREAD", sh_, vals, me_.off_line, False, f"{line_txt}. Final: {NICK[WIN]} by {abs(HS-AS)}. Missed by {me_.off_line:.0f}; {sh_*100:.0f}% of games missed by that much."))
if low_v < me_.winner_pre - .05:
    sh_, vals = share_of("winner_low_ingame", low_v, True)
    cands.append(("COMEBACK", sh_, vals, low_v, True, f"{NICK[WIN]} fell to {low_v*100:.0f}% ({qlab(lr)}). Only {sh_*100:.0f}% of winners came back from that low."))
if me_.flips >= 1:
    sh_, vals = share_of("flips", me_.flips, False)
    cands.append(("BACK-AND-FORTH", sh_, vals, me_.flips, False, f"The favorite in win chance changed {int(me_.flips)} times. {sh_*100:.0f}% of games flipped that often."))
if me_.margin >= 14:
    sh_, vals = share_of("margin", me_.margin, False)
    cands.append(("BLOWOUT", sh_, vals, me_.margin, False, f"Won by {int(me_.margin)}. {sh_*100:.0f}% of games were decided by that much or more."))
sh_, vals = share_of("total", me_.total, False)
cands.append(("SHOOTOUT", sh_, vals, me_.total, False, f"{int(me_.total)} combined points. {sh_*100:.0f}% of games scored that many."))
sh2, vals2 = share_of("total", me_.total, True)
cands.append(("DEFENSIVE SLOG", sh2, vals2, me_.total, True, f"Just {int(me_.total)} combined points. {sh2*100:.0f}% of games scored that few."))
cands = sorted(cands, key=lambda c: c[1])[:4]
DARKT = min(TEAMS2, key=lambda t_: lum(hx(COL[t_])))
rm_cells = []
for lab, share, vals, v, low_rare, sent in cands:
    lo_, hi_ = np.percentile(vals, 1), np.percentile(vals, 99)
    sx = lambda x: 4 + (min(max(x, lo_), hi_) - lo_) / max(hi_ - lo_, 1e-9) * 222
    sx_ = (lambda x: 226 - (sx(x) - 4)) if low_rare else sx
    ticks = "".join(f'<line x1="{sx_(x):.1f}" x2="{sx_(x):.1f}" y1="4" y2="18" stroke="{INK}" stroke-opacity=".07"/>' for x in vals)
    mk = f'<line x1="{sx_(v):.1f}" x2="{sx_(v):.1f}" y1="0" y2="22" stroke="{COL[WIN]}" stroke-width="3"/>'
    hot = share <= .1
    big_ = f"Top {max(1, round(share*100))}%" if share < .5 else "Typical"
    rm_cells.append(f'''<div class="rmc"><div class="rmk">{lab} <span class="rmv" style="color:{COL[WIN] if hot else INK}">{big_}</span></div>
<svg width="230" height="22" viewBox="0 0 230 22">{ticks}{mk}</svg>
<div class="rms" style="color:{COL[WIN] if hot else COL[DARKT]}">{sent}</div></div>''')
rarity_html = "".join(rm_cells)

# ================================================================ HEADER bits
qsc = {}
for t, col in ((HOME, "total_home_score"), (AWAY, "total_away_score")):
    vals, prev = [], 0
    for q in range(1, int(g.qtr.max()) + 1):
        x = g[g.qtr <= q][col].dropna(); cur = int(x.iloc[-1]) if len(x) else prev
        vals.append(cur - prev); prev = cur
    vals[-1] += SC[t] - prev
    qsc[t] = vals
qh = "".join(f"<th>{q if q<=4 else 'OT'}</th>" for q in range(1, len(qsc[HOME]) + 1))
lines_html = f'''<table class="ls"><tr><th></th>{qh}<th>T</th></tr>
<tr><td style="color:{COL[AWAY]}">{AWAY}</td>{''.join(f'<td>{v}</td>' for v in qsc[AWAY])}<td class="t">{AS}</td></tr>
<tr><td style="color:{COL[HOME]}">{HOME}</td>{''.join(f'<td>{v}</td>' for v in qsc[HOME])}<td class="t">{HS}</td></tr></table>'''
def _cond():
    bits = [f"Week {int(gm.week)}", str(gm.stadium)]
    try:
        hh, mm = map(int, str(gm.gametime).split(":")); bits.append(f"{(hh-1)%12+1}:{mm:02d} {'PM' if hh>=12 else 'AM'} ET kickoff")
    except Exception: pass
    if str(gm.get("roof", "")) in ("dome", "closed"): bits.append("indoors")
    elif pd.notna(gm.get("temp")): bits.append(f"{int(gm.temp)}°F" + (f", wind {int(gm.wind)} mph" if pd.notna(gm.get("wind")) else ""))
    return " · ".join(bits)
cond_s = _cond()
allg = pd.concat([pd.read_csv(ROOT / "data/scores_1920_1998.csv")[["home_score", "away_score"]], GAMES[GAMES.home_score.notna()][["home_score", "away_score"]]])
hi = allg[["home_score", "away_score"]].max(axis=1); lo = allg[["home_score", "away_score"]].min(axis=1)
nscore = int(((hi == max(HS, AS)) & (lo == min(HS, AS))).sum())
sgm = f"★ SCORIGAMI · FIRST {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920" if nscore <= 1 else f"NO SCORIGAMI · {nscore}{'th' if nscore%100 not in (1,2,3,21,22,23) else {1:'st',2:'nd',3:'rd'}[nscore%10]} {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920".upper()
# individual performances & fallbacks
for col, idc, thr, lab in (("receiving_yards", "receiver_player_id", 120, "RECEIVING YARDS"), ("rushing_yards", "rusher_player_id", 100, "RUSHING YARDS"), ("passing_yards", "passer_player_id", 320, "PASSING YARDS")):
    t_ = g.groupby(idc)[col].sum()
    if len(t_) and t_.max() >= thr:
        pid = t_.idxmax(); tm = g[g[idc] == pid].posteam.iloc[0]
        hero.append((40 + t_.max() / 10, (f"{int(t_.max())}", f"{last(full(pid)).upper()} {lab}", fmt_line(box(pid), "WR" if col == "receiving_yards" else "RB" if col == "rushing_yards" else "QB"), tm)))
sk = pd.concat([g.sack_player_id.dropna(), g.half_sack_1_player_id.dropna(), g.half_sack_2_player_id.dropna()])
if len(sk):
    cnt = g.sack_player_id.value_counts().add(.5 * pd.concat([g.half_sack_1_player_id, g.half_sack_2_player_id]).value_counts(), fill_value=0)
    if cnt.max() >= 2.5:
        pid = cnt.idxmax(); tm = g[(g.sack_player_id == pid) | (g.half_sack_1_player_id == pid) | (g.half_sack_2_player_id == pid)].defteam.iloc[0]
        hero.append((60 + cnt.max(), (f"{cnt.max():g}", f"SACKS FOR {last(full(pid)).upper()}", "", tm)))
hero.append((30 + abs(DW - .5) * 40, (f"{DW*100:.0f}%", "DESERVE-TO-WIN", f"{NICK[WIN]} play this game out {DW*100:.0f} times in 100", WIN)))
hero.append((25, (f"{won}/3", "PHASES WON", f"by the {NICK[WIN]}", WIN)))
if abs(sw.hwpa) < .2: hero.append((20, (f"{abs(sw.hwpa)*100:.0f}%", "BIGGEST SWING ON ONE SNAP", ptitle(sw, True), HOME if sw.hwpa > 0 else AWAY)))
if nscore <= 1: hero.append((200, (f"{max(HS,AS)}–{min(HS,AS)}", "SCORIGAMI", "First time this final score has happened (NFL and AFL since 1920)", WIN)))
hero = [h for _, h in sorted(hero, key=lambda x: -x[0])]
hero = [tuple(h) for h in STORY.get("hero", [])] or hero[:4]
hero_html = "".join(f'<div class="hc"><div class="hn" style="color:{COL[c]}">{n}</div><div><div class="hk">{k}</div><div class="hs">{s}</div></div></div>' for n, k, s, c in hero[:4])
date_s = pd.to_datetime(gm.gameday).strftime("%A, %B %-d, %Y")
headline = (f'<span class="w" style="color:{COL[WIN]}">{NICK[WIN]} {SC[WIN]}</span>, <span style="color:{COL[LOSE]}">{NICK[LOSE]} {SC[LOSE]}</span>')
sp_ = float(gm.spread_line); fav_ = HOME if sp_ > 0 else AWAY; dog_ = OPP[fav_]
res_fav = SC[fav_] - SC[dog_]
cov_ = (fav_ if res_fav > abs(sp_) else dog_ if res_fav < abs(sp_) else None)
ats_ = f"{NICK[cov_]} covered by {abs(res_fav - abs(sp_)):g}" if cov_ else "Push"
su_ = "upset" if SC[dog_] > SC[fav_] else "favorite won"
vline = (f"<b>Pregame line:</b> {NICK[fav_]} −{abs(sp_):g}" if sp_ else "<b>Pregame line:</b> Pick’em") + (f" · Over/under {float(gm.total_line):g} ({'over' if HS + AS > gm.total_line else 'under' if HS + AS < gm.total_line else 'push'}, {HS+AS} scored)" if pd.notna(gm.total_line) else "") + f" · <b>{ats_}</b> ({su_})"
kicker = STORY.get("kicker", f"{hero[0][0]} {hero[0][1]}".upper() if hero else f"{NICK[WIN].upper()} WIN")
deck = STORY.get("deck", "")

import sys as _s; _s.path.insert(0, str(ROOT.parent)); from brand import brand_html, masthead_html
BRAND = brand_html(36, sport="football", word=21)
MAST = masthead_html('football')
# ================================================================ HTML
html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1200px;height:1500px;background:{PAPER};color:{INK};font-family:Inter,sans-serif;padding:20px 48px 0;position:relative}}
table,.chip,.sl{{font-variant-numeric:tabular-nums}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-start}}
.kick{{font-weight:800;letter-spacing:.14em;font-size:13px;color:{ACCENT};margin:2px 0 6px}}
h1{{font-family:Lora,serif;font-weight:700;font-size:48px;line-height:1}} h1 .w{{font-style:italic}}
.meta{{text-align:right;display:flex;flex-direction:column;align-items:flex-end;gap:4px}} .dline{{position:absolute;left:0;right:0;top:37px;text-align:center;font-family:Lora,serif;font-size:19px;font-weight:700;pointer-events:none}} .cond{{font-size:13px;color:{INK};margin-top:4px}}
.sub{{font-size:13px;color:{INK};font-weight:600}}
.ls{{border-collapse:collapse;font-size:17px;margin-left:auto;line-height:1.25}} .ls th{{color:{MUTED};font-weight:700;padding:0 8px;font-size:11.5px}}
.ls td{{padding:0 8px;text-align:center}} .ls td:first-child{{font-weight:800;text-align:left;padding-left:0}} .ls .t{{font-weight:800;border-left:1px solid {INK}33}}
.sgm{{font-size:12px;font-weight:800;letter-spacing:.1em;color:{INK}}} .sgm.yes{{color:{ACCENT}}}
.dbl{{border-top:3px solid {INK};border-bottom:1px solid {INK};height:7px;margin:10px 0 10px}}
.deck{{font-family:Lora,serif;font-style:italic;font-size:18px;line-height:1.35}}
.hero{{display:grid;grid-template-columns:repeat(4,1fr);margin-top:10px;border-top:1px solid {INK}40;border-bottom:1px solid {INK}40}}
.hc{{display:flex;gap:12px;align-items:center;padding:5px 14px;border-left:1px solid {INK}22}} .hc:first-child{{border-left:0;padding-left:0}}
.hn{{white-space:nowrap;font-family:Lora,serif;font-weight:700;font-size:34px;line-height:.95;letter-spacing:-.02em}}
.hk{{font-size:12.5px;font-weight:800;letter-spacing:.08em;line-height:1.2}} .hs{{font-size:12.5px;color:{INK};line-height:1.3;margin-top:2px}}
.sec{{border:1px solid {INK}40;border-top:4px solid {INK};background:#F8F4EC;margin-top:14px;padding:8px 14px 10px}} .sec svg{{max-width:100%;height:auto;display:block}}
.sh{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px;gap:14px}}
.sh h2{{font-weight:800;letter-spacing:.12em;font-size:12.5px;white-space:nowrap}} .sh span{{font-size:11.5px;color:{INK};text-align:right;line-height:1.3}}
svg text.ax{{font:600 10px Inter;fill:{MUTED};letter-spacing:.05em}} svg text.side{{font:800 10px Inter;letter-spacing:.12em}}
svg text.seg{{font:700 9px Inter}} svg text.at{{font:800 10.5px Inter;letter-spacing:.04em}} svg text.as{{font:500 10px Inter;fill:{INK}}}
svg text.lt{{font:500 11.5px Inter;fill:{INK}}} svg text.lv{{font:700 15px Lora}} svg text.ld{{font-family:Inter;font-size:12.5px}}
svg text.axt{{font:800 10.5px Inter;fill:{MUTED};letter-spacing:.08em}} svg text.ql{{font:800 10.5px Inter;fill:{INK};fill-opacity:.55;letter-spacing:.12em}}
svg text.sn{{font:700 12px Inter;paint-order:stroke;stroke:#F8F4EC;stroke-width:3px;stroke-linejoin:round}} svg text.sn tspan.rk{{font-weight:500;font-size:10.5px}} svg text.axd{{font:800 10px Inter;fill:{INK};letter-spacing:.08em}}
svg text.pt{{font:700 9.5px Inter;fill:{MUTED};letter-spacing:.08em}} svg text.pg{{font:800 11px Inter;fill:{ACCENT};letter-spacing:.12em}}
svg text.pl{{font:600 12px Inter;fill:{INK}}} svg text.pv{{font:800 11px Inter}}
.top{{display:grid;grid-template-columns:1fr 340px;gap:14px}}
.mid2{{display:grid;grid-template-columns:640px 432px;gap:32px}}
.cap{{font-size:11.5px;line-height:1.38;margin-top:6px}} .cap b{{font-weight:800}}
.dr{{display:grid;grid-template-columns:1fr 300px 1fr;gap:10px;align-items:center;padding:3px 6px;border-bottom:1px solid {INK}14}} .dr:last-child{{border-bottom:0}} .dr.hl{{background:{INK}0a}}
.dn{{display:flex;flex-direction:column;min-width:0}} .dn .sl{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .dn.r{{text-align:right}} .dm{{text-align:center}} .dp{{font-size:10px;font-weight:800;letter-spacing:.1em;line-height:1.1}} .dp b{{letter-spacing:.02em;margin-left:4px}} .st{{color:{ACCENT};margin-right:4px}}
svg text.dv{{font:800 11.5px Inter}}
.tr{{display:grid;grid-template-columns:34px 1fr 44px 60px 44px 1fr;gap:8px;align-items:center;padding:5px 4px;border-bottom:1px solid {INK}14}} .tr:last-child{{border-bottom:0}} .tr.hl{{background:{INK}0b}}
.tr.th{{height:26px;align-items:end;font-size:10px;font-weight:800;letter-spacing:.1em;color:{MUTED};padding:0 4px 4px;border-bottom:1.5px solid {INK}}} .tr .r{{text-align:right}}
.tr b{{font-family:Lora,serif;font-size:15px;display:block;line-height:1.1}} .tr em{{font-style:normal;font-size:11px;color:{INK};display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .tr>span{{min-width:0}} .tr b{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.tp{{font-size:11px;font-weight:800;letter-spacing:.1em}} .st{{font-style:normal;color:{ACCENT};margin-right:3px}} .ev{{font-size:15px;font-variant-numeric:tabular-nums}}
.pill{{justify-self:center;color:{PAPER};font-size:11.5px;font-weight:800;padding:3px 7px;border-radius:10px;white-space:nowrap;font-variant-numeric:tabular-nums}}
.qr{{display:grid;grid-template-columns:34px 1fr 44px 60px 44px 1fr;gap:8px;align-items:center;padding:1px 4px;border-bottom:1px solid {INK}14}} .qr.hl{{background:{INK}0b}}
.qr>.ql2{{grid-column:1/3}} .qr>*:nth-child(2){{grid-column:3}}
.qr.th{{height:22px;align-items:end;font-size:10px;font-weight:800;letter-spacing:.1em;color:{MUTED};padding:0 4px 4px;border-bottom:1.5px solid {INK}}} .qr.th>span:first-child{{grid-column:1/3}} .qr .r{{text-align:right}}
.qr.th>span{{white-space:nowrap}} .qr.th>span:nth-child(3){{text-align:center}}
.ql2{{font-size:12.5px;font-weight:600;white-space:nowrap}} .qv{{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.qr.qg{{padding:4px 4px 1px;border-bottom:0}} .qr.qg>span{{grid-column:3/6;text-align:center;font-size:10.5px;font-weight:800;letter-spacing:.14em;color:{ACCENT};white-space:nowrap}}
.mx{{display:grid;grid-template-columns:1fr 2px 1fr;gap:16px}} .mx .dv{{background:{INK};margin:-2px 0}} .sc svg{{width:100%!important;height:auto}} .sct{{height:26px;display:flex;align-items:flex-end;font-size:12.5px;font-weight:800;letter-spacing:.12em;color:{INK};padding-bottom:3px;border-bottom:1.5px solid {INK}}} .scn{{font-size:11px;color:{INK};line-height:1.35;margin:4px 0 2px}} .scn i{{font-style:normal;font-weight:700}}
.pr{{display:grid;grid-template-columns:1fr 46px 104px 46px 1fr;align-items:center;gap:8px;padding:3px 0;border-bottom:1px solid {INK}1a}} .pr:last-child{{border-bottom:0}}
.pr.hl{{background:{INK}0d}}
.pn{{display:flex;flex-direction:column}} .pn.r{{text-align:right}}
.nm{{font-family:Lora,serif;font-weight:700;font-size:15px;line-height:1.1}} .sl{{font-size:10.5px;color:{INK};font-weight:500;line-height:1.25}}
.chip{{text-align:center;font-weight:800;font-size:14px;padding:4px 0;border:1.5px solid var(--c);color:var(--c)}} .chip.w{{background:var(--c);color:{PAPER}}}
.mid{{text-align:center}} .pos{{font-size:10px;font-weight:800;letter-spacing:.1em;line-height:1.3;white-space:nowrap}} .edge{{font-size:10px;font-weight:800}}
.star{{display:block;font-size:8.5px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}}
.leg{{display:flex;gap:12px;font-size:11px;color:{MUTED};margin-top:2px}} .leg i{{display:inline-block;width:9px;height:9px;border-radius:50%;background:{INK}99;margin-right:4px;vertical-align:-1px}}
.leg i.d{{border-radius:0;transform:rotate(45deg);background:none;border:1.8px solid {INK}99;width:8px;height:8px}}
.two{{display:grid;grid-template-columns:550px 1fr;gap:14px}} .two>.sec:last-child{{display:flex;flex-direction:column}} .two>.sec:last-child .ph{{flex:1;align-content:center}} .potg2{{margin-top:6px}}
.verdict{{font-family:Lora,serif;font-weight:700;font-size:20px;line-height:1.1}}
.meter{{margin-top:8px}} .mk{{display:flex;justify-content:space-between;font-size:10.5px;font-weight:800;letter-spacing:.1em}}
.mbar{{display:flex;height:22px;margin-top:3px}} .mbar div{{display:flex;align-items:center;padding:0 8px;color:{PAPER};font-weight:800;font-size:13px;overflow:hidden;white-space:nowrap}}
.mnote{{font-size:11px;color:{MUTED};margin-top:4px}}
.ph{{display:grid;grid-template-columns:104px 1fr;gap:10px;align-items:start;padding:4px 0;border-top:1px solid {INK}22}} .ph:first-of-type{{margin-top:8px}}
.pk{{font-size:10.5px;font-weight:800;letter-spacing:.1em;display:flex;flex-direction:column;gap:2px;align-items:flex-start}} .pe{{color:{PAPER};font-size:9.5px;padding:1px 6px;letter-spacing:.08em}}
.pt2{{font-size:13px;line-height:1.4}}
.potg{{display:flex;gap:12px;align-items:center;padding-top:6px;border-top:1px solid {INK}33}}
.potg .big{{font-family:Lora,serif;font-weight:700;font-size:32px;line-height:1}}
.potg .k{{font-size:10px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .potg .n{{font-family:Lora,serif;font-weight:700;font-style:italic;font-size:18px}}
.potg .s{{font-size:11.5px;color:{MUTED};line-height:1.35}}
.wtab{{margin-top:6px;padding-top:7px;border-top:1px solid {INK}33}} .wh{{display:flex;justify-content:space-between;align-items:baseline;font-size:10.5px;font-weight:800;letter-spacing:.1em;color:{ACCENT}}}
.wst{{font-size:11.5px;color:{INK};letter-spacing:0;font-weight:500}}
.wgrid{{margin-top:4px}} .wl{{display:flex;gap:8px;font-size:11.5px;line-height:1.45;white-space:nowrap;border-bottom:1px solid {INK}14}} .wk{{width:44px;flex:none;font-weight:800;font-size:11px;letter-spacing:.04em}}
.wi{{flex:1;white-space:nowrap}} .wi i{{font-style:normal;color:{MUTED};font-size:10px}} .wi em{{font-style:normal;font-weight:800;font-variant-numeric:tabular-nums}} .wnote{{font-size:10px;color:{MUTED};margin-top:4px}}
.wt{{font-size:10px;font-weight:800;letter-spacing:.1em;padding:3px 0 2px;border-bottom:1px solid {INK}22}}
.wr{{display:grid;grid-template-columns:1fr 34px 46px;font-size:12px;line-height:1.5}} .wr .p{{color:{MUTED};font-size:10.5px}} .wr .v{{text-align:right;font-weight:800;font-variant-numeric:tabular-nums}}
.top>.sec:last-child{{display:flex;flex-direction:column}} .pbw{{flex:1;display:flex;flex-direction:column;justify-content:space-between}} .klist{{margin-top:4px;flex:1;display:flex;flex-direction:column;justify-content:space-between}} .kr{{display:grid;grid-template-columns:20px 1fr auto;gap:6px;align-items:baseline;font-size:12px;line-height:1.3;padding:3px 0;border-top:1px solid {INK}18}}
.kn{{width:16px;height:16px;border-radius:50%;background:{INK};color:{PAPER};font-size:10px;font-weight:800;display:inline-flex;align-items:center;justify-content:center}} .kc{{white-space:nowrap;color:{MUTED};font-variant-numeric:tabular-nums}} .kc b{{color:{INK}}}
svg text.znum{{font:800 9.5px Inter;fill:{PAPER}}}
.rm{{display:grid;grid-template-columns:repeat(4,1fr);gap:0 24px}} .rmc{{display:flex;flex-direction:column}}
.rmk{{font-size:10.5px;font-weight:800;letter-spacing:.12em;color:{MUTED};display:flex;justify-content:space-between;align-items:baseline}} .rmv{{font-family:Lora,serif;font-weight:700;font-size:19px;letter-spacing:0;white-space:nowrap}} .rms{{font-size:11.5px;font-weight:500;line-height:1.3;margin-top:1px}}
svg text.rmt{{font:600 8px Inter;fill:{MUTED};letter-spacing:.06em}}
 .kr{{grid-template-columns:24px 1fr auto;font-size:13px;padding:6px 0;align-items:center}} .kq{{font-size:12px;font-weight:800;color:{INK};margin-right:6px}} .kn{{width:20px;height:20px;font-size:11px}}
.potg2{{margin-top:8px;border-top:1px solid {INK}33;padding-top:7px}} .pk2{{font-size:10.5px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .pk2 span{{color:{MUTED};font-weight:600;letter-spacing:.02em;margin-left:6px}}
.pg2{{display:flex;justify-content:space-between;align-items:center;border-left:5px solid var(--c);padding:3px 0 3px 10px;margin-top:3px;background:{INK}08}}
.pn2{{font-family:Lora,serif;font-weight:700;font-style:italic;font-size:23px;color:var(--c);line-height:1.1}} .ps2{{font-size:12px;color:{INK}}}
.ssn{{margin-top:6px;border-top:1.5px solid {INK};padding-top:5px;display:flex;align-items:center;justify-content:space-between;gap:14px}} .ssk{{white-space:nowrap;line-height:1.15;font-size:9.5px!important}} .ssk span{{display:block;margin-left:0!important;font-size:10.5px!important}} .ssk{{font-size:10.5px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .ssk span{{color:{INK};font-weight:500;letter-spacing:0;margin-left:6px;font-size:11px}}
.ssr{{display:inline-flex;align-items:center;gap:7px;font-size:14px}} .ssr b{{font-weight:800}} .ssv{{font-weight:800;font-variant-numeric:tabular-nums}} .ssp{{font-size:12px}}
.bl{{font-size:11.5px;margin-top:4px;color:{INK}}} .bl b{{font-weight:800}}
.pc2{{display:flex;gap:6px;padding-right:8px}} .pc2 div{{background:var(--c);color:{PAPER};text-align:center;padding:4px 9px;min-width:62px}} .pc2 b{{display:block;font-size:17px;line-height:1.1}} .pc2 span{{font-size:9px;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap}}
.vline{{font-size:14px;color:{INK};margin-top:8px}} .vline b{{font-weight:800}}
.foot{{align-items:center;position:absolute;bottom:8px;left:48px;right:48px;display:flex;justify-content:space-between;gap:24px;font-size:9.2px;color:{MUTED};line-height:1.4;border-top:1px solid {INK}44;padding-top:6px}}
</style></head><body>
{MAST}<div class="dline">{date_s}</div><div class="hdr"><div><div class="kick">{kicker}</div><h1>{headline}</h1><div class="vline">{vline}</div><div class="cond">{cond_s}</div></div>
<div class="meta"><div class="sgm{' yes' if nscore <= 1 else ''}">{sgm}</div>{lines_html}<div class="sub">{HOME} {rec(HOME)} · {AWAY} {rec(AWAY)}</div></div></div>
<div class="dbl"></div>
<p class="deck">{deck}</p>
<div class="hero">{hero_html}</div>
<div class="top">
 <div class="sec"><div class="sh"><h2>HOW IT SWUNG</h2><span>{NICK[HOME]} win chance after every play · numbered plays explained at right · drives below</span></div>{wp_svg}{strip_svg}</div>
 <div class="sec"><div class="sh"><h2>{tp_title}</h2><span>{NICK[WIN]} {'lead' if rout else 'win chance'}: before → after</span></div>{stand_svg}<p class="cap">{tp_cap}</p></div>
</div>
<div class="sec"><div class="sh"><h2>RARITY METER</h2><span>How unusual this game was, vs. all {len(GT):,} decided games since 2022 · each tick is one game · rarer to the right</span></div><div class="rm">{rarity_html}</div></div>
<div class="sec"><div class="sh"><h2>THE MATCHUPS</h2></div>
 <div class="mx"><div class="pbw">{pb_html}</div><div class="dv"></div>
  <div class="sc"><div class="sct">WHO WON IT</div><div class="scn">EPA = expected points added · arrows = side that won · ★ biggest edge<br>{scat_note} · <i>●</i> offense <i>◆</i> defense</div>{scat_svg}</div></div></div>
<div class="two">
 <div class="sec"><div class="sh"><h2>UNIT BY UNIT</h2><span>Success = snap with positive EPA · ★ biggest edge</span></div>{pct_svg}{season_html}</div>
 <div class="sec"><div class="sh"><h2>THE VERDICT</h2></div>
  <div class="verdict">{STORY.get("verdict", auto_head)}</div>
  <div class="meter"><div class="mk"><span style="color:{COL[WIN]}">{NICK[WIN].upper()}</span><span>DESERVE-TO-WIN METER</span><span style="color:{COL[LOSE]}">{NICK[LOSE].upper()}</span></div>
   <div class="mbar"><div style="width:{max(DW,.08)*100:.0f}%;background:{COL[WIN]}">{DW*100:.0f}%</div><div style="width:{max(1-DW,.08)*100:.0f}%;background:{COL[LOSE]};justify-content:flex-end">{(1-DW)*100:.0f}%</div></div>
   </div>
  {phase_html}
  <div class="potg2" style="--c:{COL[potg.team]}"><div class="pk2">★ PLAYER OF THE GAME <span>most impact for the winner: EPA + win prob added</span></div>
   <div class="pg2"><div><div class="pn2">{potg['name']}</div><div class="ps2">{potg_stat}</div></div>
   <div class="pc2"><div><b>{sg(potg.wpa*100,0)}%</b><span>win prob</span></div><div><b>{sg(potg.epa)}</b><span>EPA</span></div></div></div>{best_loss_html}</div>
 </div>
</div>
<div class="foot">
 <div><b>EPA</b> = points a play was worth vs. an average play from the same down, distance and spot (house model, 2022–25 data). <b>Win prob.</b>: nflverse Vegas-adjusted. A receiver pays only an incompletion’s cost on an interception; the QB pays the rest. <b>Player of the Game</b> = winner’s best EPA (garbage time ¼) + win prob. added. Deserve-to-win = 20,000 replays of each offense’s snaps.</div>
 <div style="text-align:right;white-space:nowrap">Data: nflverse · FiveThirtyEight · ESPN<br>Ranks: {NG} decided 2026 games · Scorigami since 1920</div>
</div>
</body></html>'''
OUT = ROOT.parent / f"graphics/nfl/{gm.gameday}/NFL Recap {AWAY} at {HOME}"; OUT.parent.mkdir(parents=True, exist_ok=True)
HT = ROOT / "raw/html" / f"{GID}.html"; HT.parent.mkdir(parents=True, exist_ok=True)
HT.write_text(html)
from playwright.async_api import async_playwright
TIERS = ["", ".deck{font-size:16.5px!important} .pt2{font-size:12px!important}",
         ".hc{padding:3px 14px!important} .kr{padding:3px 0!important} .wl{line-height:1.3!important}",
         ".sec{margin-top:9px!important} .pr{padding:1px 0!important} .dbl{margin:8px 0!important}",
         ".pt2{font-size:11.5px!important;line-height:1.3!important} .ph{padding:2px 0!important} .verdict{font-size:18px!important}",
         ".rms{font-size:10.5px!important} .hn{font-size:32px!important} .vline{margin-top:4px!important}",
         ".dr{padding:1px 6px!important} .dr .nm{font-size:14px!important} .kr{padding:3px 0!important;font-size:12px!important}",
         ".cap{font-size:10.8px!important;line-height:1.3!important} .sec{padding:6px 12px 8px!important;margin-top:10px!important}",
         ".deck{font-size:15.5px!important} .pt2{font-size:11px!important} .ps2{font-size:11px!important} .pn2{font-size:20px!important}",
         ".tr{padding:3px 4px!important} .qr{padding:0 4px!important} .qr.qg{padding:2px 4px 0!important}",
         ".cap{font-size:10.3px!important} .hs{font-size:11.5px!important} .rms{font-size:10px!important} .sec{padding:5px 12px 6px!important}",
         ".tr b{font-size:14px!important} .tr em{font-size:10.5px!important} .tr{padding:2px 4px!important} .deck{font-size:15px!important;line-height:1.3!important}"]
async def shot():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1200, "height": 1500}, device_scale_factor=2)
        css = ""
        for t in TIERS:
            css += t
            HT.write_text(html.replace("</style>", css + "</style>", 1))
            await pg.goto(HT.resolve().as_uri()); await pg.wait_for_timeout(250)
            ov = await pg.evaluate("Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom)) - document.querySelector('.foot').getBoundingClientRect().top")
            if ov <= -6: break
        if ov < -8:
            n_ = await pg.evaluate("[...document.querySelectorAll('body > .sec, body > .top, body > .two')].length")
            mt = await pg.evaluate("parseFloat(getComputedStyle(document.querySelector('body > .sec')).marginTop)")
            extra = (-ov - 7) / max(n_, 1)
            css2 = css + f" body > .sec, body > .top, body > .two{{margin-top:{mt+extra:.1f}px!important}} body > .top > .sec, body > .two > .sec{{margin-top:0!important}}"
            HT.write_text(html.replace("</style>", css2 + "</style>", 1))
            await pg.goto(HT.resolve().as_uri()); await pg.wait_for_timeout(250)
            ov = await pg.evaluate("Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom)) - document.querySelector('.foot').getBoundingClientRect().top")
        print(GID, "overlap px:", round(ov, 1), "tiers", TIERS.index(t))
        await pg.screenshot(path=str(OUT) + ".png"); await b.close()
asyncio.run(shot())
# facts dump for story writing
facts = {"win": WIN, "lose": LOSE, "score": SC, "pre_w": pre_w, "upset_rank": upset_rank, "min_w": min_w, "colors": COL,
         "hero_auto": hero[:6], "turning": [(s[0], s[1], round(s[2], 3), s[3]) for s in steps], "tp_title": tp_title, "tp_cap": tp_cap,
         "rows": [(r[0], {t: (r[1][t][0], r[1][t][1], round(r[1][t][2], 2)) for t in TEAMS2}) for r in rows],
         "phases": ph_w, "offe": offe, "defe": defe, "DW": DW, "potg": (potg["name"], potg.team, potg.wpa, potg.epa, potg_why),
         "best_in_loss": (best_loss["name"], best_loss.team, best_loss.wpa, best_loss.epa) if best_loss is not None else None,
         "ctx": CT, "ann": [(int(r.play_id), r.qtr, r.time, round(r.hwpa, 3), r.desc[:100]) for r in chosen],
         "top_players": PLY.sort_values("imp", ascending=False)[["name", "team", "pos", "epa", "wpa", "imp"]].head(8).round(3).values.tolist(),
         "records": {t: rec(t) for t in (HOME, AWAY)}, "streaks": {t: streak_before(t) for t in (HOME, AWAY)}}
(ROOT / "raw/facts").mkdir(parents=True, exist_ok=True); json.dump(facts, open(ROOT / f"raw/facts/{GID}.json", "w"), indent=1, default=str)
