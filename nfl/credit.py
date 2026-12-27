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
    wp = df.wp_h.values.astype(float)
    return np.where(np.isnan(wp) | ((wp >= .05) & (wp <= .95)), 1.0, GARBAGE_W)


TACKLERS = ("solo_tackle_1", "solo_tackle_2", "assist_tackle_1", "assist_tackle_2", "tackle_with_assist_1", "tackle_with_assist_2")


def defenders(r):
    """Who ended the play for the defense. A lineman who runs down a fumble return is also listed as a tackler, so only
    tacklers on the defense count; when that leaves nobody, the credit goes to whoever forced or recovered the fumble."""
    ids = [getattr(r, f"{t}_player_id") for t in TACKLERS if getattr(r, f"{t}_team", r.defteam) == r.defteam]
    ids = [x for x in ids + [r.pass_defense_1_player_id] if isinstance(x, str)]
    if not ids:
        ids = [getattr(r, f"{c}_player_id", None) for c in ("forced_fumble_player_1", "fumble_recovery_1") if getattr(r, f"{c}_team", None) == r.defteam]
        ids = list(dict.fromkeys(x for x in ids if isinstance(x, str)))
    return ids


def credit(df, M, version=2):
    """df: scrimmage plays (pass/run, no kneels/spikes) with epa_h, wpa_h, wp_h, ep_h and player ids.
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
        wpa = r.wpa_h if pd.notna(r.wpa_h) else 0.0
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
            else: ids = defenders(r)
            for x in ids: add(r.game_id, x, r.defteam, -r.epa_h / len(ids), -wpa / len(ids), r.w_x, "D")
    return pd.DataFrame(acc.values())


def _ep(M, yl, down, ytg, hsr, pto, dto, h2):
    yl = np.clip(np.asarray(yl, float), 1, 99); n = len(yl)
    f = lambda v: np.broadcast_to(np.asarray(v, float), (n,))
    return M["ep"].predict_proba(_feats(yl, f(down), f(ytg), (yl <= 10).astype(int) * (f(ytg) >= yl), f(hsr), f(pto), f(dto), f(h2))) @ VAL


def st_plays(g, M, ko_ep, xp_rate=.945):
    """Play-level special-teams credit, one row per (play, player, role).
    Kicker (K): field goals and extra points vs. expected: 3 x (made - make prob), 1 x (made - league XP rate).
    Punter (P): the kick itself: receiving team's EP where the ball was caught (or where it ended up if not returned)
                vs. the punting team's EP before the snap.
    Punt returner (PR): receiving team's EP after the play vs. EP at the catch spot.
    Kickoff returner (KR): receiving team's EP after the return vs. the league-average kickoff result (ko_ep).
    Each role is later centred on its league average per play, so an average punt or return is worth 0.
    WPA: field goal -> kicker; kickoff -> returner; punt -> the play's WPA split between punter and returner in
    proportion to the size of their EPA: the punter gets his share of the punting team's WPA, the returner his share
    of the receiving team's, so the two add up to the play (fixed Dec 9 2026; each man's share used to take the sign
    of his own EPA, which reversed the play's direction on 222 of 920 punts in 2026)."""
    rows = []
    g = g.reset_index(drop=True)
    st_set = list(g.index[g.down.notna() & g.posteam.notna() & g.play_type.isin(["pass", "run", "punt", "field_goal", "no_play", "qb_kneel", "qb_spike"])])
    def ep_after(i, team):
        r = g.loc[i]
        if r.touchdown == 1 and isinstance(r.td_team, str): return 7.0 if r.td_team == team else -7.0
        if r.safety == 1:   # usually scored by the defense; on a punt muffed into the end zone, by the punting team
            off_scored = r.get("posteam_score_post", np.nan) - r.get("posteam_score", np.nan) == 2
            return (2.0 if off_scored else -2.0) * (1 if r.posteam == team else -1)
        nxt = [j for j in st_set if j > i][:1]
        if not nxt or g.loc[nxt[0], "game_half"] != r.game_half: return 0.0
        q = g.loc[nxt[0]]
        return q.ep_h if q.posteam == team else -q.ep_h
    def add(r, pid, team, role, epa, wpa):
        if isinstance(pid, str):
            w = 1.0 if pd.isna(r.get("wp_h")) or .05 <= r.wp_h <= .95 else GARBAGE_W
            rows.append({"game_id": r.game_id, "play_id": r.play_id, "pid": pid, "team": team, "role": role, "epa": float(epa), "wpa": float(wpa), "w": w})
    for i, r in g.iterrows():
        wpa = r.wpa_h if pd.notna(r.get("wpa_h")) else 0.0
        if r.field_goal_attempt == 1 and pd.notna(r.get("fg_xmake")):
            add(r, r.kicker_player_id, r.posteam, "K", 3 * ((r.field_goal_result == "made") - r.fg_xmake), wpa)
        elif r.extra_point_attempt == 1 and isinstance(r.get("extra_point_result"), str):
            add(r, r.kicker_player_id, r.posteam, "K", (r.extra_point_result == "good") - xp_rate, 0.0)
        elif r.kickoff_attempt == 1 and isinstance(r.posteam, str) and isinstance(r.get("kickoff_returner_player_id"), str):
            add(r, r.kickoff_returner_player_id, r.posteam, "KR", ep_after(i, r.posteam) - ko_ep, wpa)  # posteam = receiving team
        elif r.punt_attempt == 1 and pd.notna(r.ep_h) and r.punt_blocked != 1:
            recv = r.defteam; after = ep_after(i, recv)
            if isinstance(r.get("punt_returner_player_id"), str) and pd.notna(r.kick_distance) and r.punt_in_endzone != 1 and r.punt_fair_catch != 1:
                spot = 100 - (r.yardline_100 - r.kick_distance)  # receiving team's distance to the end zone at the catch
                catch = float(_ep(M, [spot], 1, 10, r.half_seconds_remaining, r.defteam_timeouts_remaining, r.posteam_timeouts_remaining, int(r.game_half != "Half1"))[0])
                ret, kick = after - catch, -catch - r.ep_h
            else:
                ret, kick = None, -after - r.ep_h
            tot = abs(kick) + abs(ret or 0) or 1.0
            # the play's WPA (punting team's view) split by the size of each man's EPA: punter minus returner = the play
            add(r, r.punter_player_id, r.posteam, "P", kick, wpa * abs(kick) / tot)
            if ret is not None: add(r, r.punt_returner_player_id, recv, "PR", ret, -wpa * abs(ret) / tot)
    return pd.DataFrame(rows, columns=["game_id", "play_id", "pid", "team", "role", "epa", "wpa", "w"])


def st_credit(plays, means):
    """Aggregate st_plays() rows to players after centring each role on its league mean (means: role -> EPA per play)."""
    if not len(plays): return pd.DataFrame(columns=["game_id", "pid", "team", "epa", "wpa", "epa_c", "n", "side", "role"])
    x = plays.assign(epa=plays.epa - plays.role.map(means).fillna(0))
    x["epa_c"] = x.epa * x.w
    out = x.groupby(["game_id", "pid"]).agg(team=("team", "first"), epa=("epa", "sum"), wpa=("wpa", "sum"), epa_c=("epa_c", "sum"),
                                            n=("epa", "size"), role=("role", lambda r: "/".join(sorted(set(r))))).reset_index()
    out["side"] = "S"
    return out


def exchange_rate(allc):
    """League win-prob added per expected point (least squares through the origin)."""
    return float((allc.epa * allc.wpa).sum() / (allc.epa ** 2).sum())


def impact(ply, cb):
    """Points-scale impact: competitive-time EPA plus WPA converted to points."""
    return ply.epa_c + ply.wpa / cb


def pick_potg(ply, cb, winner):
    """ply: credit() rows for one game, indexed by player id. Returns (pid, reason)."""
    p = ply.assign(imp=impact(ply, cb))
    if winner is None:   # a tie: the best player on either side
        pool = p[(p.epa > 0) & (p.wpa > 0)]; return pool.imp.idxmax(), "most impact in a tied game"
    pool = p[(p.team == winner) & (p.epa > 0) & (p.wpa > 0)]
    if len(pool): return pool.imp.idxmax(), "most impact on the winning side"
    pool = p[p.team == winner]
    return pool.imp.idxmax(), "most impact on the winning side"
