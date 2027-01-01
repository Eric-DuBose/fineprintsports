"""Generic NFL game recap one-pager (Press Box style).
Usage: python3 recap.py GAME_ID   (story overrides read from stories/GAME_ID.json if present)"""
import os as _os, sys, json, re, asyncio, warnings, pickle
import numpy as np, pandas as pd
from pathlib import Path
warnings.filterwarnings("ignore")

GID = sys.argv[1]
ROOT = Path(__file__).parent
STORY = json.loads((ROOT / f"stories/{GID}.json").read_text()) if (ROOT / f"stories/{GID}.json").exists() else {}

# ---------------------------------------------------------------- data
cache = ROOT / "data/pbp_2026_merged.pkl"
if not cache.exists() or cache.stat().st_mtime < max(_os.path.getmtime(f) for f in (ROOT / "data/pbp_2026_house.pkl", __file__)):   # new data, or new columns asked for here
    h = pd.read_pickle(ROOT / "data/pbp_2026_house.pkl")
    extra = ["passer_player_id", "rusher_player_id", "receiver_player_id", "interception_player_id", "sack_player_id",
             "half_sack_1_player_id", "half_sack_2_player_id", "solo_tackle_1_player_id", "solo_tackle_2_player_id",
             "assist_tackle_1_player_id", "assist_tackle_2_player_id", "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id",
             "pass_defense_1_player_id", "qb_hit", "return_team", "yards_after_catch", "first_down",
             "third_down_converted", "third_down_failed", "fumble_recovery_1_team", "stadium", "fumbled_1_player_name", "fumbled_1_team",
             "kicker_player_id", "punter_player_id", "punt_returner_player_id", "kickoff_returner_player_id", "fumbled_1_player_id",
             "solo_tackle_1_team", "solo_tackle_2_team", "assist_tackle_1_team", "assist_tackle_2_team", "tackle_with_assist_1_team",
             "tackle_with_assist_2_team", "forced_fumble_player_1_team", "forced_fumble_player_1_player_id", "fumble_recovery_1_player_id",
             "td_player_id", "lateral_receiver_player_id", "lateral_receiving_yards", "lateral_rusher_player_id", "lateral_rushing_yards"]
    f = pd.read_csv(ROOT / "raw/pbp_2026.csv.gz", low_memory=False, usecols=["game_id", "play_id"] + extra)
    h = h.drop(columns=[c for c in extra if c in h.columns]).merge(f, on=["game_id", "play_id"], how="left")
    h.to_pickle(cache)
D = pd.read_pickle(cache)
D["li"] = D.li.clip(lower=0)
GAMES = pd.read_csv(ROOT / "raw/games.csv")
TEAMS = pd.read_csv(ROOT / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")
RO = pd.read_csv(ROOT / "raw/rosters/rosters_2026.csv", low_memory=False).drop_duplicates("gsis_id").set_index("gsis_id")
M = pickle.load(open(ROOT / "data/house_models.pkl", "rb"))

gm = GAMES[GAMES.game_id == GID].iloc[0]
if gm.home_score == gm.away_score:   # the model leaves ties out, so the last play's jump to 50% is the clock running out: no swing, no player credit
    _w = D[(D.game_id == GID) & (D.home_wpa_h.abs() > 1e-9)].index
    if len(_w): D.loc[_w[-1], [c for c in ("home_wpa_h", "wpa_h") if c in D]] = 0.0
g = D[D.game_id == GID].reset_index(drop=True)
if not g.home_wp_h.notna().any():   # FP-WP did not run for this game (wp_model.apply: no pregame spread anywhere)
    sys.exit(f"HOLD: {GID} has no house win probability (no pregame spread in the feed or games.csv); recap not built")
HOME, AWAY = gm.home_team, gm.away_team
HS, AS = int(gm.home_score), int(gm.away_score)
WIN, LOSE = (HOME, AWAY) if HS > AS else (AWAY, HOME)
TIE = HS == AS   # nobody won: WIN is then only the team listed first (the visitors), and nothing on the page may call it a winner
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
# Both teams keep their usual color unless the two clash (team_colors.py has the rule)
sys.path.insert(0, str(ROOT.resolve()))
from wp_model import stalled_before_try  # noqa: E402
sys.path.insert(0, str(ROOT.resolve().parent))
import logo_ink   # noqa: E402  (team text prints in exact logo colors; clashes go to the second color, then black)
game_inks = lambda a, h: logo_ink.inks("nfl", a, h)
COL = dict(zip((AWAY, HOME), game_inks(AWAY, HOME)))
COL.update(STORY.get("colors", {}))
sg = lambda x, d=1: f"{0:.{d}f}" if round(float(x), d) == 0 else f"{x:+.{d}f}".replace("-", "−")
def last(n): n = str(n).replace(" Jr.", "").replace(" Sr.", "").replace(" III", "").replace(" II", "").replace(" IV", ""); w = n.split(" "); return " ".join(w[-2:]) if len(w) > 2 and w[-2] in ("St.", "Van", "Von") else w[-1]   # "St. Brown", never "Brown"
def full(pid, fallback=""): return RO.full_name.get(pid, fallback) if isinstance(pid, str) else fallback
def pos_of(pid): return RO.position.get(pid, "?") if isinstance(pid, str) else "?"
nm_ = lambda s: ("St. " if "St. " in s else "") + last(re.sub(r"^\d+-", "", str(s)).replace(".", ". ").split(". ")[-1].strip()) if isinstance(s, str) else ""

# ---------------------------------------------------------------- core play tables
SCRIM = D.play_type.isin(["pass", "run"]) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()
P = D[SCRIM].copy()
P["db"] = P.qb_dropback == 1
P["succ"] = P.epa_h > 0
P["expl"] = (P.db & (P.yards_gained >= 20)) | (~P.db & (P.yards_gained >= 10))
P["designed"] = ~P.db
gp = P[P.game_id == GID]
g["hwpa"] = g.home_wpa_h.fillna(0)
OTLEN = 900 if g.week.iloc[0] > 18 else 600   # overtime restarts the game clock; playoff periods run 15 minutes
g["t"] = np.where(g.qtr >= 5, 3600 + OTLEN * (g.qtr - 4) - g.game_seconds_remaining, 3600 - g.game_seconds_remaining)
wp_of = lambda team, hw: hw if team == HOME else 1 - hw

# ---------------------------------------------------------------- season context
def shape(x):
    x = x[x.home_wp_h.notna()]
    hw = x.home_wp_h.values; hs, as_ = x.home_score.iloc[0], x.away_score.iloc[0]
    ww = hw if hs > as_ else 1 - hw
    return pd.Series({"pre": ww[0], "min": ww.min(), "tie": hs == as_})
# "of 2026" ranks, the scorigami count and the league reference for player credit use only games that kicked off
# no later than this one, so a recap rendered again later prints the same rank
_ko = pd.to_datetime(GAMES.gameday.astype(str) + " " + GAMES.gametime.fillna("00:00").astype(str), errors="coerce")
ASOF = set(GAMES.loc[_ko <= _ko[GAMES.game_id == GID].iloc[0], "game_id"])   # kicked off no later than this game
done = D[D.game_id.isin(ASOF)].groupby("game_id").filter(lambda x: x.desc.astype(str).str.contains("END GAME").any() and x.home_wp_h.notna().any())
SH = done.groupby("game_id").apply(shape); SH0 = SH; SH = SH[~SH.tie.astype(bool)]
NG = len(SH)
rank_of = lambda col: int(SH[col].rank(method="min")[GID])
pre_w = float(SH0.loc[GID, "pre"]); min_w = float(SH0.loc[GID, "min"])

def wpc(v):
    """A win chance in whole percent. Nobody is at 100 or 0 until the game is over (Eric, Dec 29 2026)."""
    return min(99, max(1, round(v * 100))) if 0 < v < 1 else round(v * 100)


upset_rank = None if TIE else rank_of("pre")
_all = GAMES[GAMES.home_score.notna() & GAMES.game_id.isin(ASOF)]; _t = _all[_all.home_score == _all.away_score]
TIES = {"season": int((_t.season == 2026).sum()), "since": int((_t.season >= 2022).sum()), "games": int((_all.season >= 2022).sum())}
D["a_wpa"] = D.home_wpa_h.abs()
season_swings = D[D.a_wpa.notna() & D.game_id.isin(ASOF)].a_wpa.sort_values(ascending=False).values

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
def fumbler(r):
    """Who lost the ball. On a muffed punt that is the receiving team, not the punting team that had the snap."""
    muff = r.interception != 1 and r.defteam == getattr(r, "fumbled_1_team", None)
    return (r.defteam, r.posteam) if muff else (r.posteam, r.defteam)
def ptitle(r, short=False):
    d = r.desc if isinstance(r.desc, str) else ""
    qb = nm_(r.passer_player_name) if isinstance(r.passer_player_name, str) else ""
    rec_ = nm_(r.receiver_player_name); ru = nm_(r.rusher_player_name)
    y = int(r.yards_gained) if pd.notna(r.yards_gained) else 0
    if r.interception == 1: return f"{last(full(r.interception_player_id, ''))} picks off {qb}".upper() if not short else f"{last(full(r.interception_player_id,''))} INT of {qb}"
    if r.fumble_lost == 1: lost, got = fumbler(r); return f"{lost} fumble, {got} ball".upper() if not short else f"{lost} fumble lost"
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
    if r.play_type == "no_play" or (r.penalty == 1 and not isinstance(r.passer_player_name, str) and not isinstance(r.rusher_player_name, str)):
        s = f"Penalty on {r.penalty_team}: {str(r.penalty_type).lower()}" if isinstance(r.penalty_type, str) else "Penalty"
        return s.upper() if not short else s
    if r.kickoff_attempt == 1:
        kr_ = last(full(getattr(r, "kickoff_returner_player_id", None), ""))
        s = (f"{kr_} kickoff-return TD" if r.touchdown == 1 and r.td_team == r.posteam else f"{kr_} {int(r.return_yards or 0)}-yd kick return" if kr_ else "Kickoff")
        return s.upper() if not short else s
    if r.punt_attempt == 1:
        pr_ = last(full(getattr(r, "punt_returner_player_id", None), ""))
        s = f"{pr_} punt-return TD" if r.touchdown == 1 and r.td_team != r.posteam else (f"{pr_} {int(r.return_yards or 0)}-yd punt return" if pr_ and (r.return_yards or 0) >= 15 else "Punt")
        return s.upper() if not short else s
    return (r.play_type or "PLAY").upper()

# ================================================================ HERO CALLOUTS (candidates, scored)
def ordn(n): return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
P_GAME = {}
hero = []
if TIE:
    hero.append((150, (ordn(TIES["since"]), "TIE SINCE 2022", f"In {TIES['games']:,} games", WIN)))
if pre_w < .45 and not TIE:
    hero.append((100 - upset_rank, (ordn(upset_rank),
                 "BIGGEST UPSET OF 2026", f"{pre_w*100:.0f}% by the betting line", WIN)))
g["stalled"] = stalled_before_try(g)   # never listed as a swing (wp_model.py says why)
sw = g.loc[g.hwpa.abs().where(~g.stalled, 0).idxmax()]
HIDDEN = bool(g.hwpa.abs().where(g.stalled, 0).max() > abs(sw.hwpa))   # the chart shows a bigger move than any listed play: never print "biggest"
sw_rank = int((season_swings > abs(sw.hwpa) + 1e-9).sum()) + 1
if abs(sw.hwpa) >= .2:
    ben = HOME if sw.hwpa > 0 else AWAY
    hero.append((60 + abs(sw.hwpa) * 100 - sw_rank / 10, (f"{abs(sw.hwpa)*100:.0f}%", "SWING ON ONE SNAP", ptitle(sw, True), ben)))
if min_w < .25 and not TIE:
    hero.append((70 + (25 - min_w * 100), (f"{wpc(min_w)}%", f"{NICK[WIN].upper()}’ LOW POINT", "Before the comeback", WIN)))
h2h = [r for r in RES[WIN] if r[1] == LOSE]
if len(h2h) >= 2 and all(r[0] == "W" for r in h2h):
    others = [r for r in RES[LOSE] if r[1] != WIN]
    hero.append((85, (f"0–{len(h2h)}", f"{NICK[LOSE].upper()} VS. {NICK[WIN].upper()}", f"{'–'.join(str(n) for i, n in enumerate([r[0] for r in others].count(k) for k in 'WLT') if i < 2 or n)} against everyone else", LOSE)))
for t in (TEAMS2 if TIE else [LOSE]):
    k, n = streak_before(t)
    if k == "W" and n >= 3: hero.append((55 + n, (str(n), f"STRAIGHT {NICK[t].upper()} WINS, SNAPPED", f"{LOC[t]} had won {n} in a row", t)))
k, n = streak_before(WIN)
if k == "W" and n >= 2 and not TIE: hero.append((45 + n, (str(n + 1), f"STRAIGHT {NICK[WIN].upper()} WINS", "and counting", WIN)))
for t in (TEAMS2 if TIE else [WIN]):
    k, n = streak_before(t)
    if k == "L" and n >= 3: hero.append((50 + n, (str(n), f"{NICK[t].upper()} LOSSES IN A ROW, SNAPPED", f"{LOC[t]} had lost {n} straight", t)))
margin = abs(HS - AS)
# "never trailed" is about the scoreboard: a team can trail and still be favored to win
NEVER_TRAILED = bool(((g.total_home_score - g.total_away_score) * (1 if WIN == HOME else -1)).min() >= 0)
if margin >= 17: hero.append((40 + margin, (f"+{margin}", "MARGIN OF VICTORY", f"{NICK[WIN]} never trailed" if NEVER_TRAILED else "", WIN)))

# ================================================================ WP CHART
W_, H_ = 640, 240
PADL, PADR, PADT, PADB = 40, 6, 10, 22
cw, ch = W_ - PADL - PADR, H_ - PADT - PADB
OT = g.qtr.max() >= 5
TMAX = 3600 + (OTLEN * int(g.qtr.max() - 4) if OT else 0)
X = lambda s: PADL + s / TMAX * cw
Y = lambda w: PADT + (1 - w) * ch
ser = [(r.t, r.home_wp_h)
       for r in g.itertuples() if pd.notna(r.home_wp_h) and pd.notna(r.game_seconds_remaining)]
ser.append((TMAX, .5 if TIE else 1.0 if HS > AS else 0.0))
line = " ".join(f"{X(s):.1f},{Y(w):.1f}" for s, w in ser)
area = f"{X(0):.1f},{Y(.5):.1f} " + line + f" {X(TMAX):.1f},{Y(.5):.1f}"
cand = g[g.play_type.notna() & (g.qb_kneel != 1) & (g.hwpa.abs() >= .015) & (g.play_type != 'no_play') & ~g.stalled].copy()   # facts["ann"]: what the caption writer reads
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
    px, py = X(r.t), Y(r.home_wp_h + r.hwpa)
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
gw = g[g.home_wp_h.notna() & g.play_type.notna()].copy()
gw["w"] = [wp_of(WIN, v) for v in gw.home_wp_h]
gw["wa"] = gw.hwpa if WIN == HOME else -gw.hwpa
gw2 = gw[gw.qtr >= 3]
close = len(gw2) and (gw2.w.min() < .5)
rout = (not close) and pre_w >= .85 and gw.w.min() >= .7
# Key swings (house win-probability model): the biggest |WPA| snaps of the game, either direction, at least
# 60 game-seconds apart, 3 to 5 of them, shown in time order. Kneels and spikes never count.
sw_c = gw[(gw.qb_kneel != 1) & (gw.qb_spike != 1) & gw.wa.notna() & ~gw.stalled].copy()
sw_c["a"] = sw_c.wa.abs()
sw_c = sw_c.sort_values("a", ascending=False)
pick = []
for gap in (60, 20, 0):
    for i, r in sw_c.iterrows():
        if len(pick) >= 5: break
        if i in pick: continue
        if r.a < .02 and len(pick) >= 3: break
        if all(abs(r.t - sw_c.loc[j, "t"]) > gap for j in pick): pick.append(i)
    if len(pick) >= 3: break
keyp = sw_c.loc[pick].sort_values("t")
win_df = gw[(gw.t >= keyp.t.min() - 30) & (gw.t <= keyp.t.max() + 30)]
steps = [(f"Q{int(r.qtr)} {r.time.lstrip('0')}" if r.qtr < 5 else f"OT {r.time}", ptitle(r, True), float(r.w), float(r.wa), None) for r in keyp.itertuples()]
big = keyp.loc[keyp.wa.idxmax()]
flashy = keyp.loc[keyp.yards_gained.fillna(0).idxmax()]
rout = rout and not TIE
if TIE: tp_title = "THE KEY SWINGS" if HIDDEN else "THE BIGGEST SWINGS"
elif rout: tp_title = "THE ROUT"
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
rows_, markers = [], []
for n, r in enumerate(kp.itertuples(), 1):
    lead = int((r.total_home_score - r.total_away_score) * (1 if WIN == HOME else -1))
    after = min(max(r.w + r.wa, 0), 1)
    txt = STORY.get("step_text", {}).get(str(int(r.play_id))) or ((f"{NICK[WIN]} stop: " if not TIE and r.posteam == LOSE and r.wa > 0 and r.play_type in ("pass", "run") and r.touchdown != 1 and r.interception != 1 and r.fumble_lost != 1 and r.sack != 1 else "") + ptitle(r, True))
    helped = COL[WIN] if r.wa >= 0 else COL[LOSE]
    chg = f"{wpc(r.w)}% → <b style='color:{helped}'>{wpc(after)}%</b>"
    rows_.append(f'<div class="kr"><span class="kn">{n}</span><span class="kt"><span class="kq">{qlab(r)}</span>{txt}</span><span class="kc">{chg}</span></div>')
    hw_after = r.home_wp_h + r.hwpa
    markers.append((r.t, hw_after, n))
stand_svg = f'<div class="klist">{"".join(rows_)}</div>'
if big.play_id != flashy.play_id and (big.yards_gained or 0) < (flashy.yards_gained or 0) and flashy.wa > 0 and big.wa >= .15 and big.wa / max(flashy.wa, .01) >= 1.5:
    w0 = big.w; w1 = big.w + big.wa
    tp_cap = (f"<b>The play nobody will remember:</b> {ptitle(big, True)} lifted {NICK[WIN]}’ win chance from {wpc(w0)}% to {wpc(w1)}%, "
              f"{'an' if str(round(big.wa*100))[0] == '8' or round(big.wa*100) in (11, 18) else 'a'} {big.wa*100:.0f}-point jump. {ptitle(flashy, True)} gained more yards but added only {flashy.wa*100:.0f} points, "
              f"so the shorter play mattered about {big.wa/max(flashy.wa,.01):.0f} times as much. " + STORY.get("turning_why", ""))
else:
    tp_cap = f"<b>The biggest swing:</b> {ptitle(big, True)} moved {NICK[WIN]}’ win chance {big.wa*100:+.0f} points, from {wpc(big.w)}% to {wpc(big.w+big.wa)}%. " + STORY.get("turning_why", "")
if TIE:   # no winner to follow: the biggest swing either way, told for the team it helped
    b_ = keyp.loc[keyp.wa.abs().idxmax()]; up = b_.wa > 0; w0 = b_.w if up else 1 - b_.w
    tp_cap = f"<b>The biggest swing:</b> {ptitle(b_, True)} moved {NICK[WIN if up else LOSE]}’ win chance {abs(b_.wa)*100:+.0f} points, from {wpc(w0)}% to {wpc(w0+abs(b_.wa))}%, ties left out. " + STORY.get("turning_why", "")
if rout:
    half = g[g.qtr <= 2]; hl = int((half.total_home_score.dropna().iloc[-1] - half.total_away_score.dropna().iloc[-1]) * (1 if WIN == HOME else -1))
    tp_cap = f"<b>Never in doubt:</b> {NICK[WIN]} started with a {wpc(pre_w)}% win chance and never dropped below {wpc(gw.w.min())}%. They led by {hl} at halftime and won by {abs(HS-AS)}."
# QC: written copy can be stale (written before a model change). Keep it only if every percentage it quotes is on the graphic.
if HIDDEN: tp_cap = tp_cap.replace("The biggest swing:", "A key swing:")
_shown = {f"{wpc(v)}%" for r in kp.itertuples() for v in (r.w, min(max(r.w + r.wa, 0), 1))} | {f"{wpc(gw.w.min())}%", f"{wpc(pre_w)}%"}
_tc = STORY.get("turning_caption")
SWING_IDS = [int(x) for x in kp.play_id]
if _tc and STORY.get("swing_ids") == SWING_IDS and set(re.findall(r"\d+%", _tc)) <= _shown: tp_cap = _tc
elif _tc: print("QC: dropped stale turning caption:", _tc[:80])
shade = (X(win_df.t.min()), X(min(win_df.t.max() + 20, TMAX)))
if True: grid.append(f'<rect x="{shade[0]:.1f}" y="{PADT}" width="{shade[1]-shade[0]:.1f}" height="{ch}" fill="{INK}" fill-opacity=".055"/>')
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

# drive strip: every possession labeled with how it ended (long label if it fits, else the short code; codes in the legend)
dr = g[g.posteam.notna() & g.fixed_drive.notna() & g.down.notna()].groupby("fixed_drive").agg(team=("posteam", "first"), t0=("t", "min"), res=("fixed_drive_result", "first"),
                                                                                              to_int=("interception", "max"), to_fum=("fumble_lost", "max")).reset_index()
dr["t1"] = list(dr.t0.values[1:]) + [TMAX]
RM = {"Touchdown": ("TD", "TD", 1), "Field goal": ("FG", "FG", .7), "Punt": ("Punt", "P", .25), "Turnover": ("TO", "TO", .25), "Turnover on downs": ("Downs", "D", .25),
      "Missed field goal": ("Miss FG", "MF", .25), "Safety": ("Safety", "S", .25), "End of half": ("Half", "H", .12), "Opp touchdown": ("TO", "TO", .25)}
BAD = ("TO", "Downs", "Miss FG", "Safety")
DR_LABELS = [RM.get(r.res, ("?", "?", .2))[1] for r in dr.itertuples()]
def drive_line():
    """Every possession in order across the page: who had it, how it ended, yards, and the score after each scoring drive.
    Width is time on the clock with a floor, so a 10-second drive can still be read. Circles are the numbered plays above."""
    W3, LW, top_, bh = 1072, 118 if max(len(NICK[t]) for t in TEAMS2) > 9 else 88, 26, 42; sx_last = 0
    d = dr[dr.res.notna()].copy()
    yd = g[g.fixed_drive.notna() & g.play_type.isin(["pass", "run"]) & (g.posteam == g.groupby("fixed_drive").posteam.transform("first"))].groupby("fixed_drive").yards_gained.sum()
    sc_ = g[g.total_home_score.notna()].groupby("fixed_drive")[["total_home_score", "total_away_score"]].max()
    secs = (d.t1 - d.t0).clip(lower=0).values; floor_ = min(50.0, .96 * (W3 - LW) / max(len(d), 1)); room = W3 - LW
    k = max(room - floor_ * len(d), 0) / max(secs.sum(), 1); wd = floor_ + secs * k; wd *= room / wd.sum()
    x0 = LW + np.concatenate([[0], np.cumsum(wd)[:-1]]); el = []; at = {}
    for i, t in enumerate((AWAY, HOME)):
        yy = top_ + i * (bh + 4)
        el.append(f'<text x="0" y="{yy + bh / 2 + 5}" style="font:800 17px Inter" fill="{COL[t]}">{NICK[t]}</text><line x1="{LW}" x2="{W3}" y1="{yy + bh / 2}" y2="{yy + bh / 2}" stroke="{INK}" stroke-opacity=".12"/>')
    q_seen = 1; ph = pa = 0
    qf = g[g.fixed_drive.notna()].groupby("fixed_drive").qtr.min()
    for r, x, w in zip(d.itertuples(), x0, wd):
        lab, code, _ = RM.get(r.res, ("?", "?", 0)); lab = {"Punt": "PUNT", "Downs": "4TH", "Miss FG": "MISS", "Half": "END", "Safety": "SAFETY"}.get(lab, lab)
        if lab == "TO": lab = "INT" if r.to_int == 1 else "FUM" if r.to_fum == 1 else "TO"
        home = r.team == HOME; yy = top_ + (1 if home else 0) * (bh + 4); at[r.fixed_drive] = (x, w, yy)
        big_ = code in ("TD", "FG"); bad = code in ("TO", "D", "MF", "S")
        fill, op = (COL[r.team], 1 if code == "TD" else .72) if big_ else (INK, .07)
        q = int(qf.get(r.fixed_drive, q_seen))
        if q > q_seen:
            el.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="14" y2="{top_ + 2 * bh + 4}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="3 3"/>'); q_seen = q
            el.append(f'<text x="{x + 4:.1f}" y="10" class="ax">{"Q" + str(q) if q < 5 else "OT"}</text>')
        el.append(f'<rect x="{x + 1:.1f}" y="{yy}" width="{w - 2:.1f}" height="{bh}" rx="3" fill="{fill}" fill-opacity="{op}"' + (f' stroke="{ACCENT}" stroke-width="1.6"' if bad else "") + '/>')
        c = PAPER if big_ else ACCENT if bad else INK; fs = 14
        el.append(f'<text x="{x + w / 2:.1f}" y="{yy + 20}" text-anchor="middle" style="font:800 {fs}px Inter" fill="{c}">{lab}</text>')
        el.append(f'<text x="{x + w / 2:.1f}" y="{yy + 35}" text-anchor="middle" style="font:600 14px Inter" fill="{PAPER if big_ else INK}">{str(int(yd.get(r.fixed_drive, 0))).replace("-", "−")}</text>')
        if r.fixed_drive in sc_.index:
            h_, a_ = sc_.loc[r.fixed_drive]
            if (h_, a_) != (ph, pa):
                sx_last = max(x + w / 2, sx_last + 46)   # scores on back-to-back drives never run together
                el.append(f'<text x="{sx_last:.1f}" y="{top_ + 2 * bh + 19}" text-anchor="middle" style="font:700 14px Inter" fill="{INK}"><tspan fill="{COL[AWAY]}">{int(a_)}</tspan>-<tspan fill="{COL[HOME]}">{int(h_)}</tspan></text>'); ph, pa = h_, a_
    el.append(f'<text x="{LW + 4}" y="10" class="ax">Q1</text><text x="0" y="{top_ + 2 * bh + 19}" style="font:600 14px Inter" fill="{MUTED}">Score</text>')
    seen = {}; tot = pd.Series([getattr(r, "fixed_drive", None) for r in kp.itertuples()]).value_counts()
    for n, r in enumerate(kp.itertuples(), 1):
        fd = getattr(r, "fixed_drive", None)
        if fd in at:
            x, w, yy = at[fd]; j = tot[fd] - 1 - seen.get(fd, 0); seen[fd] = seen.get(fd, 0) + 1
            el.append(f'<circle cx="{x + w - 7 - 16 * j:.1f}" cy="{yy - 1}" r="8" fill="{INK}" stroke="#F8F4EC" stroke-width="1.5"/><text x="{x + w - 7 - 16 * j:.1f}" y="{yy + 2.6}" text-anchor="middle" class="znum">{n}</text>')
    H3 = top_ + 2 * bh + 25
    return f'<svg viewBox="0 0 {W3} {H3}" width="{W3}" height="{H3}">{"".join(el)}</svg>'

# ================================================================ PLAYER CREDIT (EPA + win prob added) -- see credit.py
import credit as CR
lg_f = ROOT / "data/league_credit_v2.pkl"
if not lg_f.exists() or lg_f.stat().st_mtime < cache.stat().st_mtime:
    allc = CR.credit(P, M); allc["pos"] = [pos_of(i) for i in allc.pid]; allc.to_pickle(lg_f)
LG = pd.read_pickle(lg_f)
LG = LG[LG.game_id.isin(ASOF)]   # league reference = games through this one (exchange rate and percentiles)
CB = CR.exchange_rate(LG)  # league win prob added per expected point
def pgroup(pos, side):
    if side == "D": return "DEF"
    return {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}.get(pos, "OTHER")
LG["grp"] = [pgroup(p_, s_) for p_, s_ in zip(LG.pos, LG.side)]
LG = LG[(LG.grp != "OTHER") & (((LG.grp == "QB") & (LG.n >= 10)) | ((LG.grp.isin(["RB", "WR", "TE"])) & (LG.n >= 3)) | (LG.grp == "DEF"))]
GLAB = {"QB": "QB", "RB": "RB", "WR": "WR", "TE": "TE", "DEF": "defender"}
WPM = pickle.load(open(ROOT / "data/house_wp.pkl", "rb"))
stm_f = ROOT / "data/st_means.json"
if not stm_f.exists() or stm_f.stat().st_mtime < cache.stat().st_mtime:
    _sp = pd.concat([CR.st_plays(x, M, WPM["ko_ep"]) for _, x in D.groupby("game_id")])
    _mn = _sp.groupby("role").epa.mean().to_dict(); json.dump(_mn, open(stm_f, "w"))
    _sp.assign(epa=_sp.epa - _sp.role.map(_mn)).groupby(["game_id", "team"]).epa.sum().rename("st").reset_index().to_pickle(ROOT / "data/st_team_games.pkl")
ST_MEANS = json.load(open(stm_f))
STG = pd.read_pickle(ROOT / "data/st_team_games.pkl")
PST = CR.st_credit(CR.st_plays(g, M, WPM["ko_ep"]), ST_MEANS).set_index("pid")   # special teams, per player
PLY = CR.credit(gp, M).set_index("pid")
for pid_, r_ in PST.iterrows():   # fold special teams into each player's game total (returners who also play offense, etc.)
    if pid_ in PLY.index:
        PLY.loc[pid_, ["epa", "wpa", "epa_c"]] += r_[["epa", "wpa", "epa_c"]].values.astype(float); PLY.loc[pid_, "n"] += r_.n
    else:
        PLY.loc[pid_, ["game_id", "team", "epa", "wpa", "epa_c", "n", "side"]] = [GID, r_.team, r_.epa, r_.wpa, r_.epa_c, r_.n, "S"]
PLY["st_epa"] = PST.epa.reindex(PLY.index).fillna(0.0); PLY["st_wpa"] = PST.wpa.reindex(PLY.index).fillna(0.0)
PLY["name"] = [full(i) for i in PLY.index]; PLY["pos"] = [pos_of(i) for i in PLY.index]
PLY[["epa", "wpa", "epa_c", "st_epa", "st_wpa"]] = PLY[["epa", "wpa", "epa_c", "st_epa", "st_wpa"]].astype(float)
PLY["imp"] = CR.impact(PLY, CB)

# ================================================================ BOX STATS per player
def lateral(g_, pid, kind):
    """Yards and touchdowns after a lateral, which the official box score gives to the player who took it (no catch, target or carry). Stevenson's
    10 yards and Montgomery's 4 went out missing (Dec 2026). `kind`: receiv or rush."""
    x = g_[g_[f"lateral_{kind}er_player_id"].notna() & (g_.touchdown == 1)]; own = "receiver_player_id" if kind == "receiv" else "rusher_player_id"
    mine = g_[g_[f"lateral_{kind}er_player_id"] == pid]
    return int(mine[f"lateral_{kind}ing_yards"].fillna(0).sum()), int((mine.td_player_id == pid).sum()), int(((x[own] == pid) & (x.td_player_id != pid)).sum())


def box(pid):
    o = {}
    g_ = g[g.two_point_attempt != 1]   # a two-point try is not an official attempt, catch or yard
    allp = g_[g_.passer_player_id == pid]
    if len(allp):
        att = int(allp.pass_attempt.sum() - allp.sack.sum())
        o["pass"] = (int(allp.complete_pass.sum()), att, int(allp.passing_yards.fillna(0).sum()), int(allp.pass_touchdown.sum()), int(allp.interception.sum()), int(allp.sack.sum()))
    ru = g_[g_.rusher_player_id == pid]   # kneels count, as in the official box score
    if len(ru): o["rush"] = (int(ru.rush_attempt.sum()), int(ru.rushing_yards.fillna(0).sum()), int(ru.rush_touchdown.sum()))
    y, td, gave = lateral(g_, pid, "rush"); r_ = o.get("rush", (0, 0, 0))
    if y or td or gave: o["rush"] = (r_[0], r_[1] + y, r_[2] + td - gave)
    rc = g_[(g_.receiver_player_id == pid) & (g_.pass_attempt == 1)]
    if len(rc): o["rec"] = (int(rc.complete_pass.sum()), len(rc), int(rc.receiving_yards.fillna(0).sum()), int(rc.pass_touchdown.sum()))
    y, td, gave = lateral(g_, pid, "receiv"); r_ = o.get("rec", (0, 0, 0, 0))
    if y or td or gave: o["rec"] = (r_[0], r_[1], r_[2] + y, r_[3] + td - gave)
    fl = g_[(g_.fumble_lost == 1) & (g_.fumbled_1_player_id == pid)]
    if len(fl): o["fum"] = len(fl)
    return o
def fmt_line(b, kind):
    parts = []
    if kind == "QB" and "pass" in b:
        c, a, y, td, i, s = b["pass"]
        parts.append(f"{c} of {a}, {y} yds" + (f", {td} TD" if td else "") + (f", {i} INT" if i else ""))
        if "rush" in b and (b["rush"][1] >= 30 or b["rush"][2]): parts.append(f"{b['rush'][0]} carries, {b['rush'][1]} yds" + (f", {b['rush'][2]} TD" if b['rush'][2] else ""))
        if s >= 4: parts.append(f"sacked {s}×")
        if b.get("fum"): parts.append(f"{b['fum']} fum")
    else:
        ru_ = [f"{b['rush'][0]} carries, {b['rush'][1]} yds" + (f", {b['rush'][2]} TD" if b['rush'][2] else "")] if "rush" in b and (b["rush"][0] >= 2 or b["rush"][2]) else []
        lone = bool(ru_) and b["rush"][0] < 2   # a single scoring carry goes after the catches
        if not lone: parts += ru_
        if "rec" in b: parts.append(f"{b['rec'][0]} rec, {b['rec'][2]} yds" + (f", {b['rec'][3]} TD" if b['rec'][3] else "") + (f" ({b['rec'][1]} tgt)" if kind in ("WR", "TE") else ""))
        if lone: parts += ru_
        if b.get("fum"): parts.append(f"{b['fum']} fum")
    return " · ".join(parts) if parts else "—"
def sum_box(ids):
    tot = {"rec": [0, 0, 0, 0], "rush": [0, 0, 0]}; fum = 0
    for i in ids:
        b = box(i); fum += b.get("fum", 0)
        for k in ("rec", "rush"):
            if k in b: tot[k] = [x + y for x, y in zip(tot[k], b[k])]
    out = {k: tuple(v) for k, v in tot.items() if v[0] or v[1]}
    if fum: out["fum"] = fum
    return out

# ================================================================ POSITION BATTLES (flexible groups)
offp = PLY[PLY.side == "O"].copy()
offp["epa"] = offp.epa - offp.st_epa   # matchup rows show offense only; returns go to the ST row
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
rows.append(("RB", rbrow))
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
import play_replay as PR   # noqa: E402  (one set of math: Deserve to win, the modeled final and The Verdict)
RP = PR.replay(g)
defr = {}
for t in TEAMS2:
    o = gp[gp.defteam == t]; gg = g[g.defteam == t]
    sacks = int(gg.sack.sum()); ints = int(gg.interception.sum()); fl = int(((gg.fumble_lost == 1) & (gg.fumbled_1_team != t)).sum())
    fds = int(((gg.down == 4) & gg.play_type.isin(["pass", "run"]) & (gg.yards_gained < gg.ydstogo) & (gg.touchdown != 1)).sum())
    bits = [f"{sacks} sack{'s' if sacks!=1 else ''}"]
    if ints + fl: bits.append(f"{ints + fl} takeaway{'s' if ints + fl != 1 else ''}")
    if fds: bits.append(f"{fds} 4th stop{'s' if fds>1 else ''}")
    defr[t] = ("Defense", " · ".join(bits), -RP["u"][OPP[t], "ball"])
rows.append(("DEF", defr))
kr = {}
for t in TEAMS2:
    f_ = g[(g.posteam == t) & (g.field_goal_attempt == 1)]
    mk = int((f_.field_goal_result == "made").sum())
    st_ = PST[PST.team == t].sort_values("epa", key=abs, ascending=False)
    ret_y = int(g[(g.return_team == t) & ((g.kickoff_attempt == 1) | (g.punt_attempt == 1))].return_yards.fillna(0).sum())
    kk = f_.kicker_player_id.dropna()
    first = [kk.iloc[0]] if len(kk) else []
    names = [last(full(i)) for i in (first + [i for i in st_.index if i not in first])[:2]] or ["Special teams"]
    bits = ([f"{mk} of {len(f_)} FG"] if len(f_) else []) + [f"{ret_y} ret yds"]
    kr[t] = (" + ".join(names), " · ".join(bits), RP["u"][t, "st"])
rows.append(("ST", kr))
edges = [abs(r[1][WIN][2] - r[1][LOSE][2]) for r in rows[:-2]]
star_i = int(np.argmax(edges))
import re as _re
def short(st, room=34):
    st = _re.sub(r" · sacked \d+×", "", st)
    st = _re.sub(r"^(\d+) of (\d+), ", r"\1/\2, ", st)
    st = st.replace(" carries, ", " car, ")
    st = _re.sub(r" \((\d+) tgt\)", "", st)
    parts = [p_ for p_ in st.split(" · ") if p_]
    if parts and parts[0].endswith(("sack", "sacks")): return " · ".join(parts)   # the defense line keeps every item
    fum = [p_ for p_ in parts if p_.endswith(" fum")]; parts = [p_ for p_ in parts if p_ not in fum]
    if not parts: return fum[0] if fum else "key plays"   # e.g. a returner whose only play has no line of its own
    return parts[0] + (" · " + parts[1] if len(parts) > 1 and len(parts[0]) + len(parts[1]) < room else "") + (" · " + fum[0] if fum else "")
rows_card = [(pn, {t: (v[0], short(v[1], 60), v[2]) for t, v in d.items()}) for pn, d in rows]   # the phone card has room for a quarterback's runs too
rows = [(pn, {t: (v[0], short(v[1]), v[2]) for t, v in d.items()}) for pn, d in rows]
PB = [f'<div class="tr th"><span></span><span class="r" style="color:{COL[WIN]}">{NICK[WIN].upper()}</span><span class="r">EPA</span><span>EDGE</span><span>EPA</span><span style="color:{COL[LOSE]}">{NICK[LOSE].upper()}</span></div>']
for i, (posn, d) in enumerate(rows):
    a, b = d[WIN], d[LOSE]; diff = a[2] - b[2]; wn = WIN if diff > 0 else LOSE
    fit = lambda t: (t.split(' · ')[0] + (' · ' + t.split(' · ')[-1] if t.endswith(' fum') else '')) if len(t) > 23 else t
    fit_ = fit; fit = lambda t: fit_(_re.sub(r" · \d+ 4th stops?$", "", t) if len(t) > 23 else t)
    fit0 = fit; fit = lambda t: fit0(t).replace(' yds', '') if len(fit0(t)) > 21 else fit0(t)
    # an interception and a lost fumble together are "2 TO": the line keeps every turnover and still fits the column
    fit1 = fit; fit = lambda t: _re.sub(r"(\d+) INT · (\d+) fum$", lambda m_: f"{int(m_[1]) + int(m_[2])} TO", fit1(t))
    nfit = lambda n: (n.split(' + ')[0] + f" + {n.count(' + ')}") if len(n) > 15 and ' + ' in n and not n.split(' + ')[-1].isdigit() else n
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
hero.append((52 + abs(pe_diff) * 2, (f"+{abs(pe_diff):.0f}", f"{pos_edge[0]} EDGE", "Top offensive edge", WIN if pe_diff > 0 else LOSE)))

# ================================================================ SCATTER (vs. league: EPA percentile × win-prob-added percentile, both at position)
SW_, SH_ = 520, 236
L, R_, Tp, B = 24, 6, 4, 34
pts = PLY[(PLY.n >= 1) & (PLY.side != "S")].copy()
pts["epa"] = pts.epa - pts.st_epa; pts["wpa"] = pts.wpa - pts.st_wpa   # position comparison: offense/defense only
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
    qq_ = tt[tt.grp == "QB"]   # the starting QB always gets a callout (Eric, Dec 13): he's the player fans look for first
    if len(qq_): pick_.append(qq_.n.idxmax())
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
    # placed in the browser (script below) with real text widths, so every label sits centred on its dot
    sc.append(f'<text class="sn lab" data-x="{p.x:.1f}" data-y="{p.y:.1f}" fill="{COL[p.team]}" stroke-color="{COL[p.team]}">{last(p["name"])} <tspan class="rk">{rk}</tspan></text>')
LABEL_JS = """<script>
(function(){
 const svg=document.querySelector('.sc svg'); if(!svg) return;
 const vb=svg.viewBox.baseVal, W=vb.width, H=vb.height, L=%d, R=W-%d, T=%d, B=H-%d;
 const boxes=[...svg.querySelectorAll('text.ql')].map(t=>{const b=t.getBBox();return [b.x-2,b.y-2,b.x+b.width+2,b.y+b.height+2];});
 svg.querySelectorAll('circle,rect[transform]').forEach(c=>{const b=c.getBBox();boxes.push([b.x-1,b.y-1,b.x+b.width+1,b.y+b.height+1]);});
 const hit=(b)=>b[0]<L+2||b[2]>R-2||b[1]<T+1||b[3]>B-1||boxes.some(o=>!(b[2]<o[0]||b[0]>o[2]||b[3]<o[1]||b[1]>o[3]));
 const C=[[9,0,'start'],[-9,0,'end'],[0,-13,'middle'],[0,13,'middle'],[9,-11,'start'],[-9,-11,'end'],[9,11,'start'],[-9,11,'end'],
          [0,-25,'middle'],[0,25,'middle'],[22,0,'start'],[-22,0,'end'],[16,-22,'start'],[-16,-22,'end'],[16,22,'start'],[-16,22,'end']];
 for(const r of [30,42,56,72]) for(let a=0;a<360;a+=30){const dx=Math.round(r*Math.cos(a*Math.PI/180)), dy=Math.round(.7*r*Math.sin(a*Math.PI/180));
   C.push([dx,dy,dx>6?'start':dx<-6?'end':'middle']);}
 svg.querySelectorAll('text.lab').forEach(t=>{
  const x=+t.dataset.x, y=+t.dataset.y; t.setAttribute('dominant-baseline','central');
  for(const [dx,dy,an] of C){
   t.setAttribute('x',x+dx); t.setAttribute('y',y+dy); t.setAttribute('text-anchor',an);
   const b=t.getBBox(), bb=[b.x-1,b.y,b.x+b.width+1,b.y+b.height];
   if(!hit(bb)){boxes.push(bb);
     if(Math.abs(dy)>14||Math.abs(dx)>12){const l=document.createElementNS('http://www.w3.org/2000/svg','line');
       const lx=an=='start'?b.x-1:an=='end'?b.x+b.width+1:x, ly=an=='middle'?(dy<0?b.y+b.height:b.y):y+dy;
       l.setAttribute('x1',x);l.setAttribute('y1',y);l.setAttribute('x2',lx);l.setAttribute('y2',ly);l.setAttribute('stroke',t.getAttribute('fill'));l.setAttribute('stroke-width','1');
       svg.insertBefore(l,svg.firstChild.nextSibling);}
     return;}
  }
  t.remove();
 });
})();
</script>""" % (L, R_, Tp, B)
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
    took = (D.interception == 1) | ((D.fumble_lost == 1) & (D.fumbled_1_team != D.defteam))   # not the receiver's own muff
    to = D[took].groupby(["game_id", "defteam"]).size().rename("d_to").reset_index().rename(columns={"defteam": "team"})
    de = de.merge(to, on=["game_id", "team"], how="left").fillna({"d_to": 0})
    tp = (-D[took].epa_h).groupby([D.game_id, D.defteam]).sum().rename("d_topts").reset_index().rename(columns={"defteam": "team"})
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
_dh = RP["p"]
DTI = {"xpts": {HOME: (RP["tot"] + RP["m"]) / 2, AWAY: (RP["tot"] - RP["m"]) / 2}, "margin_sd": RP["sd"], "n_poss": int(g.fixed_drive.nunique()), "n_plays": RP["n"], "edge_home": RP["m"]}
DW = _dh if WIN == HOME else 1 - _dh          # winner's deserve-to-win (play replay, play_replay.py)
XPTS = DTI.get("xpts", {})
offe = {t: gp[gp.posteam == t].epa_h.mean() for t in TEAMS2}
defe = {t: gp[gp.defteam == t].epa_h.mean() for t in TEAMS2}
ste = {t: float(PST[PST.team == t].epa.sum()) for t in TEAMS2}
_ball = {t: RP["u"][t, "ball"] for t in TEAMS2}
ph_w = {"OFFENSE": max(TEAMS2, key=lambda t: _ball[t]), "DEFENSE": min(TEAMS2, key=lambda t: _ball[OPP[t]]), "SPECIAL TEAMS": max(TEAMS2, key=lambda t: RP["u"][t, "st"])}   # same replay numbers as The Verdict
_edge = (RP["m"] if WIN == HOME else -RP["m"]); _mar = abs(HS - AS)
auto_head = (("Dead even play for play, and it finished tied." if abs(_edge) < .75 else f"{NICK[WIN if _edge > 0 else LOSE]} graded {abs(_edge):.1f} points better, but it finished tied.") if TIE else
             f"Dead even play for play. {NICK[WIN]} won by {_mar}." if abs(_edge) < .75 else f"{NICK[WIN]} graded {_edge:.1f} points better and won by {_mar}." if _edge > 0
             else f"{NICK[LOSE]} graded {-_edge:.1f} points better and lost by {_mar}.")
def ph_text(ph):
    """One line per unit for the website, from the same replay numbers as The Verdict."""
    w = ph_w[ph]; o = OPP[w]; pts_ = lambda v: f"{sg(v, 1)} points"
    if ph == "OFFENSE": return f"With the ball, plays were worth {pts_(_ball[w])} to the {NICK[w]} and {pts_(_ball[o])} to the {NICK[o]}, luck evened out."
    if ph == "DEFENSE": return f"{NICK[w]} held the {NICK[o]} to {pts_(_ball[o])} with the ball. {int(g[g.defteam==w].sack.sum())} sacks, {int(g[g.defteam==w].interception.sum()+((g.defteam==w)&(g.fumble_lost==1)&(g.fumbled_1_team!=w)).sum())} takeaways."
    return f"Kicks and returns were worth {pts_(RP['u'][w, 'st'])} to the {NICK[w]} and {pts_(RP['u'][o, 'st'])} to the {NICK[o]}."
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
# ---------------------------------------------------------------- THE THREE UNITS (bottom left)
_gd = GAMES.set_index("game_id").gameday
_Ps = P[P.game_id.map(_gd) <= gm.gameday]
_og = _Ps.groupby(["posteam", "game_id"]).epa_h.mean().rename("v").reset_index().rename(columns={"posteam": "team"})
_dg = _Ps.groupby(["defteam", "game_id"]).epa_h.mean().rename("v").reset_index().rename(columns={"defteam": "team"})
_sg = STG[STG.game_id.map(_gd) <= gm.gameday].rename(columns={"st": "v"})
SEAS = {"OFFENSE": (_og, False), "DEFENSE": (_dg, True), "SPECIAL TEAMS": (_sg, False)}   # (team-game values, lower is better)
_ord = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def season_ctx(ph, t):
    tg, low = SEAS[ph]
    avg = tg.groupby("team").v.sum() if ph == "SPECIAL TEAMS" else None
    if ph == "SPECIAL TEAMS": per = tg.groupby("team").v.mean()
    else: per = (_Ps.groupby("posteam" if ph == "OFFENSE" else "defteam").epa_h.mean())
    rk = int(per.rank(ascending=low, method="min")[t]) if t in per.index else None
    v = tg[tg.team == t].assign(gd=lambda x: x.game_id.map(_gd)).sort_values("gd").v.values[-10:]
    if low: v = -v
    if len(v) < 2: return rk, ""
    lo_, hi_ = min(v.min(), -abs(v).max() * .3), max(v.max(), abs(v).max() * .3); W2, H2 = 70, 18
    xy_ = [(2 + i * (W2 - 4) / (len(v) - 1), 2 + (hi_ - x) / max(hi_ - lo_, 1e-9) * (H2 - 4)) for i, x in enumerate(v)]
    z = 2 + hi_ / max(hi_ - lo_, 1e-9) * (H2 - 4)
    return rk, (f'<svg width="{W2}" height="{H2}" viewBox="0 0 {W2} {H2}"><line x1="0" x2="{W2}" y1="{z:.1f}" y2="{z:.1f}" stroke="{INK}" stroke-opacity=".35" stroke-dasharray="2 2"/>'
                f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in xy_)}" fill="none" stroke="{COL[t]}" stroke-width="1.8" stroke-linejoin="round"/>'
                f'<circle cx="{xy_[-1][0]:.1f}" cy="{xy_[-1][1]:.1f}" r="2.4" fill="{COL[t]}"/></svg>')
def tstat(t, k):
    gg = g[g.defteam == t]; o = gp[gp.posteam == t]
    if k == "epa": return sg(offe[t], 2)
    if k == "sr": return f"{(o.epa_h > 0).mean()*100:.0f}%"
    if k == "expl": return f"{int(o.expl.sum())}"
    if k == "depa": return sg(defe[t], 2)
    if k == "to": n_ = int(gg.interception.sum() + ((gg.fumble_lost == 1) & (gg.fumbled_1_team != t)).sum()); return f"{n_} ({CT[t]['d_topts'][0]:.1f} pts)" if n_ else "0"
    if k == "sk": return f"{int(gg.sack.sum())} ({CT[t]['d_sack'][0]*100:.0f}%)"
    if k == "st": return sg(ste[t], 1)
    if k == "fg": f_ = g[(g.posteam == t) & (g.field_goal_attempt == 1)]; return f"{int((f_.field_goal_result=='made').sum())} of {len(f_)}" if len(f_) else "none"
    if k == "fp": return f"own {CT[t]['s_fp'][0]:.0f}"
    if k == "srx": return f"{tstat(t, 'sr')} · {tstat(t, 'expl')}"
    if k == "tosk": return f"{tstat(t, 'to')} · {int(gg.sack.sum())}"
    if k == "fgfp": return f"{tstat(t, 'fg')} · {tstat(t, 'fp')}"
PHM = {"OFFENSE": [("EPA per play", "epa"), ("Success · explosive plays", "srx")],
       "DEFENSE": [("EPA per play allowed", "depa"), ("Takeaways (pts) · sacks", "tosk")],
       "SPECIAL TEAMS": [("Points vs. average", "st"), ("FG · avg. drive start", "fgfp")]}
def phase_block(ph):
    w = ph_w[ph]
    rows3 = []
    for j, (lab, k) in enumerate(PHM[ph]):
        cells = []
        for t in TEAMS2:
            extra = ""
            if j == 0:
                rk, sp = season_ctx(ph, t)
                extra = f'<i>season {_ord(rk)}</i>{sp}' if rk else ""
            cells.append(f'<span class="p3v"><b{" class=s" if j else ""}>{tstat(t, k)}</b>{extra}</span>')
        rows3.append(f'<div class="p3r"><span class="p3l">{lab}</span>{"".join(cells)}</div>')
    txt = ph_text(ph)
    return (f'<div class="p3"><div class="p3h"><span class="p3k">{ph}</span><span class="p3e">Edge: <b style="color:{COL[w]}">{NICK[w]}</b></span></div>'
            f'{"".join(rows3)}<div class="p3t">{txt}</div></div>')
phases_html = (f'<div class="p3r p3c"><span></span>' + "".join(f'<span style="color:{COL[t]}">{NICK[t].upper()}</span>' for t in TEAMS2) + '</div>'
               + "".join(phase_block(ph) for ph in ("OFFENSE", "DEFENSE", "SPECIAL TEAMS")))
def _imp_row(t):
    x = PLY[PLY.team == t].sort_values("imp", ascending=False).head(3)
    return (f'<div class="im"><b style="color:{COL[t]}">{t}</b>' + "".join(f'<span>{last(r["name"])} <i>{r.pos}</i> {sg(r.epa)}</span>' for _, r in x.iterrows()) + '</div>')
impact_html = _imp_row(WIN) + _imp_row(LOSE)

potg_id, potg_why = CR.pick_potg(PLY, CB, None if TIE else WIN); potg = PLY.loc[potg_id]
_lz = PLY[(PLY.team == LOSE) & (not TIE) & (PLY.epa > 0) & (PLY.wpa > 0)]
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

import sys as _s1; _s1.path.insert(0, str(ROOT.parent)); from brand import team_logo_em as _tl1  # noqa: E402
team_logo_em = lambda sp, t: _tl1(sp, t).replace("/logos/nfl/", "/logos/nfl_full/").replace("width:0.95em", "width:1.3em")
# ================================================================ WHO WON IT
def def_line(pid):
    sk_ = float((g.sack_player_id == pid).sum() + .5 * ((g.half_sack_1_player_id == pid).sum() + (g.half_sack_2_player_id == pid).sum()))
    it_ = int((g.interception_player_id == pid).sum())
    tk_ = int(sum((g[c] == pid).sum() for c in ("solo_tackle_1_player_id", "solo_tackle_2_player_id", "assist_tackle_1_player_id", "assist_tackle_2_player_id",
                                                "tackle_with_assist_1_player_id", "tackle_with_assist_2_player_id") if c in g))
    pd_ = int((g.pass_defense_1_player_id == pid).sum())
    b = ([f"{it_} INT"] if it_ else []) + ([f"{sk_:g} sack{'s' if sk_ != 1 else ''}"] if sk_ else []) + ([f"{tk_} tackle{'s' if tk_ != 1 else ''}"] if tk_ else []) + ([f"{pd_} pass{'es' if pd_ != 1 else ''} defended"] if pd_ else [])
    return (", ".join(b[:2]) if len(", ".join(b[:2])) < 27 else b[1]) or "key stops"
def pline(pid):
    p = PLY.loc[pid]
    if p.side == "D": return def_line(pid)
    if p.pos in ("K", "P") or p.side == "S":
        f_ = g[(g.kicker_player_id == pid) & (g.field_goal_attempt == 1)]
        if len(f_):
            ok_ = f_[f_.field_goal_result == "made"]
            return f"{len(ok_)} of {len(f_)} FG" + (f", long {int(ok_.kick_distance.max())}" if len(ok_) else "")
        return "special teams"
    o_ = short(fmt_line(box(pid), "QB" if p.pos == "QB" else "RB" if p.pos in ("RB", "FB") else "WR")); o_ = o_ if len(o_) <= 28 else o_.split(" · ")[0]; return o_ if len(o_) <= 25 else o_.replace(" yds", "")
def posn(p):
    return {"OL": "OLB", "DL": "DL", "DB": "DB"}.get(p.pos, p.pos) if p.side == "D" else p.pos
START = float(ser[0][1]) / (100 if ser[0][1] > 1 else 1)
CHG = {HOME: ser[-1][1] - START}; CHG[AWAY] = -CHG[HOME]
def carried(t):
    x = PLY[(PLY.team == t) & (PLY.index != potg_id)].sort_values("wpa", key=abs, ascending=False).head(3).sort_values("wpa", ascending=False)
    shown = [round(v * 50) for v in x.wpa] + ([round(potg.wpa * 50)] if potg.team == t else []); tot_ = round(CHG[t] * 100); rest = tot_ - sum(shown)
    out = "".join(f'<div class="cy"><span class="cw" style="color:{COL[t]}">{sg(r.wpa * 50, 0)}%</span><span><b>{r["name"]}</b> <i>{posn(r)}</i><em>{pline(i)}</em></span></div>' for i, r in x.iterrows())
    return out
who_html = (f'<div class="pg" style="--c:{COL[potg.team]}"><div class="pgk">★ PLAYER OF THE GAME</div><div class="pgr"><span class="pgw">{sg(potg.wpa * 50, 0)}%</span><span><b>{potg["name"]}</b> <i>{potg.pos}</i><em>{potg_stat}</em></span></div></div>'
            f'<div class="cyk">MOST IMPACT ON WIN CHANCE</div><div class="cy2">' + "".join(f'<div><div class="cyh" style="color:{COL[t]}">{team_logo_em("nfl", t)}{NICK[t]}</div>{carried(t)}</div>' for t in TEAMS2) + '</div>')

# ================================================================ THE VERDICT, by unit
def last4(ph, t):
    """Average of the last four games against the season: better, worse or about the same."""
    tg, low = SEAS[ph]; v_ = tg[tg.team == t].assign(gd=lambda x: x.game_id.map(_gd)).sort_values("gd").v
    d_ = (v_.tail(4).mean() - v_.mean()) * (-1 if low else 1); th = .15 * v_.std()
    return v_.tail(4).mean(), ("▬", MUTED) if abs(d_) < th else ("▲", "#1E7A4C") if d_ > 0 else ("▼", ACCENT)
z0 = lambda v, d: f"{0:.{d}f}" if round(float(v), d) == 0 else sg(v, d)
UNIT = {"OFFENSE": ("Offense", "points per play"), "DEFENSE": ("Defense", "points allowed per play"), "SPECIAL TEAMS": ("Special teams", "vs. average")}
def _tr(ph, t):
    rk, _ = season_ctx(ph, t); _, (ar, ac) = last4(ph, t)
    return f'{_ord(rk)} <span style="color:{ac}">{ar}</span>'
def ball_col(t):
    o = OPP[t]; v = RP["u"][t, "ball"]
    return (f'<div class="uc"><div class="uh"><b>{NICK[t]} with the ball</b></div><div class="bv" style="color:{COL[t]}">{z0(v, 1)}<i>points for the {NICK[t]}</i></div>'
            f'<div class="ur2"><span style="color:{COL[t]}">{NICK[t]} offense</span><span>{_tr("OFFENSE", t)}</span></div><div class="ur2"><span style="color:{COL[o]}">{NICK[o]} defense</span><span>{_tr("DEFENSE", o)}</span></div></div>')
def st_col():
    b_ = HOME if RP["st"] >= 0 else AWAY
    return (f'<div class="uc"><div class="uh"><b>Special teams</b></div><div class="bv" style="color:{COL[b_]}">{z0(abs(RP["st"]), 1)}<i>points for the {NICK[b_]}</i></div>'
            + "".join(f'<div class="ur2"><span style="color:{COL[t]}">{NICK[t]} special teams</span><span>{_tr("SPECIAL TEAMS", t)}</span></div>' for t in TEAMS2) + '</div>')
_b = HOME if RP["m"] >= 0 else AWAY
# ================================================================ RARITY METER (this game vs. every game since 2022)
GT = pd.read_pickle(ROOT / "data/game_table.pkl")   # house win probability (build_game_table.py), same model as the hero and chart
GT = GT[GT.game_id.isin(ASOF)]   # games that kicked off no later than this one
if TIE:
    from build_game_table import rows_for
    me_ = rows_for(D[D.game_id == GID], 2026, ties=True).iloc[0]
else: me_ = GT[GT.game_id == GID].iloc[0]
lowrow = gw.iloc[1:].w.idxmin() if len(gw) > 1 else gw.index[0]
lr = gw.loc[lowrow]; low_v = float(lr.w)
lr_score = f"{int(lr.total_away_score)}–{int(lr.total_home_score)}" if AWAY else ""
fav = HOME if me_.spread > 0 else AWAY
cands = []
def share_of(col, v, low_rare):
    vals = GT[col].values
    return ((vals <= v + 1e-12).mean() if low_rare else (vals >= v - 1e-12).mean()), vals
if TIE: cands.append(("A TIE", TIES["since"] / TIES["games"], None, None, True, f"{TIES['since']} of {TIES['games']:,} games since 2022 finished tied."))
if me_.winner_pre < .5 and not TIE:
    sh_, vals = share_of("winner_pre", me_.winner_pre, True)
    cands.append(("UPSET", sh_, vals, me_.winner_pre, True, f"{NICK[WIN]} had a {me_.winner_pre*100:.0f}% chance by the betting line. {sh_*100:.0f}% were bigger upsets."))
sh_, vals = share_of("off_line", me_.off_line, me_.off_line == 0)   # on a push every game missed by "that much": count the pushes instead
line_txt = f"Line: {NICK[fav]} by {abs(me_.spread):g}" if me_.spread != 0 else "Line: pick’em"
cands.append(("VS. THE SPREAD", sh_, vals, me_.off_line, False, f"{line_txt}. {"Final: tied" if TIE else f"Final: {NICK[WIN]} by {abs(HS-AS)}"}. {sh_*100:.0f}% {"of games landed right on the line" if me_.off_line == 0 else "missed by that much"}."))
if low_v < me_.winner_pre - .05 and not TIE:
    sh_, vals = share_of("winner_low_ingame", low_v, True)
    cands.append(("COMEBACK", sh_, vals, low_v, True, f"{NICK[WIN]} fell to {wpc(low_v)}% ({qlab(lr)}). Only {sh_*100:.0f}% of winners came back from that low."))
if me_.flips >= 1:
    sh_, vals = share_of("flips", me_.flips, False)
    cands.append(("BACK-AND-FORTH", sh_, vals, me_.flips, False, f"The win-chance favorite changed {int(me_.flips)} times, as in {sh_*100:.0f}% of games."))
if me_.margin >= 14:
    sh_, vals = share_of("margin", me_.margin, False)
    cands.append(("BLOWOUT", sh_, vals, me_.margin, False, f"Won by {int(me_.margin)}. {sh_*100:.0f}% of games were decided by that much or more."))
sh_, vals = share_of("total", me_.total, False)
cands.append(("SHOOTOUT", sh_, vals, me_.total, False, f"{int(me_.total)} combined points. {sh_*100:.0f}% of games scored that many."))
sh2, vals2 = share_of("total", me_.total, True)
cands.append(("DEFENSIVE SLOG", sh2, vals2, me_.total, True, f"Just {int(me_.total)} combined points. {sh2*100:.0f}% of games scored that few."))
_ex = {"DEFENSIVE SLOG"} if sh_ <= sh2 else {"SHOOTOUT"}
cands = sorted([c for c in cands if c[0] not in _ex], key=lambda c: c[1])[:3]
DARKT = min(TEAMS2, key=lambda t_: lum(hx(COL[t_])))
rm_cells = []
for lab, share, vals, v, low_rare, sent in cands:
    hot = share <= .1
    big_ = f"Top {max(1, round(share*100))}%" if share < .5 else "Typical"
    rm_cells.append(f'''<div class="rw"><div class="rmk">{lab} <span class="rmv" style="color:{COL[WIN] if hot and not TIE else INK}">{big_}</span></div>
<div class="rms">{sent}</div></div>''')
rarity_html = "".join(rm_cells)


def replay_grid():
    """Every replayed final, winning margin by total points, share of 20,000 (same draws as Deserve to win)."""
    _g0 = GAMES[GAMES.home_score.notna() & GAMES.game_id.isin(ASOF)]
    _f = pd.Series(list(zip(_g0[["home_score", "away_score"]].max(axis=1).astype(int), _g0[["home_score", "away_score"]].min(axis=1).astype(int)))).value_counts()
    _f = _f[(_f.values >= 20) & np.array([a != b for a, b in _f.index])]; _hi, _lo = np.array([k[0] for k in _f.index]), np.array([k[1] for k in _f.index]); _lw = np.log(_f.values)
    rh, ra = np.maximum(RP["h"], 0), np.maximum(RP["a"], 0); hw = RP["h"] - RP["a"] > 0; up, dn = np.where(hw, rh, ra), np.where(hw, ra, rh)
    gum = np.random.default_rng(11).gumbel(size=(len(rh), len(_hi)))
    ix = (_lw[None] - ((up[:, None] - _hi) ** 2 + (dn[:, None] - _lo) ** 2) / (2 * 2.5 ** 2) + gum).argmax(1)
    h_, a_ = np.where(hw, _hi[ix], _lo[ix]), np.where(hw, _lo[ix], _hi[ix]); m_, t_ = h_ - a_, h_ + a_
    rows = [(AWAY, "8+", -99, -8), (AWAY, "4-7", -7, -4), (AWAY, "1-3", -3, -1),
            (HOME, "1-3", 1, 3), (HOME, "4-7", 4, 7), (HOME, "8+", 8, 99)]
    cols = [("≤20", -9, 20), ("21-30", 21, 30), ("31-40", 31, 40), ("41-50", 41, 50), ("51+", 51, 999)]
    v = np.array([[100 * ((m_ >= lo) & (m_ <= hi) & (t_ >= a) & (t_ <= b)).mean() for _, a, b in cols] for _, _, lo, hi in rows])
    fm, ft = HS - AS, HS + AS; out = ""
    fvh = _dh >= .5; own = [i for i, r_ in enumerate(rows) if (r_[0] == HOME) == fvh]   # the likeliest box belongs to the team that won more replays
    # the modeled final: the average replay, rounded to the nearest final football actually produces (20+ since 1999), same winner
    eh, ea = max(RP["tot"] + RP["m"], 0) / 2, max(RP["tot"] - RP["m"], 0) / 2; fu, fd = (eh, ea) if fvh else (ea, eh)
    k_ = int(np.argmin((fu - _hi) ** 2 + (fd - _lo) ** 2 - .8 * _lw)); mf = (int(_hi[k_]), int(_lo[k_])) if fvh else (int(_lo[k_]), int(_hi[k_]))
    bi = next(i for i, r_ in enumerate(rows) if r_[2] <= mf[0] - mf[1] <= r_[3]); bj = next(j for j, c_ in enumerate(cols) if c_[1] <= sum(mf) <= c_[2])
    MF.update(home=mf[0], away=mf[1], n=int(_f.iloc[k_]))
    for i, ((tm, lab, lo, hi), vals) in enumerate(zip(rows, v)):
        tds = ""
        if TIE and i == 3:   # the real final sits on the line between the two teams; the replays always find a winner
            out += "<tr><th>Tied</th>" + "".join(f'<td style="outline:2.5px solid {INK};outline-offset:-2px;white-space:nowrap">{AS}-{HS}</td>' if a <= ft <= b else "<td></td>" for _, a, b in cols) + "</tr>"
        for j, ((_, a, b), x) in enumerate(zip(cols, vals)):
            k = .5 + .5 * x / v.max(); st_ = f"color:{COL[tm]};"
            if (i, j) == (bi, bj): st_ = f"background:{COL[tm]};color:{PAPER};border-radius:3px;"; k = 1
            if lo <= fm <= hi and a <= ft <= b: st_ += f"outline:2.5px solid {INK};outline-offset:-2px;"
            tds += f'<td style="{st_}"><span style="opacity:{k:.2f}">{x:.1f}</span></td>'
        out += f'<tr><th style="color:{COL[tm]}">{NICK[tm]} by {lab}</th>{tds}</tr>'
    tie = 100 * (m_ == 0).mean(); ft_ = HOME if mf[0] > mf[1] else AWAY; ot_ = OPP[ft_]
    chip = (f'<div class="mfin"><span class="mfk">MODELED FINAL</span><span class="mfs" style="background:{COL[ft_]}">{NICK[ft_]} {max(mf)}, {NICK[ot_]} {min(mf)}</span></div>')
    return (f'<table class="rg{" tied" if TIE else ""}"><tr><th>Total points</th>{"".join(f"<th class=c>{c[0]}</th>" for c in cols)}</tr>{out}</table>{chip}'
            f'<div class="rgn">% of 20,000 replays, field goal and fumble luck evened out. Shaded: modeled final. Outlined: real final.</div>')
MF = {}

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
allg = pd.concat([pd.read_csv(ROOT / "data/scores_1920_1998.csv")[["home_score", "away_score"]], GAMES[GAMES.home_score.notna() & GAMES.game_id.isin(ASOF)][["home_score", "away_score"]]])   # games on or before this one
hi = allg[["home_score", "away_score"]].max(axis=1); lo = allg[["home_score", "away_score"]].min(axis=1)
nscore = int(((hi == max(HS, AS)) & (lo == min(HS, AS))).sum())
sgm = f"★ SCORIGAMI · FIRST {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920" if nscore <= 1 else f"NO SCORIGAMI · {ordn(nscore)} {max(HS,AS)}–{min(HS,AS)} FINAL SINCE 1920".upper()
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
_dt = LOSE if TIE and DW < .5 else WIN
hero.append((30 + abs(DW - .5) * 40, (f"{(DW if _dt == WIN else 1 - DW)*100:.0f}%", "DESERVE-TO-WIN", f"Replays the {NICK[_dt]} won", _dt)))
if abs(sw.hwpa) < .2: hero.append((20, (f"{abs(sw.hwpa)*100:.0f}%", "SWING ON ONE SNAP" if HIDDEN else "BIGGEST SWING ON ONE SNAP", ptitle(sw, True), HOME if sw.hwpa > 0 else AWAY)))
if nscore <= 1: hero.append((200, (f"{max(HS,AS)}–{min(HS,AS)}", "SCORIGAMI", "First time since 1920", WIN)))
hero = [h for _, h in sorted(hero, key=lambda x: -x[0])]
hero = [tuple(h) for h in STORY.get("hero", [])] or hero[:4]
hero = [(n, k.replace("PASSING YARDS", "PASS YARDS").replace("RECEIVING YARDS", "REC YARDS").replace("RUSHING YARDS", "RUSH YARDS").replace("DESERVE-TO-WIN", "DESERVE TO WIN").replace("BIGGEST UPSET OF 2026", "BIGGEST UPSET, 2026"), " · ".join(x_.split(" · ")[:1]).split(", 0 TD")[0], c) for n, k, x_, c in hero]
hero_html = "".join(f'<div class="hc"><div class="hn" style="color:{COL[c]}">{n}</div><div><div class="hk">{k}</div><div class="hs">{s}</div></div></div>' for n, k, s, c in hero[:4])
date_s = pd.to_datetime(gm.gameday).strftime("%A, %B %-d, %Y")
from brand import team_logo_em as _tle  # noqa: E402
team_logo_em = lambda sp, t: _tle(sp, t).replace("/logos/nfl/", "/logos/nfl_full/").replace("width:0.95em", "width:1.3em")
headline = (f'<span class="w" style="color:{COL[WIN]}">{team_logo_em("nfl", WIN)}{NICK[WIN]} {SC[WIN]}</span>, <span style="color:{COL[LOSE]}">{team_logo_em("nfl", LOSE)}{NICK[LOSE]} {SC[LOSE]}</span>')
sp_ = float(gm.spread_line); fav_ = HOME if sp_ > 0 else AWAY; dog_ = OPP[fav_]
res_fav = SC[fav_] - SC[dog_]
cov_ = (fav_ if res_fav > abs(sp_) else dog_ if res_fav < abs(sp_) else None)
ats_ = f"{NICK[cov_]} covered by {abs(res_fav - abs(sp_)):g}" if cov_ else "Push"
su_ = "tie" if TIE else "pick’em" if sp_ == 0 else ("upset" if SC[dog_] > SC[fav_] else "favorite won")
vline = (f"<b>Pregame line:</b> {NICK[fav_]} −{abs(sp_):g}" if sp_ else "<b>Pregame line:</b> Pick’em") + (f" · Over/under {float(gm.total_line):g} ({'over' if HS + AS > gm.total_line else 'under' if HS + AS < gm.total_line else 'push'}, {HS+AS} scored)" if pd.notna(gm.total_line) else "") + f" · <b>{ats_}</b> ({su_})"
kicker = STORY.get("kicker", f"{hero[0][0]} {hero[0][1]}".upper() if hero else f"{NICK[WIN].upper()} WIN")
deck = STORY.get("deck", "")

import sys as _s; _s.path.insert(0, str(ROOT.parent)); from brand import brand_html, masthead_html, team_logo, team_logo_em
BRAND = brand_html(36, sport="football", word=21)
MAST = masthead_html('football')
# ================================================================ HTML
html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1200px;height:1553px;background:{PAPER};color:{INK};font-family:Inter,sans-serif;padding:20px 48px 0;position:relative}}
table,.chip,.sl{{font-variant-numeric:tabular-nums}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-start}}
.kick{{font-weight:800;letter-spacing:.14em;font-size:14px;color:{ACCENT};margin:2px 0 6px}}
h1{{font-family:Inter,sans-serif;font-weight:800;font-size:44px;letter-spacing:-.03em;line-height:1}} 
.meta{{text-align:right;display:flex;flex-direction:column;align-items:flex-end;gap:4px}} .dline{{position:absolute;left:0;right:0;top:37px;text-align:center;font-family:Inter,sans-serif;font-size:17px;font-weight:700;pointer-events:none}} .cond{{font-size:14px;color:{INK};margin-top:4px}}
.sub{{font-size:14px;color:{INK};font-weight:600}}
.ls{{border-collapse:collapse;font-size:17px;margin-left:auto;line-height:1.25}} .ls th{{color:{MUTED};font-weight:700;padding:0 8px;font-size:14px}}
.ls td{{padding:0 8px;text-align:center}} .ls td:first-child{{font-weight:800;text-align:left;padding-left:0}} .ls .t{{font-weight:800;border-left:1px solid {INK}33}}
.sgm{{font-size:14px;font-weight:800;letter-spacing:.1em;color:{INK}}} .sgm.yes{{color:{ACCENT}}}
.dbl{{border-top:3px solid {INK};border-bottom:1px solid {INK};height:7px;margin:10px 0 10px}}
.deck{{font-family:Inter,sans-serif;font-weight:500;font-size:17px;line-height:1.35}}
.hero{{display:grid;grid-template-columns:repeat(4,1fr);margin-top:10px;border-top:1px solid {INK}40;border-bottom:1px solid {INK}40}}
.hc{{display:flex;gap:12px;align-items:center;padding:5px 14px;border-left:1px solid {INK}22}} .hc:first-child{{border-left:0;padding-left:0}}
.hn{{white-space:nowrap;font-family:Inter,sans-serif;font-weight:700;font-size:34px;line-height:.95;letter-spacing:-.02em}}
.hk{{font-size:14px;font-weight:800;letter-spacing:.08em;line-height:1.2}} .hs{{font-size:14px;color:{INK};line-height:1.3;margin-top:2px}}
.sec{{border:1px solid {INK}40;border-top:4px solid {INK};background:#F8F4EC;margin-top:14px;padding:8px 14px 10px}} .sec svg{{max-width:100%;height:auto;display:block}}
.sh{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px;gap:14px}}
.sh h2{{font-weight:800;letter-spacing:.12em;font-size:14px;white-space:nowrap}} .sh span{{font-size:14px;color:{INK};text-align:right;line-height:1.3}}
svg text.ax{{font:600 14px Inter;fill:{MUTED};letter-spacing:.05em}} svg text.side{{font:800 14px Inter;letter-spacing:.12em}}
svg text.seg{{font:700 14px Inter}} svg text.at{{font:800 14px Inter;letter-spacing:.04em}} svg text.as{{font:500 14px Inter;fill:{INK}}}
svg text.lt{{font:500 14px Inter;fill:{INK}}} svg text.lv{{font:800 17px Inter}} svg text.ld{{font-family:Inter;font-size:14px}}
svg text.axt{{font:800 14px Inter;fill:{MUTED};letter-spacing:.08em}} svg text.ql{{font:800 14px Inter;fill:{INK};fill-opacity:.55;letter-spacing:.12em}}
svg text.sn{{font:700 14px Inter;paint-order:stroke;stroke:#F8F4EC;stroke-width:3px;stroke-linejoin:round}} svg text.sn tspan.rk{{font-weight:500;font-size:14px}} svg text.axd{{font:800 14px Inter;fill:{INK};letter-spacing:.08em}}
svg text.pt{{font:700 14px Inter;fill:{MUTED};letter-spacing:.08em}} svg text.pg{{font:800 14px Inter;fill:{ACCENT};letter-spacing:.12em}}
svg text.pl{{font:600 14px Inter;fill:{INK}}} svg text.pv{{font:800 14px Inter}}
.sleg{{font-size:14px;color:{INK};margin-top:1px}} .sleg b{{font-weight:800}}
.top{{display:grid;grid-template-columns:1fr 340px;gap:14px}}
.mid2{{display:grid;grid-template-columns:640px 432px;gap:32px}}
.cap{{font-size:14px;line-height:1.38;margin-top:6px}} .cap b{{font-weight:800}}
.dr{{display:grid;grid-template-columns:1fr 300px 1fr;gap:10px;align-items:center;padding:3px 6px;border-bottom:1px solid {INK}14}} .dr:last-child{{border-bottom:0}} .dr.hl{{background:{INK}0a}}
.dn{{display:flex;flex-direction:column;min-width:0}} .dn .sl{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .dn.r{{text-align:right}} .dm{{text-align:center}} .dp{{font-size:14px;font-weight:800;letter-spacing:.1em;line-height:1.1}} .dp b{{letter-spacing:.02em;margin-left:4px}} .st{{color:{ACCENT};margin-right:4px}}
svg text.dv{{font:800 14px Inter}}
.tr{{display:grid;grid-template-columns:34px 1fr 44px 60px 44px 1fr;gap:8px;align-items:center;padding:5px 4px;border-bottom:1px solid {INK}14}} .tr:last-child{{border-bottom:0}} .tr.hl{{background:{INK}0b}}
.tr.th{{height:26px;align-items:end;font-size:14px;font-weight:800;letter-spacing:.1em;color:{MUTED};padding:0 4px 4px;border-bottom:1.5px solid {INK}}} .tr .r{{text-align:right}}
.tr b{{font-family:Inter,sans-serif;font-size:17px;display:block;line-height:1.1}} .tr em{{font-style:normal;font-size:14px;color:{INK};display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .tr>span{{min-width:0}} .tr b{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.tp{{font-size:14px;font-weight:800;letter-spacing:.1em}} .st{{font-style:normal;color:{ACCENT};margin-right:3px}} .ev{{font-size:17px;font-variant-numeric:tabular-nums}}
.pill{{justify-self:center;color:{PAPER};font-size:14px;font-weight:800;padding:3px 7px;border-radius:10px;white-space:nowrap;font-variant-numeric:tabular-nums}}
.qr{{display:grid;grid-template-columns:34px 1fr 44px 60px 44px 1fr;gap:8px;align-items:center;padding:1px 4px;border-bottom:1px solid {INK}14}} .qr.hl{{background:{INK}0b}}
.qr>.ql2{{grid-column:1/3}} .qr>*:nth-child(2){{grid-column:3}}
.qr.th{{height:22px;align-items:end;font-size:14px;font-weight:800;letter-spacing:.1em;color:{MUTED};padding:0 4px 4px;border-bottom:1.5px solid {INK}}} .qr.th>span:first-child{{grid-column:1/3}} .qr .r{{text-align:right}}
.qr.th>span{{white-space:nowrap}} .qr.th>span:nth-child(3){{text-align:center}}
.ql2{{font-size:14px;font-weight:600;white-space:nowrap}} .qv{{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}}
.qr.qg{{padding:4px 4px 1px;border-bottom:0}} .qr.qg>span{{grid-column:3/6;text-align:center;font-size:14px;font-weight:800;letter-spacing:.14em;color:{ACCENT};white-space:nowrap}}
.mx{{display:grid;grid-template-columns:1fr 2px 1fr;gap:16px}} .mx .dv{{background:{INK};margin:-2px 0}} .sc svg{{width:100%!important;height:auto}} .sct{{height:26px;display:flex;align-items:flex-end;font-size:14px;font-weight:800;letter-spacing:.12em;color:{INK};padding-bottom:3px;border-bottom:1.5px solid {INK}}} .scn{{font-size:14px;color:{INK};line-height:1.35;margin:4px 0 2px}} .scn i{{font-style:normal;font-weight:700}}
.pr{{display:grid;grid-template-columns:1fr 46px 104px 46px 1fr;align-items:center;gap:8px;padding:3px 0;border-bottom:1px solid {INK}1a}} .pr:last-child{{border-bottom:0}}
.pr.hl{{background:{INK}0d}}
.pn{{display:flex;flex-direction:column}} .pn.r{{text-align:right}}
.nm{{font-family:Inter,sans-serif;font-weight:700;font-size:17px;line-height:1.1}} .sl{{font-size:14px;color:{INK};font-weight:500;line-height:1.25}}
.chip{{text-align:center;font-weight:800;font-size:14px;padding:4px 0;border:1.5px solid var(--c);color:var(--c)}} .chip.w{{background:var(--c);color:{PAPER}}}
.mid{{text-align:center}} .pos{{font-size:14px;font-weight:800;letter-spacing:.1em;line-height:1.3;white-space:nowrap}} .edge{{font-size:14px;font-weight:800}}
.star{{display:block;font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}}
.leg{{display:flex;gap:12px;font-size:14px;color:{MUTED};margin-top:2px}} .leg i{{display:inline-block;width:9px;height:9px;border-radius:50%;background:{INK}99;margin-right:4px;vertical-align:-1px}}
.leg i.d{{border-radius:0;transform:rotate(45deg);background:none;border:1.8px solid {INK}99;width:8px;height:8px}}
.two{{display:grid;grid-template-columns:550px 1fr;gap:14px}} .two>.sec:last-child{{display:flex;flex-direction:column}} .two>.sec:last-child .ph{{flex:1;align-content:center}} .potg2{{margin-top:6px}}
.verdict{{font-family:Inter,sans-serif;font-weight:700;font-size:17px;line-height:1.1}}
.meter{{margin-top:8px}} .mk{{display:flex;justify-content:space-between;font-size:14px;font-weight:800;letter-spacing:.1em}}
.mbar{{display:flex;height:22px;margin-top:3px}} .mbar div{{display:flex;align-items:center;padding:0 8px;color:{PAPER};font-weight:800;font-size:14px;overflow:hidden;white-space:nowrap}}
.mnote{{font-size:14px;color:{MUTED};margin-top:4px}}
.ph{{display:grid;grid-template-columns:104px 1fr;gap:10px;align-items:start;padding:4px 0;border-top:1px solid {INK}22}} .ph:first-of-type{{margin-top:8px}}
.pk{{font-size:14px;font-weight:800;letter-spacing:.1em;display:flex;flex-direction:column;gap:2px;align-items:flex-start}} .pe{{color:{PAPER};font-size:14px;padding:1px 6px;letter-spacing:.08em}}
.pt2{{font-size:14px;line-height:1.4}}
.potg{{display:flex;gap:12px;align-items:center;padding-top:6px;border-top:1px solid {INK}33}}
.potg .big{{font-family:Inter,sans-serif;font-weight:700;font-size:34px;line-height:1}}
.potg .k{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .potg .n{{font-family:Inter,sans-serif;font-weight:800;font-size:17px}}
.potg .s{{font-size:14px;color:{MUTED};line-height:1.35}}
.wtab{{margin-top:6px;padding-top:7px;border-top:1px solid {INK}33}} .wh{{display:flex;justify-content:space-between;align-items:baseline;font-size:14px;font-weight:800;letter-spacing:.1em;color:{ACCENT}}}
.wst{{font-size:14px;color:{INK};letter-spacing:0;font-weight:500}}
.wgrid{{margin-top:4px}} .wl{{display:flex;gap:8px;font-size:14px;line-height:1.45;white-space:nowrap;border-bottom:1px solid {INK}14}} .wk{{width:44px;flex:none;font-weight:800;font-size:14px;letter-spacing:.04em}}
.wi{{flex:1;white-space:nowrap}} .wi i{{font-style:normal;color:{MUTED};font-size:14px}} .wi em{{font-style:normal;font-weight:800;font-variant-numeric:tabular-nums}} .wnote{{font-size:14px;color:{MUTED};margin-top:4px}}
.wt{{font-size:14px;font-weight:800;letter-spacing:.1em;padding:3px 0 2px;border-bottom:1px solid {INK}22}}
.wr{{display:grid;grid-template-columns:1fr 34px 46px;font-size:14px;line-height:1.5}} .wr .p{{color:{MUTED};font-size:14px}} .wr .v{{text-align:right;font-weight:800;font-variant-numeric:tabular-nums}}
.top>.sec:last-child{{display:flex;flex-direction:column}} .pbw{{flex:1;display:flex;flex-direction:column;justify-content:space-between}} .klist{{margin-top:4px;flex:1;display:flex;flex-direction:column;justify-content:space-between}} .kr{{display:grid;grid-template-columns:20px 1fr auto;gap:6px;align-items:baseline;font-size:14px;line-height:1.3;padding:3px 0;border-top:1px solid {INK}18}}
.kn{{width:16px;height:16px;border-radius:50%;background:{INK};color:{PAPER};font-size:14px;font-weight:800;display:inline-flex;align-items:center;justify-content:center}} .kc{{white-space:nowrap;color:{MUTED};font-variant-numeric:tabular-nums}} .kc b{{color:{INK}}}
svg text.znum{{font:800 14px Inter;fill:{PAPER}}}
.rm{{display:grid;grid-template-columns:repeat(4,1fr);gap:0 24px}} .rmc{{display:flex;flex-direction:column}}
.rmk{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{MUTED};display:flex;justify-content:space-between;align-items:baseline}} .rmv{{font-family:Inter,sans-serif;font-weight:700;font-size:17px;letter-spacing:0;white-space:nowrap}} .rms{{font-size:14px;font-weight:500;line-height:1.3;margin-top:1px}}
svg text.rmt{{font:600 14px Inter;fill:{MUTED};letter-spacing:.06em}}
 .kr{{grid-template-columns:24px 1fr auto;font-size:14px;padding:6px 0;align-items:center}} .kq{{font-size:14px;font-weight:800;color:{INK};margin-right:6px}} .kn{{width:20px;height:20px;font-size:14px}}
.potg2{{margin-top:8px;border-top:1px solid {INK}33;padding-top:7px}} .pk2{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .pk2 span{{color:{MUTED};font-weight:600;letter-spacing:.02em;margin-left:6px}}
.pg2{{display:flex;justify-content:space-between;align-items:center;border-left:5px solid var(--c);padding:3px 0 3px 10px;margin-top:3px;background:{INK}08}}
.pn2{{font-family:Inter,sans-serif;font-weight:800;font-size:22px;color:var(--c);line-height:1.1}} .ps2{{font-size:14px;color:{INK}}}
.ssn{{margin-top:6px;border-top:1.5px solid {INK};padding-top:5px;display:flex;align-items:center;justify-content:space-between;gap:14px}} .ssk{{white-space:nowrap;line-height:1.15;font-size:14px!important}} .ssk span{{display:block;margin-left:0!important;font-size:14px!important}} .ssk{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .ssk span{{color:{INK};font-weight:500;letter-spacing:0;margin-left:6px;font-size:14px}}
.ssr{{display:inline-flex;align-items:center;gap:7px;font-size:14px}} .ssr b{{font-weight:800}} .ssv{{font-weight:800;font-variant-numeric:tabular-nums}} .ssp{{font-size:14px}}
.two>.sec{{display:flex;flex-direction:column}} .two>.sec:last-child{{justify-content:space-between}} .two>.sec:first-child{{justify-content:space-between}}
.p3{{padding:4px 0 4px;border-top:1px solid {INK}55}} .p3c+.p3{{border-top:0}}
.p3h{{display:flex;gap:14px;align-items:baseline}} .p3k{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .p3e{{font-size:14px}} .p3e b{{font-weight:800}}
.p3r{{display:grid;grid-template-columns:172px 1fr 1fr;gap:10px;align-items:center;font-size:14px;padding:0;border-bottom:1px solid {INK}14}} .p3c{{height:18px;font-size:14px;font-weight:800;letter-spacing:.1em;border-bottom:1.5px solid {INK}}} .p3c span:first-child{{font-weight:500;letter-spacing:0;font-size:14px}}
.p3l em{{display:block;font-style:normal;font-size:14px;color:{INK};line-height:1.1}} .p3v{{display:flex;align-items:center;gap:7px;white-space:nowrap}} .p3v b.s{{font-size:14px}} .p3v b{{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums}} .p3v i{{font-style:normal;font-size:14px}}
.p3t{{font-size:14px;line-height:1.28;margin-top:1px}}
.vd{{border-top:1px solid {INK}33;padding-top:5px;margin-top:7px}} .vk{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .vd p{{font-size:14px;line-height:1.4;margin-top:2px}} .vd p b{{font-weight:800}}
.pn3{{font-family:Inter,sans-serif;font-weight:800;font-size:17px}} .pp3{{font-size:14px;font-weight:700}}
.im{{display:grid;grid-template-columns:44px 1fr 1fr 1fr;gap:6px;font-size:14px;line-height:1.5;border-bottom:1px solid {INK}14}} .im b{{font-weight:800}} .im i{{font-style:normal;font-size:14px}}
.bl{{font-size:14px;margin-top:4px;color:{INK}}} .bl b{{font-weight:800}}
.pc2{{display:flex;gap:6px;padding-right:8px}} .pc2 div{{background:var(--c);color:{PAPER};text-align:center;padding:4px 9px;min-width:62px}} .pc2 b{{display:block;font-size:17px;line-height:1.1}} .pc2 span{{font-size:14px;letter-spacing:.04em;text-transform:uppercase;white-space:nowrap}}
.vline{{font-size:14px;color:{INK};margin-top:8px}} .vline b{{font-weight:800}}
.foot{{align-items:center;position:absolute;bottom:8px;left:48px;right:48px;display:flex;justify-content:space-between;gap:24px;font-size:14px;color:{MUTED};line-height:1.4;border-top:1px solid {INK}44;padding-top:6px}}
.rg{{width:100%;border-collapse:collapse;font-size:14px;line-height:1.42;font-variant-numeric:tabular-nums}} .rg th{{text-align:left;font-weight:700;white-space:nowrap}} .rg th.c{{text-align:center;color:{INK}}} .rg td{{text-align:center;font-weight:700}}
.rgn{{font-size:14px;margin-top:3px}} .sc svg{{width:83%!important;margin:0 auto}} body>.rep>.sec{{padding-bottom:6px!important}} .rw4{{flex:1;display:flex;flex-direction:column;justify-content:space-between}} .rw{{border-top:1px solid {INK}22;padding-top:5px}} .rw:first-child{{border-top:0;padding-top:0}} .rw .rmk{{color:{INK}}} .rw .rms{{font-size:14px;color:{INK}}}
.top{{grid-template-columns:1fr 432px}} .eq{{grid-template-columns:1fr 1fr!important}} .two.eq>.sec{{justify-content:flex-start!important}} .rg{{font-size:14px;line-height:1.52}} .rg th.c{{font-size:14px}} .dw .rgn{{font-size:14px;line-height:1.3;margin-top:5px}}
.mfin{{display:flex;align-items:center;justify-content:space-between;margin-top:7px}} .mfk{{font-size:14px;font-weight:800;letter-spacing:.1em}} .mfs{{color:{PAPER};font-weight:800;font-size:17px;padding:4px 11px;border-radius:4px}}
.drv .sh{{margin-bottom:4px}} .cy2{{display:grid;grid-template-columns:1fr 1fr;gap:18px;flex:1}} .cy2>div{{display:flex;flex-direction:column;justify-content:space-between}}
.pg{{border-left:5px solid var(--c);background:{INK}0a;padding:6px 12px 7px}} .pgk,.cyk{{font-size:14px;font-weight:800;letter-spacing:.12em;color:{ACCENT}}} .cyk{{margin:9px 0 3px}}
.pgr{{display:grid;grid-template-columns:104px 1fr;align-items:center;margin-top:2px}} .pgw{{font-size:34px;font-weight:800;color:var(--c);letter-spacing:-.02em}} .pgr b{{font-size:22px;color:var(--c)}} .pgr i,.cy i{{font-style:normal;font-size:14px;color:{MUTED};font-weight:600}} .pgr em,.cy em{{display:block;font-style:normal;font-size:14px;line-height:1.25}}
.cyh{{display:flex;align-items:center;gap:4px;white-space:nowrap}} .chg{{margin-left:auto;font-size:14px;font-weight:500;color:{INK}}} .chg b{{font-size:17px;font-weight:800}} .ce{{color:{MUTED};font-size:14px}} .ct{{border-bottom:0!important;border-top:1.5px solid {INK}}} .cyh{{font-size:14px;font-weight:800;border-bottom:1.5px solid {INK};padding-bottom:3px}} .cy{{display:grid;grid-template-columns:62px 1fr;align-items:center;padding:2px 0;border-bottom:1px solid {INK}14;white-space:nowrap}} .cy>span:last-child{{overflow:hidden}} .cy b{{font-size:14px}} .cw{{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums}} .cy em{{font-size:14px;overflow:hidden;text-overflow:ellipsis}}
.bv{{font-size:34px;font-weight:800;letter-spacing:-.02em;line-height:1.25}} .bv i{{font-style:normal;font-size:14px;font-weight:600;letter-spacing:0;margin-left:8px}} .ur2{{display:flex;justify-content:space-between;font-size:14px;font-weight:700;padding:2px 0;border-bottom:1px solid {INK}14}} .vv .verdict{{font-size:17px}} .u3{{display:grid;grid-template-columns:1fr 1fr 1fr;margin-top:8px}} .uc{{padding:0 16px}} .uc:first-child{{padding-left:0}} .uc:last-child{{padding-right:0}} .uc+.uc{{border-left:1px solid {INK}33}}
.uh{{display:flex;justify-content:space-between;align-items:baseline;font-size:14px}} .uh>b{{font-size:17px}} .uh i{{font-style:normal;font-size:14px;font-weight:500;color:{MUTED}}} .uh{{white-space:nowrap;border-bottom:1px solid {INK}33;padding-bottom:3px}} .us{{font-size:14px;color:{MUTED};border-bottom:1px solid {INK}33;padding-bottom:3px}}
.ur{{display:grid;grid-template-columns:78px 52px 1fr auto;align-items:baseline;font-size:14px;padding:3px 0;border-bottom:1px solid {INK}14;white-space:nowrap}} .ur b{{font-size:17px;font-weight:800;font-variant-numeric:tabular-nums}} .un{{font-weight:800;font-size:14px}} .uc p{{font-size:14px;line-height:1.32;margin-top:4px}}
.klist .kr{{font-size:14px}}
.foot{{white-space:nowrap;color:{INK}}} .bv,.bv i{{line-height:1.3}} .bv{{font-size:22px}} .tr{{grid-template-columns:52px 1fr 50px 60px 50px 1fr;gap:4px}} .tr em,.cy em{{letter-spacing:-.018em}} .tp .st{{margin-right:1px;letter-spacing:0}} .tr .tp{{white-space:nowrap}} .hk{{white-space:nowrap}} .pgr{{grid-template-columns:112px 1fr}} .two.mw{{grid-template-columns:1.05fr .95fr!important}} .deck{{line-height:1.3}} .cy{{align-items:center}} .sh h2,.kick,.hk,.sgm,.tp,.rmk,.pgk,.cyk,.mfk{{letter-spacing:.06em!important}} .sh{{margin-bottom:4px}}
.tr em{{line-height:1.2}} .hs{{line-height:1.2}} .rgn{{line-height:1.25}} .cy i,.pgr i{{font-weight:600}}
</style></head><body>
{MAST}<div class="dline">{date_s}</div><div class="hdr"><div><div class="kick">{kicker}</div><h1>{headline}</h1><div class="vline">{vline}</div><div class="cond">{cond_s}</div></div>
<div class="meta"><div class="sgm{' yes' if nscore <= 1 else ''}">{sgm}</div>{lines_html}<div class="sub">{HOME} {rec(HOME)} · {AWAY} {rec(AWAY)}</div></div></div>
<div class="dbl"></div>
<p class="deck">{deck}</p>
<div class="hero">{hero_html}</div>
<div class="top">
 <div class="sec"><div class="sh"><h2>HOW IT SWUNG</h2><span>{NICK[HOME]} win chance after every play.{' Numbers match the plays below.' if len(NICK[HOME]) <= 7 else ''}</span></div>{wp_svg}</div>
 <div class="sec dw"><div class="sh"><h2>DESERVE TO WIN</h2><span><b style="color:{COL[WIN] if DW >= .5 else COL[LOSE]};font-size:22px">{NICK[WIN] if DW >= .5 else NICK[LOSE]} {max(DW, 1-DW)*100:.0f}%</b></span></div>{replay_grid()}</div>
</div>
<div class="sec drv"><div class="sh"><h2>DRIVE BY DRIVE</h2><span>Yards under each result. Red outline: turnover, stopped on 4th down or missed kick.</span></div>{drive_line()}</div>
<div class="two eq"><div class="sec"><div class="sh"><h2>{tp_title}</h2><span>{NICK[WIN]} win chance, {"ties left out" if TIE else "before and after the play"}</span></div>{stand_svg}</div>
<div class="sec"><div class="sh"><h2>HOW RARE</h2><span>Against all {len(GT):,} decided games since 2022</span></div><div class="rw4">{rarity_html}</div></div></div>
<div class="two eq mw"><div class="sec"><div class="sh"><h2>THE MATCHUPS</h2><span>EPA: expected points added · ★ top offensive edge</span></div><div class="pbw">{pb_html}</div></div>
<div class="sec"><div class="sh"><h2>{"WHO SWUNG IT" if TIE else "WHO WON IT"}</h2><span>Half of each play goes to the player, half to teammates</span></div>{who_html}</div></div>
<div class="sec vv"><div class="sh"><h2>THE VERDICT</h2><span>Same math as Deserve to win. Points vs. an average team. Season rank, arrow: last 4 games.</span></div>
 <div class="verdict">{auto_head}</div><div class="u3">{ball_col(AWAY)}{ball_col(HOME)}{st_col()}</div></div>
<div class="foot"><div><b>EPA</b>: points added vs. an average play. Win chance and Deserve to win are our own models.</div><div>Data: nflverse, FiveThirtyEight, ESPN · Gamble responsibly. 21+.</div></div>
</body></html>'''
OUT = Path(_os.environ.get("RECAP_OUT") or ROOT.parent / f"graphics/nfl/{gm.gameday}") / f"NFL Recap {AWAY} at {HOME}"; OUT.parent.mkdir(parents=True, exist_ok=True)
HT = ROOT / "raw/html" / f"{GID}.html"; HT.parent.mkdir(parents=True, exist_ok=True)
HT.write_text(html)
# only spacing gives way when a game runs long; text sizes never change (Eric, Dec 22: one text scale on the whole page)
TIERS = ["", ".dbl{margin:7px 0!important} .hc{padding:3px 14px!important} .sec{margin-top:9px!important}",
         ".sec{padding:6px 14px 7px!important} .kr{padding:3px 0!important}", ".tr{padding:2px 4px!important} .cy{padding:1px 0!important} .sec{margin-top:8px!important}",
         ".vline{margin-top:4px!important} .sh{margin-bottom:2px!important} .sec{margin-top:7px!important} .dbl{margin:5px 0!important}",
         ".tr{padding:0 4px!important} .sec{padding:5px 14px 5px!important;margin-top:6px!important} .rgn,.rms{line-height:1.15!important}",
         ".tr b,.tr em{line-height:1.12!important} .ur2{padding:0!important} .bv{line-height:1.12!important} .uh{line-height:1.2!important} .deck{line-height:1.25!important;margin:0!important}"]
PAGE = {}   # what the rendered page measured: cut-off text, text sizes, overlap (qc.page fails the recap on any of them)
HEROFIT = """() => {const h = document.querySelector('.hero'); if (h && h.scrollWidth > h.clientWidth + 1) for (const e of h.querySelectorAll('.hk')) { e.style.whiteSpace = 'normal'; e.style.lineHeight = '1.15'; }}"""
async def shot():
    from playwright.async_api import async_playwright   # imported here so NO_RENDER=1 runs without playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1200, "height": 1553}, device_scale_factor=2)
        css = ""
        for t in TIERS:
            css += t
            HT.write_text(html.replace("</style>", css + "</style>", 1))
            await pg.goto(HT.resolve().as_uri()); await pg.wait_for_timeout(250); await pg.evaluate(HEROFIT)
            ov = await pg.evaluate("Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom)) - document.querySelector('.foot').getBoundingClientRect().top")
            if ov <= -6: break
        if ov < -8:
            n_ = await pg.evaluate("[...document.querySelectorAll('body > .sec, body > .top, body > .two')].length")
            mt = await pg.evaluate("parseFloat(getComputedStyle(document.querySelector('body > .sec')).marginTop)")
            extra = (-ov - 7) / max(n_, 1)
            css2 = css + f" body > .sec, body > .top, body > .two{{margin-top:{mt+extra:.1f}px!important}} body > .top > .sec, body > .two > .sec{{margin-top:0!important}}"
            HT.write_text(html.replace("</style>", css2 + "</style>", 1))
            await pg.goto(HT.resolve().as_uri()); await pg.wait_for_timeout(250); await pg.evaluate(HEROFIT)
            ov = await pg.evaluate("Math.max(...[...document.querySelectorAll('.sec')].map(e=>e.getBoundingClientRect().bottom)) - document.querySelector('.foot').getBoundingClientRect().top")
        # a long name or stat line: tighten the letters a little, then shorten the first name; never a smaller size, never cut off
        await pg.evaluate("""() => {const over = e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 0;
          for (const e of document.querySelectorAll('.tr em, .tr b, .tr span, .cy span, .cy em, .pgr span, .hs, .rms')) if (over(e)) e.style.letterSpacing = '-.035em';
          for (const e of document.querySelectorAll('.cy span')) if (over(e)) { const b = e.querySelector('b'); if (b && b.textContent.includes(' ')) b.textContent = b.textContent.replace(/^(\\S)\\S*\\s+/, '$1. '); }}""")
        clip = await pg.evaluate("[...document.querySelectorAll('body *')].filter(e=>e.scrollWidth>e.clientWidth+1&&e.clientWidth>0&&['SPAN','EM','B','DIV','P','TD'].includes(e.tagName)&&getComputedStyle(e).display!='inline').map(e=>e.className+':'+e.textContent.slice(0,40)+' '+e.scrollWidth+'>'+e.clientWidth)")
        sizes = await pg.evaluate("(()=>{const o={};const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){if(!n.textContent.trim())continue;const e=n.parentElement;if(e.closest('style'))continue;let k=1;const s=e.closest('svg');if(s&&s.viewBox.baseVal&&s.viewBox.baseVal.width)k=s.getBoundingClientRect().width/s.viewBox.baseVal.width;const f=(parseFloat(getComputedStyle(e).fontSize)*k).toFixed(1);(o[f]=o[f]||[]).push(n.textContent.trim().slice(0,14))}return Object.entries(o).map(([k,v])=>k+' x'+v.length+' '+v.slice(0,3).join('|'))})()")
        PAGE.update(clip=clip, sizes=sorted({float(x.split(" x")[0]) for x in sizes}), overlap=round(ov, 1))
        print(GID, "overlap px:", round(ov, 1), "tiers", TIERS.index(t))
        await pg.screenshot(path=str(OUT) + ".png"); await b.close()
if not _os.environ.get("NO_RENDER"): asyncio.run(shot())   # NO_RENDER=1: models + QC only (season sweeps)

def streak_now(t):
    """"W3": the run this game extended or started."""
    n = 0
    for r in reversed(RES[t]):
        if r[0] != RES[t][-1][0]: break
        n += 1
    return f"{RES[t][-1][0]}{n}"

# facts dump for story writing
facts = {**({"tie": True, "ties": TIES} if TIE else {}), "win": WIN, "lose": LOSE, "score": SC, "pre_w": pre_w, "upset_rank": upset_rank, "min_w": min_w, "colors": COL,
         "hero_auto": hero[:6], "turning": [(s[0], s[1], round(s[2], 3), s[3]) for s in steps], "tp_title": tp_title, "tp_cap": tp_cap,
         "rows": [(r[0], {t: (r[1][t][0], r[1][t][1], round(r[1][t][2], 2)) for t in TEAMS2}) for r in rows],
         "phases": ph_w, "offe": offe, "defe": defe, "DW": DW, "potg": (potg["name"], potg.team, potg.wpa, potg.epa, potg_why),
         "best_in_loss": (best_loss["name"], best_loss.team, best_loss.wpa, best_loss.epa) if best_loss is not None else None,
         "ctx": CT, "ann": [(int(r.play_id), r.qtr, r.time, round(r.hwpa, 3), r.desc[:100]) for r in chosen],
         "top_players": PLY.sort_values("imp", ascending=False)[["name", "team", "pos", "epa", "wpa", "imp"]].head(8).round(3).values.tolist(),
         "records": {t: rec(t) for t in (HOME, AWAY)}, "streaks": {t: streak_before(t) for t in (HOME, AWAY)},
         # for social/league_check.py: the final, both records and streaks counting this game, the starting quarterbacks as charted
         "league": {"rows": {t: rec(t) for t in (HOME, AWAY)}, "streaks": {t: streak_now(t) for t in (HOME, AWAY)},
                    "finals": [[AWAY, int(AS), HOME, int(HS), str(gm.gameday)]], "qbs": {t: str(qb[t]["name"]) for t in TEAMS2}}}
import qc as QC
_words = json.dumps([hero[:6], tp_cap, [s[1] for s in steps], STORY], default=str, ensure_ascii=False)
_fum = [(fumbler(r)[0], getattr(r, "fumbled_1_team", None)) for r in kp.itertuples() if r.fumble_lost == 1 and r.interception != 1]
facts["qc"] = QC.run(GID=GID, WIN=WIN, LOSE=LOSE, HOME=HOME, AWAY=AWAY, HS=HS, AS=AS, g=g, gp=gp, PLY=PLY, potg_id=potg_id, kp=kp,
                     dr_labels=DR_LABELS, DW=DW, DTI=DTI, box=box, wp_series=ser, final_home_wp=ser[-1][1], edge=_edge, modeled=MF, words=_words, fumbled=_fum)
if PAGE: QC.page(facts["qc"], **PAGE)
print(GID, "QC", "PASS" if facts["qc"]["pass"] else "FAIL", *facts["qc"]["fails"], *("warn: " + w for w in facts["qc"]["warns"]), sep="\n  ")
facts["verdict"] = auto_head   # The Verdict line, computed
facts["swing_ids"] = SWING_IDS
facts["bigger_swing_not_listed"] = HIDDEN   # write_story.py: no listed play may be called the biggest
facts["dtw"] = {"winner": DW, **{k: v for k, v in DTI.items() if k != "drive_xp"}}
(ROOT / "raw/facts").mkdir(parents=True, exist_ok=True); json.dump(facts, open(ROOT / f"raw/facts/{GID}.json", "w"), indent=1, default=str)

if not _os.environ.get("NO_RENDER"):   # the four phone cards the post carries (Eric, Dec 26), from this same run
    from visual.phone import nfl_recap_cards as NC
    NC.build(globals(), OUT.parent, GID, ROOT / "raw/facts" / f"{GID}_cards.json")
