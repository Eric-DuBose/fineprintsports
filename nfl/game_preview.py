"""Full-page single-game NFL preview (Eric's approved Bears at Bills layout, Dec 19 2026), for any game.

    python nfl/game_preview.py 2026_15_CIN_CAR [--inputs /tmp/pv/inputs] [--out graphics/nfl/2026-12-20] [--cache /tmp/pv/cache]

Needs nfl/raw (python nfl/refresh.py) and a per-game inputs JSON (picks, market, sim grid, injuries, season odds, weather).
Team-level numbers (ranks, last-4 trends, special teams, game log) are computed once for all 32 teams and cached.
Any section without real data is left out or says so; nothing is invented. Layout: 8.5 x 11 (1200x1553 css @2x), Inter only, away first.
"""
import sys, json, math, pickle, pathlib, argparse, statistics
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(ROOT))
from visual.cards import shell, render, XICON, BSKY   # noqa: E402
from inks import game_inks   # noqa: E402

RAW = ROOT / 'raw'
LOGOS = REPO / 'assets/logos'
PAPER, INK, MUTE, GRAY, GOOD = '#F4EFE6', '#1A1612', '#4A4239', '#B9AE9C', '#1F7A3A'
DIVS = {
    'AFC East': ['BUF', 'MIA', 'NE', 'NYJ'], 'AFC North': ['BAL', 'CIN', 'CLE', 'PIT'],
    'AFC South': ['HOU', 'IND', 'JAX', 'TEN'], 'AFC West': ['DEN', 'KC', 'LV', 'LAC'],
    'NFC East': ['DAL', 'NYG', 'PHI', 'WAS'], 'NFC North': ['CHI', 'DET', 'GB', 'MIN'],
    'NFC South': ['ATL', 'CAR', 'NO', 'TB'], 'NFC West': ['ARI', 'LA', 'SF', 'SEA']}
DIV_OF = {t: d for d, ts in DIVS.items() for t in ts}
AFC = {t for d, ts in DIVS.items() if d.startswith('AFC') for t in ts}
AFC_C, NFC_C, AFC_D, NFC_D = '#E2A79C', '#9FB6DA', '#B85A48', '#4F73B0'


def ordn(n): n = int(n); return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def f_epa(x): return "0.00" if abs(x) < .005 else f"{x:+.2f}".replace('-', '−')
def f_pct(x): return f"{100*x:.0f}%"
def f_pts(x): return f"{x:.1f}"
def f_to(x): return f"{x:+.1f}".replace('-', '−')
STATS = {  # key: (label, fmt, higher_is_better, eps, last-4 key)
    'st': ('Special teams points added per game', lambda v: "0.0" if abs(v) < .05 else f"{v:+.1f}".replace('-', '−'), True, .5, 'st4'),
}

# ---------------------------------------------------------------- colors (pair colors come from inks.py)
TN = pd.read_csv(ROOT / 'ref/teams.csv').sort_values('season').drop_duplicates('team', keep='last').set_index('team')
def rgb(c): return tuple(int(c.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))

# ---------------------------------------------------------------- team data (all 32 teams, cached)
def build_team_data():
    sys.path.insert(0, str(ROOT))
    import credit as CR
    G = pd.read_csv(RAW / 'games.csv', low_memory=False)
    g26 = G[(G.season == 2026) & (G.game_type == 'REG')]
    done = g26[g26.home_score.notna()].copy()
    D = pd.read_pickle(ROOT / 'data/pbp_2026_house.pkl')
    D = D[D.game_id.isin(done.game_id)]
    S = D[D.play_type.isin(['pass', 'run']) & (D.qb_kneel != 1) & (D.qb_spike != 1) & D.epa_h.notna()].copy()
    S['expl'] = ((S.play_type == 'pass') & (S.yards_gained >= 20)) | ((S.play_type == 'run') & (S.yards_gained >= 10))
    S['dropback'] = S.qb_dropback == 1
    # third downs the league's way: converted over converted plus failed, kneels and spikes included, first downs by penalty not
    T3 = pd.read_csv(RAW / 'pbp_2026.csv.gz', low_memory=False, usecols=['game_id', 'posteam', 'defteam', 'third_down_converted', 'third_down_failed'])
    T3 = T3[T3.game_id.isin(done.game_id) & ((T3.third_down_converted == 1) | (T3.third_down_failed == 1))]
    def third(side, t, gids): return T3[(T3[side] == t) & T3.game_id.isin(gids)].third_down_converted.mean()

    def team_games(t):
        return list(done[(done.home_team == t) | (done.away_team == t)].sort_values('week').game_id)

    def off_stats(df):
        db = df[df.dropback]; ru = df[(df.play_type == 'run') & (df.qb_scramble != 1)]
        return dict(epa=df.epa_h.mean(), sr=df.success.mean(), pass_epa=db.epa_h.mean(), rush_epa=ru.epa_h.mean(),
                    expl=df.expl.mean(), sack=db.sack.mean())
    TEAMS = sorted(set(done.home_team) | set(done.away_team))
    rows = {}
    for t in TEAMS:
        gids = team_games(t); l10 = set(gids[-4:])
        o = S[S.posteam == t]; d = S[S.defteam == t]
        so, sd = off_stats(o), off_stats(d)
        so10, sd10 = off_stats(o[o.game_id.isin(l10)]), off_stats(d[d.game_id.isin(l10)])
        for x, side, g in ((so, 'posteam', gids), (sd, 'defteam', gids), (so10, 'posteam', l10), (sd10, 'defteam', l10)): x['third'] = third(side, t, g)
        tg = done[done.game_id.isin(gids)]
        pf = np.where(tg.home_team == t, tg.home_score, tg.away_score); pa = np.where(tg.home_team == t, tg.away_score, tg.home_score)
        l10m = tg.game_id.isin(l10).values
        P = D[D.game_id.isin(gids)]; P10 = P[P.game_id.isin(l10)]
        tov = lambda X, a, b: ((X[a] == t) & ((X.interception == 1) | (X.fumble_lost == 1))).sum()
        give, take = tov(P, 'posteam', 0), tov(P, 'defteam', 0)
        give10, take10 = tov(P10, 'posteam', 0), tov(P10, 'defteam', 0)

        def rz(P_, side):
            x = P_[(P_.posteam == t) if side == 'o' else (P_.defteam == t)]
            x = x[x.fixed_drive.notna() & x.down.notna()]
            dr = x.groupby(['game_id', 'fixed_drive']).agg(minyl=('yardline_100', 'min'), res=('fixed_drive_result', 'last'))
            dr = dr[dr.minyl <= 20]
            return (dr.res == 'Touchdown').mean()
        rows[t] = dict(n=len(gids), pf=float(pf.mean()), pa=float(pa.mean()), pf10=float(pf[l10m].mean()), pa10=float(pa[l10m].mean()),
                       to_diff=float((take - give) / len(gids)), to_diff10=float((take10 - give10) / len(l10)),
                       rz_off=rz(P, 'o'), rz_def=rz(P, 'd'), rz_off10=rz(P10, 'o'), rz_def10=rz(P10, 'd'),
                       **{f'o_{k}': v for k, v in so.items()}, **{f'd_{k}': v for k, v in sd.items()},
                       **{f'o10_{k}': v for k, v in so10.items()}, **{f'd10_{k}': v for k, v in sd10.items()})
    T = pd.DataFrame(rows).T.astype(float)
    hi_better = {'pf', 'o_epa', 'o_sr', 'o_pass_epa', 'o_rush_epa', 'o_expl', 'o_third', 'rz_off', 'to_diff', 'd_sack'}
    lo_better = {'pa', 'd_epa', 'd_sr', 'd_pass_epa', 'd_rush_epa', 'd_expl', 'd_third', 'rz_def', 'o_sack'}
    ranks = {c: T[c].rank(ascending=c in lo_better, method='min').astype(int) for c in hi_better | lo_better}
    # special teams points added per game (house kick/punt model), season and last 4
    Draw = pd.read_csv(RAW / 'pbp_2026.csv.gz', low_memory=False)
    Hh = pd.read_pickle(ROOT / 'data/pbp_2026_house.pkl')
    hc = [c for c in Hh.columns if c not in Draw.columns or c in ('game_id', 'play_id')]
    Draw = Draw.merge(Hh[hc], on=['game_id', 'play_id'], how='left')
    Draw = Draw[Draw.game_id.isin(set(done.game_id))]
    M = pickle.load(open(ROOT / 'data/house_models.pkl', 'rb')); WPM = pickle.load(open(ROOT / 'data/house_wp.pkl', 'rb'))
    sp = pd.concat([CR.st_plays(x, M, WPM['ko_ep']) for _, x in Draw.groupby('game_id')])
    mn = sp.groupby('role').epa.mean()
    sp = sp.assign(epa=sp.epa - sp.role.map(mn))
    tg_ = sp.groupby(['game_id', 'team']).epa.sum().reset_index()
    tg_['week'] = tg_.game_id.map(done.set_index('game_id').week)
    ST = {}
    for t, x in tg_.groupby('team'):
        x = x.sort_values('week'); ST[t] = dict(st=float(x.epa.mean()), st4=float(x.epa.tail(4).mean()))
    T['st'] = pd.Series({t: v['st'] for t, v in ST.items()}); T['st4'] = pd.Series({t: v['st4'] for t, v in ST.items()})
    ranks['st'] = T['st'].rank(ascending=False, method='min').astype(int)
    L = {c: {t: float(v) for t, v in T[c].items()} for c in T.columns}
    # records and division leaders, and the game log
    rec, logs = {}, {}
    for t in TEAMS:
        x = done[(done.home_team == t) | (done.away_team == t)].sort_values('week')
        w = l = ti = 0; lg = []
        for _, r in x.iterrows():
            home = r.home_team == t
            pf_, pa_ = (r.home_score, r.away_score) if home else (r.away_score, r.home_score)
            w += pf_ > pa_; l += pf_ < pa_; ti += pf_ == pa_
            lg.append(dict(week=int(r.week), opp=r.away_team if home else r.home_team, home=bool(home), pf=int(pf_), pa=int(pa_)))
        rec[t] = (int(w), int(l), int(ti)); logs[t] = lg
    lead = set()
    for d, ts in DIVS.items():
        key = lambda t: ((rec[t][0] + .5 * rec[t][2]) / max(1, sum(rec[t])), L['pf'][t] - L['pa'][t])
        lead.add(max(ts, key=key))
    last_day = str(done.gameday.max())
    return dict(T=T, ranks={c: {t: int(v) for t, v in r.items()} for c, r in ranks.items()}, L=L, rec=rec, logs=logs, lead=lead, last_day=last_day,
                last4={t: None for t in TEAMS})

def team_data(cache):
    cache = pathlib.Path(cache); cache.mkdir(parents=True, exist_ok=True)
    p = cache / 'team_data.pkl'
    G = pd.read_csv(RAW / 'games.csv', usecols=['season', 'home_score'], low_memory=False)
    stamp = int(G[(G.season == 2026) & G.home_score.notna()].shape[0])
    if p.exists():
        d = pickle.load(open(p, 'rb'))
        if d.get('stamp') == stamp: return d
    d = build_team_data(); d['stamp'] = stamp
    pickle.dump(d, open(p, 'wb'))
    return d

# ---------------------------------------------------------------- page
def qb_cost(G, gm, p_home):
    """{team: (usual quarterback, points of win chance)} for a side whose listed starter is not its usual one: the pick's
    own win chance with the usual quarterback back, minus the posted one. Same rule and size as sim.expected_margins."""
    import sim as SIM
    if p_home is None: raise SystemExit('the inputs need model.home_win_pct: the injury numbers are read off it')
    if SIM.AVAIL: raise SystemExit('the pick now prices every absence (sim.AVAIL): show those numbers in the injury box first')
    p = p_home / 100 if p_home > 1 else p_home
    S = G[(G.season == gm.season) & (G.week < gm.week)]; usual = SIM.usual_qb(S[S.home_score.notna()])
    names = {q: n for a, b in (('home_qb_id', 'home_qb_name'), ('away_qb_id', 'away_qb_name')) for q, n in zip(S[a], S[b])}
    m = statistics.NormalDist().inv_cdf(min(max(p, .001), .999)) * SIM.SD_MARGIN; out = {}
    for t, q, sign in ((gm.home_team, gm.home_qb_id, 1), (gm.away_team, gm.away_qb_id, -1)):
        if SIM.qb_change(usual, t, q):
            full = statistics.NormalDist().cdf((m + sign * SIM.QB_PTS) / SIM.SD_MARGIN)
            out[t] = (names.get(usual[t][0]), 100 * abs(full - p))
    return out


def build(game_id, inputs_dir, out_dir, cache):
    I = json.load(open(pathlib.Path(inputs_dir) / f'{game_id}.json'))
    TD = team_data(cache)
    A, H = I['away'], I['home']
    L, RK, REC = TD['L'], TD['ranks'], TD['rec']
    AC, HC = game_inks(A, H)
    nick = lambda t, k: I.get(k) or TN.nickname.get(t, t)
    AN, HN = nick(A, 'away_name'), nick(H, 'home_name')
    G = pd.read_csv(RAW / 'games.csv', low_memory=False); gm = G[G.game_id == game_id].iloc[0]
    week = int(gm.week)
    recs = lambda t: '-'.join(str(v) for v in (REC[t][:2] if REC[t][2] == 0 else REC[t]))
    ARC, HRC = recs(A), recs(H)
    logo = lambda t, px=34: f'<img src="{(LOGOS / "nfl_full" / f"{t}.png").as_uri() if (LOGOS / "nfl_full" / f"{t}.png").exists() else (LOGOS / "nfl" / f"{t}.png").as_uri()}" style="height:{px}px;width:auto;vertical-align:middle">'
    OPL = lambda t, px=26: f'<img src="{(LOGOS / "nfl_full" / f"{t}.png").as_uri() if (LOGOS / "nfl_full" / f"{t}.png").exists() else (LOGOS / "nfl" / f"{t}.png").as_uri()}" style="height:{px}px;max-width:{int(px*1.5)}px;object-fit:contain;vertical-align:middle">'
    tcol = {A: AC, H: HC}
    r = lambda t, k: RK[k][t]
    def rk_of(col, t, hib): return sorted(L[col], key=lambda k: -L[col][k] if hib else L[col][k]).index(t) + 1

    # kickoff text and "tonight" vs "today"
    gt = str(gm.gametime) if isinstance(gm.gametime, str) else '13:00'
    hh_, mm_ = int(gt[:2]), int(gt[3:5])
    when = 'tonight' if hh_ >= 17 else 'today'
    gd = pd.Timestamp(gm.gameday)
    kick = I.get('kick_text') or f"{gd.strftime('%a, %b')} {gd.day} · {(hh_ - 1) % 12 + 1}:{mm_:02d} {'PM' if hh_ >= 12 else 'AM'} ET"

    # ---- radar
    def radar(cx, cy, R, rows):
        n = len(rows); s = []
        T_ = lambda x, y, t, size=17, w=500, fill=INK, a='start': f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{a}">{t}</text>'
        ang = lambda i: -math.pi / 2 + 2 * math.pi * i / n
        pt = lambda i, rank: (cx + R * (33 - rank) / 32 * math.cos(ang(i)), cy + R * (33 - rank) / 32 * math.sin(ang(i)))
        for f in (.25, .5, .75, 1):
            s.append('<polygon points="' + ' '.join(f'{cx + R*f*math.cos(ang(i)):.1f},{cy + R*f*math.sin(ang(i)):.1f}' for i in range(n)) + f'" fill="none" stroke="#D3C9B8" stroke-width="{2 if f == 1 else 1}"/>')
        for i, (lab, b, u) in enumerate(rows):
            ex, ey = cx + R * math.cos(ang(i)), cy + R * math.sin(ang(i))
            s.append(f'<line x1="{cx}" y1="{cy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#D3C9B8"/>')
            lx, ly = cx + (R + 16) * math.cos(ang(i)), cy + (R + 16) * math.sin(ang(i))
            a = 'middle' if abs(math.cos(ang(i))) < .3 else ('start' if math.cos(ang(i)) > 0 else 'end')
            dy = -8 if math.sin(ang(i)) < -.5 else (14 if math.sin(ang(i)) > .5 else 0)
            s.append(T_(lx, ly + dy, lab, 17, 700, INK, a))
            s.append(f'<text x="{lx:.1f}" y="{ly + dy + 20:.1f}" font-family="Inter" font-size="16" font-weight="800" text-anchor="{a}"><tspan fill="{AC}">{ordn(b)}</tspan><tspan fill="{MUTE}" font-weight="500"> vs </tspan><tspan fill="{HC}">{ordn(u)}</tspan></text>')
        for col, idx in ((AC, 1), (HC, 2)):
            pts = [pt(i, row[idx]) for i, row in enumerate(rows)]
            s.append('<polygon points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts) + f'" fill="{col}" fill-opacity=".10" stroke="{col}" stroke-width="3" stroke-linejoin="round"/>')
            s += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{col}"/>' for x, y in pts]
        return ''.join(s)
    HOMEBALL = [('EPA per play', r(A, 'd_epa'), r(H, 'o_epa')), ('Passing', r(A, 'd_pass_epa'), r(H, 'o_pass_epa')), ('Running', r(A, 'd_rush_epa'), r(H, 'o_rush_epa')),
                ('Third downs', r(A, 'd_third'), r(H, 'o_third')), ('Red zone', r(A, 'rz_def'), r(H, 'rz_off'))]
    AWAYBALL = [('EPA per play', r(A, 'o_epa'), r(H, 'd_epa')), ('Passing', r(A, 'o_pass_epa'), r(H, 'd_pass_epa')), ('Running', r(A, 'o_rush_epa'), r(H, 'd_rush_epa')),
                ('Third downs', r(A, 'o_third'), r(H, 'd_third')), ('Red zone', r(A, 'rz_off'), r(H, 'rz_def'))]
    RW, RH = 550, 238
    rad = lambda rows: f'<svg width="{RW}" height="{RH}" style="display:block">{radar(RW/2, 122, 80, rows)}</svg>'

    # ---- scoring quadrant
    def quadrant(W=550, H_=302):
        X0, X1, Y0, Y1 = 44, W - 14, 30, H_ - 46
        pf, pa = L['pf'], L['pa']
        xl = math.floor(min(pf.values()) / 2) * 2 - 1; xh = math.ceil(max(pf.values()) / 2) * 2 + 1
        yl = math.floor(min(pa.values()) / 2) * 2 - 1; yh = math.ceil(max(pa.values()) / 2) * 2 + 1
        x = lambda v: X0 + (v - xl) / (xh - xl) * (X1 - X0); y = lambda v: Y0 + (v - yl) / (yh - yl) * (Y1 - Y0)
        mx, my = statistics.median(pf.values()), statistics.median(pa.values())
        tx = lambda X, Y, t, a='middle', w=500, f=MUTE: f'<text x="{X:.1f}" y="{Y:.1f}" text-anchor="{a}" font-family="Inter" font-size="16" font-weight="{w}" fill="{f}">{t}</text>'
        s = [f'<line x1="{x(mx):.1f}" x2="{x(mx):.1f}" y1="{Y0}" y2="{Y1}" stroke="#C9BEAA" stroke-width="1.5" stroke-dasharray="4 4"/>',
             f'<line x1="{X0}" x2="{X1}" y1="{y(my):.1f}" y2="{y(my):.1f}" stroke="#C9BEAA" stroke-width="1.5" stroke-dasharray="4 4"/>',
             f'<line x1="{X0}" x2="{X1}" y1="{Y1}" y2="{Y1}" stroke="#B9AE9C" stroke-width="1.5"/><line x1="{X0}" x2="{X0}" y1="{Y0}" y2="{Y1}" stroke="#B9AE9C" stroke-width="1.5"/>',
             tx(X1, 16, 'Scores a lot, allows little ↗', 'end', 700), tx(X1, H_ - 4, 'Points scored →', 'end'), tx(X0 - 34, 16, '↑ Fewer points allowed', 'start')]
        for v in range(int(math.ceil(xl / 4) * 4), int(xh) + 1, 4): s.append(tx(x(v), Y1 + 20, v))
        for v in range(int(math.ceil(yl / 4) * 4), int(yh) + 1, 4): s.append(tx(X0 - 8, y(v) + 5, v, 'end'))
        for t in pf:
            if t in (A, H): continue
            lead = t in TD['lead']
            s.append(f'<circle cx="{x(pf[t]):.1f}" cy="{y(pa[t]):.1f}" r="6" fill="{(AFC_D if lead else AFC_C) if t in AFC else (NFC_D if lead else NFC_C)}"/>')
        s.append(f'<circle cx="{X0 - 28}" cy="{H_ - 9}" r="6" fill="{AFC_C}"/>' + tx(X0 - 16, H_ - 4, 'AFC', 'start', 600, INK)
                 + f'<circle cx="{X0 + 38}" cy="{H_ - 9}" r="6" fill="{NFC_C}"/>' + tx(X0 + 50, H_ - 4, 'NFC', 'start', 600, INK)
                 + tx(X0 + 96, H_ - 4, '· darker: division leader', 'start', 500, INK))
        side = -1 if x(pf[A]) <= x(pf[H]) else 1
        for t, col, mode in ((A, AC, 'side'), (H, HC, 'below')):
            cx, cy = x(pf[t]), y(pa[t])
            lab = f'{round(pf[t])}-{round(pa[t])}'
            s.append(f'<image href="{(LOGOS / "nfl_full" / f"{t}.png").as_uri()}" x="{cx-24:.1f}" y="{cy-22:.1f}" width="48" height="44" preserveAspectRatio="xMidYMid meet"/>')
            if mode == 'side':
                anc, dx, dy = ('end', -28, 8) if side < 0 else ('start', 28, 8)
            else:
                anc, dx, dy = 'middle', 0, 42
                if cy + dy > Y1 - 4: dy = -28
            s.append(f'<text x="{cx+dx:.1f}" y="{cy+dy:.1f}" text-anchor="{anc}" font-family="Inter" font-size="20" font-weight="800" fill="{col}" stroke="#F4EFE6" stroke-width="5" paint-order="stroke">{lab}</text>')
        return f'<svg width="{W}" height="{H_}" style="display:block">{"".join(s)}</svg>'

    # ---- score grid (away rows first)
    S_ = I['sim']; grid = S_['grid'][::-1]
    mlab = [f'{AN} 15+', f'{AN} 8-14', f'{AN} 4-7', f'{AN} 1-3', f'{HN} 1-3', f'{HN} 4-7', f'{HN} 8-14', f'{HN} 15+']
    tlab = ['≤40', '41-48', '49-56', '57-64', '65+']
    def cell_of(ap, hp):
        if ap is None or hp is None or ap == hp: return None
        m = hp - ap; a = abs(m); k = 0 if a <= 3 else 1 if a <= 7 else 2 if a <= 14 else 3
        row = (3 - k) if m < 0 else (4 + k)
        tot = ap + hp; col = 0 if tot <= 40 else 1 if tot <= 48 else 2 if tot <= 56 else 3 if tot <= 64 else 4
        return (row, col)
    mc = cell_of(I['model'].get('away_pts'), I['model'].get('home_pts')); ec = cell_of(I['eric'].get('away_pts'), I['eric'].get('home_pts'))
    mx = max(max(rw) for rw in grid); mn_ = min(min(rw) for rw in grid); gr = ''
    for i, rw in enumerate(grid):
        tds = ''
        for j, v in enumerate(rw):
            col = rgb(AC) if i < 4 else rgb(HC); t_ = (v - mn_) / (mx - mn_) if mx > mn_ else 1; pale_ = tuple(int(255 - (255 - c) * 0.6) for c in col)
            c3 = tuple(int(p + (c - p) * t_) for p, c in zip(pale_, col))
            mk = 'outline:3px solid #1A1612;outline-offset:-3px;' if (i, j) == mc else ('outline:3px dashed #1A1612;outline-offset:-3px;' if (i, j) == ec else '')
            tds += f'<td style="color:rgb{c3};{mk}text-align:center;font:700 18px/1.15 Inter;padding:1px 0">{v/100:.1f}</td>'
        gr += f'<tr><td style="font:700 17px Inter;color:{AC if i < 4 else HC};white-space:nowrap;padding-right:4px">{mlab[i]}</td>{tds}</tr>'
    gh = ''.join(f'<th style="font:700 17px Inter;color:{INK}">{x}</th>' for x in tlab)

    # ---- game log
    def gamelog(t, col):
        logs = {g['week']: g for g in TD['logs'][t]}
        cells = ''
        for wk in range(1, week):
            g = logs.get(wk)
            if not g: cells += f'<div style="text-align:center;font:500 16px/1.2 Inter;color:{INK};align-self:center">BYE</div>'; continue
            m = g['pf'] - g['pa']; win = m > 0; tie = m == 0
            cells += (f'<div style="text-align:center"><div style="height:30px;display:flex;align-items:center;justify-content:center;gap:2px">'
                      f'<span style="font:500 16px Inter;color:{INK}">{"" if g["home"] else "@"}</span>{OPL(g["opp"])}</div>'
                      f'<div style="font:800 18px/1.3 Inter;color:{col}">{"T" if tie else ("W" if win else "L")} <span style="color:{INK};font-weight:600">{("+" if m > 0 else "−") + str(abs(m)) if m else "0"}</span></div></div>')
        return (f'<div style="display:flex;align-items:center;gap:8px;margin-top:6px"><div style="width:70px;flex:none">{logo(t, 38)}</div>'
                f'<div style="display:grid;grid-template-columns:repeat({week-1},1fr);flex:1">{cells}</div></div>')
    wkrow = ('<div style="display:flex;gap:8px;margin-top:4px"><div style="width:70px;flex:none"></div>'
             f'<div style="display:grid;grid-template-columns:repeat({week-1},1fr);flex:1">'
             + ''.join(f'<div style="text-align:center;font:500 16px Inter;color:{INK}">WK {w}</div>' for w in range(1, week)) + '</div></div>')
    logbox = wkrow + gamelog(A, AC) + '<div style="border-top:2px dashed #CFC4B0;margin:6px 0 2px"></div>' + gamelog(H, HC)

    # ---- who is hot
    def hothalf(t, col, left):
        hh = lambda x: f'<div style="font:800 16px Inter;letter-spacing:.04em;color:{INK};text-align:right">{x}</div>'
        g = f'<div style="display:grid;grid-template-columns:1fr 78px 70px;align-items:center;row-gap:14px"><div>{logo(t, 30)}</div>{hh("SEASON")}{hh("LAST 4")}'
        for label, a, b, h in (('Offense', 'o_epa', 'o10_epa', True), ('Defense', 'd_epa', 'd10_epa', False), ('Special teams', 'st', 'st4', True)):
            g += (f'<div style="font:700 17px/1.2 Inter;color:{INK}">{label}</div><div style="font:800 20px/1 Inter;color:{col};text-align:right">{ordn(rk_of(a, t, h))}</div>'
                  f'<div style="font:500 17px/1 Inter;color:{INK};text-align:right">{ordn(rk_of(b, t, h))}</div>')
        pad = 'padding-right:20px' if left else 'border-left:2px solid #1A1612;padding-left:20px'
        return f'<div style="flex:1;min-width:0;{pad}">{g}</div></div>'
    hotbox = f'<div class="fill"><div style="display:flex">{hothalf(A, AC, True)}{hothalf(H, HC, False)}</div></div>'

    # ---- hidden edge
    CAND = ([(lab, f'when {HN} have the ball', b, u) for lab, b, u in HOMEBALL] + [(lab, f'when {AN} have the ball', b, u) for lab, b, u in AWAYBALL]
            + [('Turnover margin', '', r(A, 'to_diff'), r(H, 'to_diff')), ('Special teams', 'points added per game', r(A, 'st'), r(H, 'st'))])
    EDGE = sorted(CAND, key=lambda c: -abs(c[2] - c[3]))[:3]
    nm_ = (lambda t, n: n) if len(f'{AN} offense vs {HN} defense') <= 32 else (lambda t, n: t)
    SUB = {f'when {HN} have the ball': f'{nm_(H, HN)} offense vs {nm_(A, AN)} defense', f'when {AN} have the ball': f'{nm_(A, AN)} offense vs {nm_(H, HN)} defense', 'points added per game': '', '': ''}
    def edge(lab, sub, b, u):
        bw, uw = u - b >= 2, b - u >= 2
        side = lambda rk, win, col, al: f'<div style="width:70px;text-align:{al};font:{800 if win else 500} 20px/1 Inter;color:{col if win else MUTE}">{ordn(rk)}</div>'
        sub = SUB.get(sub, sub)
        subh = f"<span style='font-weight:500;color:{MUTE}'> · {sub}</span>" if sub else ''
        return (f'<div style="display:flex;align-items:center;justify-content:space-between;margin-top:0">{side(b, bw, AC, "left")}'
                f'<div style="text-align:center;font:700 17px/1.2 Inter">{lab}{subh}</div>{side(u, uw, HC, "right")}</div>')
    edgebox = (f'<div class="fill"><div style="display:flex;justify-content:space-between;align-items:center">{logo(A, 30)}{logo(H, 30)}</div>'
               + ''.join(edge(*e) for e in EDGE) + '</div>')

    # ---- what is on the line
    pH = I['model'].get('home_win_pct')
    def odds_rows(t):
        o = (I.get('odds') or {}).get(t) or {}
        conf = 'AFC' if t in AFC else 'NFC'
        rows = []
        cands = [('seed1', f'{conf} No. 1 seed'), ('division', DIV_OF[t]), ('playoffs', 'Playoffs')]
        best = None
        for k, lab in cands:
            v = o.get(k)
            if not v or v.get('win') is None: continue
            sw = abs(v['win'] - v['loss'])
            if sw < 0.5: continue
            if best is None or sw > best[0]: best = (sw, k, lab, v)
        if best: rows.append((best[2], best[3]))
        v = o.get('sb')
        if v and v.get('win') is not None and max(v['win'], v['loss']) >= 0.5: rows.append(('Super Bowl', v))
        return rows
    def nowv(t, v):
        if v.get('now') is not None: return v['now']
        if pH is None: return None
        p = pH / 100 if t == H else 1 - pH / 100
        return p * v['win'] + (1 - p) * v['loss']
    def oddhalf(t, col, left):
        hh = lambda x: f'<div style="font:800 16px Inter;letter-spacing:.04em;color:{INK};text-align:right">{x}</div>'
        nn = lambda v, wt, c: f'<div style="font:{wt} 20px/1 Inter;color:{c};text-align:right">{v:.0f}%</div>' if v is not None else '<div></div>'
        g = f'<div style="display:grid;grid-template-columns:1fr 62px 62px 62px;align-items:center;row-gap:14px"><div>{logo(t, 30)}</div>{hh("LOSS")}{hh("NOW")}{hh("WIN")}'
        rows = odds_rows(t)
        for lab, v in rows:
            g += f'<div style="font:700 17px/1.2 Inter;color:{INK}">{lab}</div>' + nn(v['loss'], 500, INK) + nn(nowv(t, v), 800, col) + nn(v['win'], 500, INK)
        if not rows: g += f'<div style="grid-column:1/-1;font:500 16px Inter;color:{MUTE}">Season odds are under 1% either way.</div>'
        pad = 'padding-right:20px' if left else 'border-left:2px solid #1A1612;padding-left:20px'
        return f'<div style="flex:1;min-width:0;{pad}">{g}</div></div>'
    linebox = f'<div class="fill"><div style="display:flex">{oddhalf(A, AC, True)}{oddhalf(H, HC, False)}</div></div>'

    # ---- injuries: the number is what his absence takes off the Model Pick, so the box and the pick always agree
    qb_out = qb_cost(G, gm, I['model'].get('home_win_pct'))
    for t, (nm, _) in qb_out.items():
        if nm not in [e[0] for e in (I.get('injuries') or {}).get(t, [])]:
            raise SystemExit(f'{t}: the pick takes points off for {nm} not starting, so he has to be in the injury list')
    def injcol(t, col):
        rows = ''; mine = (I.get('injuries') or {}).get(t, [])
        for e in sorted(mine, key=lambda e: t not in qb_out or e[0] != qb_out[t][0])[:2]:      # the one the pick counts goes first
            nm, lab, stt = e[0], e[1], e[2]      # any typed-in value after these is ignored
            hit = qb_out.get(t) if qb_out.get(t) and nm == qb_out[t][0] else None
            num = f'<div style="font:800 20px Inter;color:{col};white-space:nowrap">−{hit[1]:.0f}</div>' if hit else ''
            rows += (f'<div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px"><div><div style="font:700 17px/1.2 Inter">{nm}</div>'
                     f'<div style="font:500 16px/1.25 Inter;color:{MUTE}">{lab}, {stt}</div></div>{num}</div>')
        if not rows: rows = f'<div style="font:500 16px/1.3 Inter;color:{MUTE};margin-top:8px">No key injuries listed.</div>'
        return f'<div style="flex:1"><div>{logo(t, 30)}</div>{rows}</div>'
    injbox = f'<div class="fill"><div style="display:flex;gap:36px;margin-top:8px">{injcol(A, AC)}{injcol(H, HC)}</div></div>'

    # ---- picks
    M, E, MK = I['model'], I['eric'], I.get('market') or {}
    def pickline(p):
        if p.get('away_pts') is None: return '—', INK
        a, h = p['away_pts'], p['home_pts']
        col = AC if a > h else (HC if h > a else INK)
        return (f'{HN} {h}, {AN} {a}' if h > a else f'{AN} {a}, {HN} {h}'), col   # picked winner first (Eric, Dec 20)
    mtxt, mcol = pickline(M); etxt, ecol = pickline(E)
    if pH is not None: mdet = f'{HN} win {pH:.0f}% of 10,000 sims' if pH >= 50 else f'{AN} win {100-pH:.0f}% of 10,000 sims'
    else: mdet = ''
    edet = E.get('note') or (f"{E['away_pts'] + E['home_pts']} points" if E.get('away_pts') is not None else '')
    mk_h = MK.get('headline') or ''
    mk_d = MK.get('detail') or ''
    if len(mk_d) > 40:
        for t_, n_ in ((A, AN), (H, HN)): mk_d = mk_d.replace(n_, t_)
    nets = I.get('network')
    wx = I.get('weather')

    IC = lambda inner: f'<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#B4361B" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="flex:none">{inner}</svg>'
    IC_CLOCK = IC('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>'); IC_TV = IC('<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8M12 17v4"/>')
    IC_TEMP = IC('<path d="M10 4a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 9v7"/>')
    IC_FEEL = IC('<path d="M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9"/><path d="M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5"/>')
    IC_CLOUD = IC('<path d="M7 18a4 4 0 0 1-.5-7.97A5.5 5.5 0 0 1 17.2 9.1 4.5 4.5 0 0 1 17 18z"/>'); IC_WIND = IC('<path d="M3 9h11a3 3 0 1 0-3-3M3 14h15a3 3 0 1 1-3 3M3 19h6"/>')
    row1 = f'<div class="ki" style="grid-column:span 3">{IC_CLOCK}{kick}</div>' + (f'<div class="ki">{IC_TV}{nets}</div>' if nets else '<div></div>')
    row2 = ''
    if wx:
        row2 = f'<div class="ki">{IC_CLOUD}{wx.get("sky", "")}</div>'
        row2 += ''.join(f'<div class="ki">{ic}{wx[k]}</div>' for ic, k in ((IC_TEMP, 'temp'), (IC_FEEL, 'feels'), (IC_WIND, 'wind')) if wx.get(k))
    title = f'<span style="color:{AC}">{AN} {ARC}</span> at <span style="color:{HC}">{HN} {HRC}</span>'
    tsz = 38 if len(f'{AN} {ARC} at {HN} {HRC}') <= 28 else 34

    BIG = ' Bigger shape is better.' if len(f'{AN} offense vs {HN} defense, by league rank. Bigger shape is better.') <= 72 else ''
    CSS = """
.grid4{display:grid;grid-template-columns:1fr 1fr;column-gap:0;row-gap:8px;margin-top:8px;flex:1;grid-template-rows:auto 1fr auto auto}
.grid4>.cell:nth-child(odd){padding-right:20px}.grid4>.cell:nth-child(even){padding-left:20px}
.fill{flex:1;display:flex;flex-direction:column;justify-content:space-evenly}
.cell{border-top:2px solid #1A1612;padding-top:10px;min-width:0;display:flex;flex-direction:column}
.picks{display:grid;grid-template-columns:1fr 1fr 1fr;gap:0;margin-top:14px}
.pk{padding:2px 0 2px 24px;border-left:2px solid #1A1612}.pk:first-child{border-left:0;padding-left:0}
.pk .h{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#4A4239}
.pk .s{font:800 26px Inter;margin-top:2px;white-space:nowrap}
.pk .d{font:500 17px Inter;color:#4A4239}
.h3{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#B4361B;margin:0}
.tk{font:500 16px/1.35 Inter;color:#4A4239;margin:4px 0 8px}
.src{padding-top:4px}
.ki{display:flex;align-items:center;gap:5px}.ki svg{width:22px;height:22px}
"""
    last_day = pd.Timestamp(TD['last_day']).strftime('%b %-d')
    FOOT = (f'<div style="display:flex;justify-content:space-between;align-items:center;width:100%"><span style="font:500 16px Inter;color:{MUTE}">Data: nflverse through games of {last_day} · market line: nflverse · Gamble responsibly. 21+.</span>'
            f'<span>{XICON}&nbsp;@FinePrintSports&nbsp;&nbsp;&nbsp;{BSKY}&nbsp;@fineprintsports.bsky.social</span></div>')
    body = f"""
<div style="display:flex;align-items:center;justify-content:space-between;margin-top:14px">
 <div style="display:flex;align-items:center;gap:12px;flex:none">{logo(A,58)}<div style="font:800 {tsz}px/1 Inter;letter-spacing:-.02em;white-space:nowrap">{title}</div>{logo(H,58)}</div>
 <div style="display:grid;grid-template-columns:auto auto auto auto;column-gap:16px;row-gap:8px;flex:none;font:800 20px/1 Inter;white-space:nowrap;align-items:center">{row1}{row2}</div>
</div>
<div class="picks">
 <div class="pk"><div class="h">Model Pick</div><div class="s" style="color:{mcol}">{mtxt}</div><div class="d">{mdet}</div></div>
 <div class="pk"><div class="h">Eric's Pick</div><div class="s" style="color:{ecol}">{etxt}</div><div class="d">{edet}</div></div>
 <div class="pk"><div class="h">The betting market</div><div class="s">{mk_h}</div><div class="d">{mk_d}</div></div>
</div>
<div class="cell" style="margin-top:10px"><div class="h3">How they got here</div>{logbox}</div>
<div class="grid4">
 <div class="cell"><div class="h3">When {TN.location.get(A, AN)} has the ball</div>
  <div class="tk"><b style="color:{AC}">{AN} offense</b> vs <b style="color:{HC}">{HN} defense</b>, by league rank.{BIG}</div>{rad(AWAYBALL)}</div>
 <div class="cell"><div class="h3">When {TN.location.get(H, HN)} has the ball</div>
  <div class="tk"><b style="color:{AC}">{AN} defense</b> vs <b style="color:{HC}">{HN} offense</b>, by league rank.{BIG}</div>{rad(HOMEBALL)}</div>
 <div class="cell"><div class="h3">Scoring: all 32 teams</div>
  {quadrant(550, 302)}</div>
 <div class="cell"><div class="h3">10,000 simulated finals (% of sims)</div>
  <div class="tk" style="margin-bottom:0">Share of sims by winning margin (rows) and total points (columns).</div>
  <table style="width:100%;flex:1;border-collapse:separate;border-spacing:2px;margin-top:4px"><tr><th></th>{gh}</tr>{gr}</table>
  <div style="font:500 16px/1.4 Inter;color:{MUTE};margin-top:6px">{"Solid box: Model Pick and Eric's Pick, in the same cell." if mc == ec else "Solid box: Model Pick. Dashed box: Eric's Pick."} Ties not shown.</div></div>
 <div class="cell"><div class="h3">Who is hot right now</div>
  <div class="tk">Season league rank, next to the rank over the last 4 games.</div>{hotbox}</div>
 <div class="cell"><div class="h3">The hidden edge: biggest gaps {when}</div>
  <div class="tk">The three widest gaps in league rank between these two teams.</div>{edgebox}</div>
 <div class="cell"><div class="h3">What is on the line</div>
  <div class="tk">Each team's odds today, and where they go with a loss or a win {when}.</div>{linebox}</div>
 <div class="cell"><div class="h3">Injury report: who moves the needle</div>
  <div class="tk">Win chance points the Model Pick takes off, quarterbacks only.</div>{injbox}</div>
</div>
"""
    SIZE = {'w': 1200, 'h': 1553, 'scale': 2, 'min_font': 16}
    page = shell('football', body, eyebrow=f'NFL Week {week} · Game preview', size=SIZE, css=CSS, source='', footer_left=FOOT)
    out_dir = pathlib.Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    outs = render([page], out_dir / f'{game_id}_preview_raw', size=SIZE, strict=False)
    final = out_dir / f'{game_id}_preview.png'
    pathlib.Path(outs[0]).replace(final)
    return final


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('game_id'); ap.add_argument('--inputs', default='/tmp/pv/inputs'); ap.add_argument('--out', default=None); ap.add_argument('--cache', default='/tmp/pv/cache')
    a = ap.parse_args()
    out = a.out
    if not out:
        gd = json.load(open(pathlib.Path(a.inputs) / f'{a.game_id}.json'))['gameday']
        out = str(REPO / 'graphics/nfl' / gd)
    print(build(a.game_id, a.inputs, out, a.cache))
