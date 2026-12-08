"""House player credit for NFL recaps (v2, Dec 2026).

Who gets the expected points (EPA) and win probability (WPA) of each scrimmage play:
  * QB: every dropback, in full (sacks, scrambles, interceptions included). It's his play.
  * Targeted receiver: the play's EPA/WPA, except on an interception, where he is charged only what
    an incompletion from the same spot would have cost. The rest of an interception is the QB's alone.
    (v1 charged receivers the full interception, so a receiver could finish with negative EPA
    on a 5-catch, 99-yard, 1-TD night just because two picks were thrown his way.)
  * Rusher: every designed run, in full.
  * Defenders: on plays the offense lost value, split among the player(s) who ended it
    (interceptor, sacker, tacklers / pass defender), unchanged from v1.

Competitive time: a play counts in full when the offense's pre-snap win chance was between 5% and 95%.
Outside that window ("garbage time") it counts a quarter. Used for the Player of the Game score only;
the EPA shown on the graphic is still the full-game number.

Impact (Player of the Game score) = competitive-time EPA + win probability added, converted to points
at the league rate (how many win-prob points one expected point is worth, fit on every 2026 player-game).
Player of the Game = highest impact on the winning team among players with positive EPA and positive WPA.
"""
import numpy as np, pandas as pd

VAL = np.array([7, 3, 2, 0, -2, -3, -7])
GARBAGE_W = 0.25


def _feats(yl, down, ytg, g2g, hsr, pto, dto, h2):
    return pd.DataFrame({"yl": yl, "down": down, "ytg": ytg, "lytg": np.log1p(np.clip(ytg, 1, None)), "g2g": g2g,
                         "hsr": hsr, "pto": pto, "dto": dto, "h2": h2})


def incompletion_epa(df, M):
    """EPA the offense would have had if this pass had simply fallen incomplete (same spot, next down)."""
    if not len(df): return pd.Series(dtype=float)
    yl = df.yardline_100.values.astype(float); down = df.down.values.astype(float); ytg = df.ydstogo.values.astype(float)
    hsr = np.clip(df.half_seconds_remaining.values.astype(float) - 6, 0, None)
    pto = df.posteam_timeouts_remaining.values; dto = df.defteam_timeouts_remaining.values
    h2 = (df.game_half.values != "Half1").astype(int)
    g2g = df.goal_to_go.fillna(0).values
    ep0 = df.ep_h.values
    # downs 1-3: same spot, next down
    nxt = M["ep"].predict_proba(_feats(yl, np.minimum(down + 1, 4), ytg, g2g, hsr, pto, dto, h2)) @ VAL
    # 4th down: turnover on downs, opponent 1st down at the same spot
    oyl = 100 - yl
    tod = -(M["ep"].predict_proba(_feats(oyl, np.ones_like(oyl), np.minimum(10, oyl), (oyl <= 10).astype(int), hsr, dto, pto, h2)) @ VAL)
    after = np.where(down >= 4, tod, nxt)
    return pd.Series(after - ep0, index=df.index)


def comp_weight(df):
    wp = df.vegas_wp.values.astype(float)
    return np.where(np.isnan(wp) | ((wp >= .05) & (wp <= .95)), 1.0, GARBAGE_W)


def credit(df, M, version=2):
    """df: scrimmage plays (pass/run, no kneels/spikes) with epa_h, vegas_wpa, vegas_wp, ep_h and player ids.
    Returns one row per (game, player): epa, wpa, epa_c (competitive-time EPA), n, side."""
    df = df.copy()
    df["inc_x"] = np.nan
    ints = df[(df.interception == 1) & df.receiver_player_id.notna()]
    if version >= 2 and len(ints): df.loc[ints.index, "inc_x"] = incompletion_epa(ints, M)
    df["w_x"] = comp_weight(df)
    acc = {}

    def add(gid, pid, team, epa, wpa, w, kind):
        if not isinstance(pid, str): return
        r = acc.setdefault((gid, pid), {"game_id": gid, "pid": pid, "team": team, "epa": 0., "wpa": 0., "epa_c": 0., "n": 0, "side": kind})
        r["epa"] += epa; r["wpa"] += wpa; r["epa_c"] += epa * w; r["n"] += 1

    for r in df.itertuples():
        wpa = r.vegas_wpa if pd.notna(r.vegas_wpa) else 0.0
        if r.db:
            qb = r.passer_player_id if isinstance(r.passer_player_id, str) else r.rusher_player_id
            add(r.game_id, qb, r.posteam, r.epa_h, wpa, r.w_x, "O")
            re_, rw_ = r.epa_h, wpa
            if version >= 2 and pd.notna(r.inc_x) and r.epa_h < r.inc_x:  # interception: receiver pays an incompletion
                share = r.inc_x / r.epa_h if r.epa_h else 0.0
                re_, rw_ = r.inc_x, wpa * max(min(share, 1.0), 0.0)
            add(r.game_id, r.receiver_player_id, r.posteam, re_, rw_, r.w_x, "O")
        else:
            add(r.game_id, r.rusher_player_id, r.posteam, r.epa_h, wpa, r.w_x, "O")
        if r.epa_h < 0:
            if isinstance(r.interception_player_id, str): ids = [r.interception_player_id]
            elif isinstance(r.sack_player_id, str): ids = [r.sack_player_id]
            elif isinstance(r.half_sack_1_player_id, str): ids = [r.half_sack_1_player_id, r.half_sack_2_player_id]
            else: ids = [x for x in [r.solo_tackle_1_player_id, r.solo_tackle_2_player_id, r.assist_tackle_1_player_id, r.assist_tackle_2_player_id,
                                     r.tackle_with_assist_1_player_id, r.tackle_with_assist_2_player_id, r.pass_defense_1_player_id] if isinstance(x, str)]
            for x in ids: add(r.game_id, x, r.defteam, -r.epa_h / len(ids), -wpa / len(ids), r.w_x, "D")
    return pd.DataFrame(acc.values())


def exchange_rate(allc):
    """League win-prob added per expected point (least squares through the origin)."""
    return float((allc.epa * allc.wpa).sum() / (allc.epa ** 2).sum())


def impact(ply, cb):
    """Points-scale impact: competitive-time EPA plus WPA converted to points."""
    return ply.epa_c + ply.wpa / cb


def pick_potg(ply, cb, winner):
    """ply: credit() rows for one game, indexed by player id. Returns (pid, reason)."""
    p = ply.assign(imp=impact(ply, cb))
    pool = p[(p.team == winner) & (p.epa > 0) & (p.wpa > 0)]
    if len(pool): return pool.imp.idxmax(), "most impact on the winning side"
    pool = p[p.team == winner]
    return pool.imp.idxmax(), "most impact on the winning side"
