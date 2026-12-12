"""Player availability for the NFL season simulation: who is missing, what each missing player costs, and how long a
known absence lasts.

    import availability as AV
    AV.ensure(2026)                                     # pull this season's nflverse files into nfl/raw/avail/
    A, P = AV.Avail([2025, 2026]), AV.load_params()
    past, pre = AV.losses(A, P, 2026, done, left)       # sim.expected_margins is the only production caller

Method (full write-up: docs/whitepapers/nfl-season-simulation.md, "Player availability"):
  1. Regulars. Before week w, a team's regulars are the players who took part in at least half of its games so far this
     season (offense or defense snaps; any kick for kickers) and averaged at least half of the unit's snaps when they
     played. With fewer than four games played, the team's last eight games of last season are added (players must be
     on this season's roster). Each regular carries a weight, his average share of snaps when he plays.
  2. What a missing player costs. Quarterbacks: a fixed amount for any change of starter plus the gap between the
     usual starter's and the replacement's EPA per play (each shrunk toward a replacement level) times a points-per-EPA
     slope. Other regulars: one value per position group (offensive line, receivers and tight ends, running backs,
     front seven, secondary, kicker) times his weight. All fit on earlier seasons only (nfl/review/injuries.py fit). The
     shipped group values are 0: they did not predict on unseen games with the information a Tuesday or Wednesday run has.
  3. Who will be missing. The listed starting quarterback in nflverse games.csv decides the quarterback. Other regulars,
     and a quarterback with no listed starter, miss with a probability set by the latest final injury report (Out,
     Doubtful, Questionable by practice status) and the roster (reserve lists, released or traded), fit on earlier
     seasons.
  4. Past games. A past game counts a regular as missing when he took no snaps in it, and the quarterback loss uses the
     starter who played. sim.py fits the ratings on margins with those losses added back, so a rating means "this team
     with its regulars" and the coming game's loss is relative to that (no double counting).
  5. Later weeks. An absence already known (missed the last game, Out, or on a reserve list) is carried k weeks with the
     share still missing that history shows (P["surv"]). sim.py uses availability for the coming week only.

Data: nflverse (CC-BY-4.0) injuries, snap_counts, weekly_rosters and stats_player release files.
"""
import json, os, pathlib, subprocess
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "raw/avail"
PARAMS = ROOT / "data/availability_params.json"
QB_HIST = ROOT / "data/qb_epa_history.csv"   # earlier seasons' quarterback plays and EPA; written by injuries.py fit only when
                                             # the fitted qb_decay is above 0 (the shipped value is 0: this season only)
REL = "https://github.com/nflverse/nflverse-data/releases/download"
FILES = {"inj": "injuries/injuries_{y}.csv", "snap": "snap_counts/snap_counts_{y}.csv",
         "ros": "weekly_rosters/roster_weekly_{y}.csv", "stats": "stats_player/stats_player_week_{y}.csv"}
TEAM_FIX = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU", "SL": "LA", "STL": "LA", "OAK": "LV", "SD": "LAC",
            "LVR": "LV", "LAR": "LA", "JAC": "JAX"}
GROUP = {"QB": "QB", "T": "OL", "G": "OL", "C": "OL", "OL": "OL", "OT": "OL", "OG": "OL", "WR": "WRTE", "TE": "WRTE",
         "RB": "RB", "FB": "RB", "HB": "RB", "DE": "F7", "DT": "F7", "NT": "F7", "DL": "F7", "LB": "F7", "ILB": "F7",
         "OLB": "F7", "MLB": "F7", "CB": "DB", "DB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "SAF": "DB", "K": "K"}
GROUPS = ["OL", "WRTE", "RB", "F7", "DB", "K"]
OFFENSE = {"QB", "OL", "WRTE", "RB"}
ROSTER_FROM = 2016   # weekly roster statuses before 2016 are not week by week (reserve players "played" 80% of games)
MIN_GAMES_SHARE, MIN_SNAP_SHARE, EARLY_GAMES, LAST_SEASON_GAMES = 0.5, 0.5, 4, 8
# report categories, in the order they are checked
CATS = ["gone", "reserve", "out", "doubtful", "q_dnp", "q_lp", "q_fp", "listed", "none"]


# Columns a downloaded file must carry before it may replace the copy on disk (finding 3 of the Dec 12 re-review): the
# ones Avail reads, plus season. An HTML error page, a moved file or a changed format fails this check.
REQUIRED = {"inj": ["season", "game_type", "team", "week", "gsis_id", "full_name", "report_status", "practice_status"],
            "snap": ["season", "game_type", "week", "pfr_player_id", "position", "team", "offense_pct", "defense_pct", "st_snaps"],
            "ros": ["season", "team", "week", "status", "gsis_id", "pfr_id", "position", "full_name", "game_type"],
            "stats": ["player_id", "player_display_name", "position", "season", "week", "season_type", "team", "attempts",
                      "sacks_suffered", "carries", "passing_epa", "rushing_epa"]}
MIN_KEEP = 0.9   # a new copy of a season's file must have at least this share of the rows of the copy it replaces (the
                 # files only grow through a season, so fewer rows means a cut-off or partial file)


def check_download(path, key, season, old=None):
    """None when the file at `path` is a usable nflverse `key` file for `season`, else the reason it is not: the header
    must hold REQUIRED[key], the file must end with a complete line and parse, every row must be from `season`, and it
    must keep at least MIN_KEEP of the rows of `old` (the copy it would replace), when there is one."""
    path = pathlib.Path(path)
    try:
        with open(path, "rb") as f:
            head = f.readline().decode("utf-8", "replace").strip().lstrip("\ufeff")
            f.seek(0, os.SEEK_END)
            if f.tell() == 0: return "empty file"
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n": return "last line is incomplete (cut-off download)"
        cols = [c.strip().strip('"') for c in head.split(",")]
        miss = [c for c in REQUIRED[key] if c not in cols]
        if miss: return f"not a {key} file: header lacks {', '.join(miss[:4])}" + (" ..." if len(miss) > 4 else "")
        x = pd.read_csv(path, usecols=["season"], low_memory=False)
        if len(x) and not (pd.to_numeric(x.season, errors="coerce") == season).all(): return f"rows from a season other than {season}"
        if old is not None and pathlib.Path(old).exists():
            try:
                n_old = len(pd.read_csv(old, usecols=["season"], low_memory=False))
            except Exception:   # noqa: BLE001 - an unreadable old copy is no reason to keep it
                n_old = 0
            if len(x) < MIN_KEEP * n_old: return f"{len(x)} rows against {n_old} in the copy on disk (cut-off or partial file)"
        return None
    except Exception as e:   # noqa: BLE001 - reported to the caller, which keeps the old file
        return f"unreadable: {e}"


def fetch(seasons, force=False, data_dir=DATA, keys=None, rel=REL, deadline=None, tries=3, log=None):
    """Download the nflverse files for each season into data_dir. Each file goes to a temporary name first and replaces
    the old one only when the new download is complete and passes check_download, so a failed pull, an HTML error page
    or a cut-off file never removes or replaces a good file. deadline (a time.monotonic() value) caps the whole pull:
    once it passes, the files not yet fetched count as failed and keep their older copies. tries: attempts per file.
    log: an optional dict that collects {file: reason} for each failure. Returns the list of files that failed."""
    import time
    data_dir = pathlib.Path(data_dir); data_dir.mkdir(parents=True, exist_ok=True); bad = []
    for y in seasons:
        for k, f in FILES.items():
            if keys is not None and k not in keys: continue
            dest = data_dir / pathlib.Path(f.format(y=y)).name
            if dest.exists() and not force: continue
            tmp = dest.with_name(dest.name + ".part")
            left = None if deadline is None else deadline - time.monotonic()
            if left is not None and left < 1:
                bad.append(dest.name)
                if log is not None: log[dest.name] = "time limit reached"
                continue
            per = 120 if left is None else max(1, min(120, int(left)))
            cmd = ["curl", "-sfL", "--connect-timeout", str(min(10, per)), "--max-time", str(per), "-o", str(tmp), f"{rel}/{f.format(y=y)}"]
            if tries > 1: cmd[2:2] = ["--retry", str(tries - 1)] + ([] if left is None else ["--retry-max-time", str(per)])
            why = None
            try:
                r = subprocess.run(cmd, timeout=None if left is None else left + 2, capture_output=True)
                if r.returncode == 28 and deadline is not None: why = "time limit reached"   # curl: operation timed out
                elif r.returncode != 0 or not tmp.exists(): why = f"download failed (curl exit {r.returncode})"
                else: why = check_download(tmp, k, y, old=dest)
            except subprocess.TimeoutExpired:
                why = "time limit reached"
            except OSError as e:
                why = f"download failed ({e})"
            if why is None:
                os.replace(tmp, dest)   # atomic swap: the old file is replaced only by a complete, checked new one
            else:
                bad.append(dest.name)
                if log is not None: log[dest.name] = why
            tmp.unlink(missing_ok=True)
    return bad


def ensure(season, max_age_h=6.0, data_dir=DATA, rel=REL, budget_s=None, tries=3):
    """Production pull: this season's four files (downloaded again when older than max_age_h hours) and last season's
    snap counts, injuries and rosters (for a team's first games). A failed or rejected download keeps the older file.
    budget_s caps the whole pull in seconds (the shadow uses a short one with one try, so a hung host cannot hold up
    the post). Returns {"failed": [files that did not download], "missing": [files absent after the pull],
    "age_h": {file: hours since it was written}, "why": {file: reason it failed}, "timed_out": bool}."""
    import time
    deadline = None if budget_s is None else time.monotonic() + budget_s
    data_dir = pathlib.Path(data_dir); bad, missing, age, why = [], [], {}, {}
    for y, keys in ((season, ("inj", "snap", "ros", "stats")), (season - 1, ("inj", "snap", "ros"))):
        for k in keys:
            dest = data_dir / pathlib.Path(FILES[k].format(y=y)).name
            stale = not dest.exists() or (y == season and time.time() - dest.stat().st_mtime > max_age_h * 3600)
            if stale:
                bad += fetch([y], force=True, data_dir=data_dir, keys=(k,), rel=rel, deadline=deadline, tries=tries, log=why)
            if dest.exists():
                age[dest.name] = round((time.time() - dest.stat().st_mtime) / 3600, 1)
            else:
                missing.append(dest.name)
    return {"failed": bad, "missing": missing, "age_h": age, "why": why,
            "timed_out": any(v == "time limit reached" for v in why.values())}


def _fix(s):
    return s.replace(TEAM_FIX)


def load_params(path=PARAMS):
    return json.load(open(path))


class Avail:
    """Availability tables for some seasons (each season needs the season before it for early weeks and QB history)."""

    def __init__(self, seasons, data_dir=DATA, qb_hist=QB_HIST):
        self.dir = pathlib.Path(data_dir)
        self.seasons = sorted(set(seasons))
        snaps, ros, inj, st = [], [], [], []
        for y in self.seasons:
            f = self.dir / f"snap_counts_{y}.csv"
            if f.exists() and f.stat().st_size > 1000:
                s = pd.read_csv(f, usecols=["season", "game_type", "week", "pfr_player_id", "position", "team", "offense_pct",
                                            "defense_pct", "st_snaps"])
                snaps.append(s[s.game_type == "REG"])
            f = self.dir / f"roster_weekly_{y}.csv"
            if f.exists():
                r = pd.read_csv(f, low_memory=False, usecols=["season", "team", "week", "status", "gsis_id", "pfr_id", "position",
                                                               "full_name", "game_type"])
                ros.append(r[r.game_type == "REG"])
            f = self.dir / f"injuries_{y}.csv"
            if f.exists():
                i = pd.read_csv(f, usecols=["season", "game_type", "team", "week", "gsis_id", "full_name", "report_status",
                                            "practice_status"])
                inj.append(i[i.game_type == "REG"])
            f = self.dir / f"stats_player_week_{y}.csv"
            if f.exists():
                q = pd.read_csv(f, usecols=["player_id", "player_display_name", "position", "season", "week", "season_type",
                                            "team", "attempts", "sacks_suffered", "carries", "passing_epa", "rushing_epa"])
                st.append(q[(q.season_type == "REG") & (q.position == "QB")])
        R = pd.concat(ros, ignore_index=True) if ros else pd.DataFrame(columns=["season", "team", "week", "status", "gsis_id", "pfr_id", "position", "full_name"])
        R["team"] = _fix(R.team)
        self.names = R.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name.to_dict()
        pfr = R.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id", keep="last").set_index("pfr_id").gsis_id
        # snaps: one row per player per team-game, unit share, took part (offense or defense snaps; kickers: any kick snap)
        S = pd.concat(snaps, ignore_index=True) if snaps else pd.DataFrame(columns=["season", "week", "pfr_player_id", "position", "team", "offense_pct", "defense_pct", "st_snaps"])
        S["team"] = _fix(S.team)
        S["gsis"] = S.pfr_player_id.map(pfr)
        S["grp"] = S.position.map(GROUP)
        S = S[S.grp.notna()].copy()
        off = S.grp.isin(OFFENSE)
        S["pct"] = np.where(off, S.offense_pct, S.defense_pct)
        S.loc[S.grp == "K", "pct"] = (S.loc[S.grp == "K", "st_snaps"] > 0).astype(float)
        S["played"] = S.pct > 0
        S["gsis"] = S.gsis.fillna("pfr:" + S.pfr_player_id.astype(str))
        self.snap = S[["season", "week", "team", "gsis", "grp", "pct", "played"]].reset_index(drop=True)
        self._st = {k: x for k, x in self.snap.groupby(["season", "team"])}
        self.team_weeks = {(int(s), t): sorted(x.week.unique().astype(int)) for (s, t), x in self.snap.groupby(["season", "team"])}
        self.played = {k: set(x.gsis[x.played]) for k, x in self.snap.groupby(["season", "week", "team"])}
        # roster: (season, week) -> {gsis: (team, status)}; INA is a game-day inactive set after the fact, so it reads as ACT
        R = R.dropna(subset=["gsis_id"])
        R["status"] = R.status.replace({"INA": "ACT"})
        self.ros = {(int(s), int(w)): dict(zip(x.gsis_id, zip(x.team, x.status))) for (s, w), x in R.groupby(["season", "week"])}
        self.ros_weeks = {int(s): sorted(int(w) for (ss, w) in self.ros if ss == s) for s in R.season.unique()}
        self.ros_teams = {(int(s), int(w)): set(x.team) for (s, w), x in R.groupby(["season", "week"])}
        # injury report: (season, week, team) -> {gsis: category}
        I = pd.concat(inj, ignore_index=True) if inj else pd.DataFrame(columns=["season", "team", "week", "gsis_id", "report_status", "practice_status"])
        I["team"] = _fix(I.team)
        I["cat"] = [self._cat(r, p) for r, p in zip(I.report_status, I.practice_status)]
        self.inj = {(int(s), int(w), t): dict(zip(x.gsis_id, x.cat)) for (s, w, t), x in I.groupby(["season", "week", "team"])}
        self.inj_names = dict(zip(I.gsis_id, I.full_name))
        # quarterback plays and EPA per player-week
        Q = pd.concat(st, ignore_index=True) if st else pd.DataFrame(columns=["player_id", "season", "week", "attempts", "sacks_suffered", "carries", "passing_epa", "rushing_epa"])
        Q["plays"] = Q.attempts.fillna(0) + Q.sacks_suffered.fillna(0) + Q.carries.fillna(0)
        Q["epa"] = Q.passing_epa.fillna(0) + Q.rushing_epa.fillna(0)
        if "player_display_name" in Q:
            for gid, nm in zip(Q.player_id, Q.player_display_name): self.names.setdefault(gid, nm)
        Q = Q.groupby(["player_id", "season", "week"])[["plays", "epa"]].sum().reset_index()
        if qb_hist is not None and pathlib.Path(qb_hist).exists():   # earlier seasons from the stored history (week 0 = whole season)
            H = pd.read_csv(qb_hist)
            H = H[~H.season.isin(Q.season.unique())].assign(week=0)
            Q = pd.concat([H[["player_id", "season", "week", "plays", "epa"]], Q], ignore_index=True)
        self.qb = Q
        self._qbv = {}

    @staticmethod
    def _cat(rep, prac):
        rep = rep if isinstance(rep, str) else ""
        prac = prac if isinstance(prac, str) else ""
        if rep == "Out": return "out"
        if rep == "Doubtful": return "doubtful"
        if rep == "Questionable":
            return "q_dnp" if "Did Not" in prac else ("q_lp" if "Limited" in prac else "q_fp")
        return "listed"

    # ------------------------------------------------------------------ regulars
    def regulars(self, season, week, team):
        """{gsis: (group, weight)} for the team before `week` of `season` (games of earlier weeks only)."""
        empty = self.snap.iloc[:0]
        weeks = [w for w in self.team_weeks.get((season, team), []) if w < week]
        win = self._st.get((season, team), empty); win = win[win.week < week]
        n = len(weeks)
        if n < EARLY_GAMES:
            lw = self.team_weeks.get((season - 1, team), [])[-LAST_SEASON_GAMES:]
            if lw:
                last = self._st.get((season - 1, team), empty); last = last[last.week.isin(lw)]
                # last season's players count only if they are on this team's roster now (latest roster at or before week)
                ro = self.roster(season, week, team)
                if ro:
                    last = last[[ro.get(g, (None,))[0] == team for g in last.gsis]]
                win = pd.concat([win, last]); n += len(lw)
        if not n or not len(win): return {}
        g = win[win.played].groupby("gsis").agg(n=("pct", "size"), share=("pct", "mean"), grp=("grp", lambda x: x.mode().iat[0]))
        g = g[(g.n >= MIN_GAMES_SHARE * n) & (g.share >= MIN_SNAP_SHARE) & (g.grp != "QB")]
        return {k: (v.grp, float(v.share)) for k, v in g.iterrows()}

    def roster(self, season, week, team=None):
        """Roster snapshot for the week, or the latest earlier one this season (None if there is none). With a team,
        the latest snapshot that lists that team (a team on a bye can be missing from its week's snapshot)."""
        ws = [w for w in self.ros_weeks.get(season, []) if w <= week and (team is None or team in self.ros_teams.get((season, w), ()))]
        return self.ros.get((season, ws[-1])) if ws else None

    # ------------------------------------------------------------------ who is missing
    def category(self, season, week, team, gsis, this_season_played=True):
        """Report category of a regular before the game of `week`: gone (not on the team), reserve (injured reserve and
        other reserve lists), out, doubtful, questionable by practice status, listed without a status, none."""
        ro = self.roster(season, week, team) if season >= ROSTER_FROM else None
        if ro is not None:
            t, stt = ro.get(gsis, (None, None))
            if t != team or stt in ("CUT", "RET", "TRD", "TRT", "TRC", "EXE", "UFA", "RFA"):
                return "gone"
            if stt not in ("ACT", "DEV", None):
                return "reserve"
        return self.inj.get((season, week, team), {}).get(gsis, "none")

    def missed(self, season, week, team, gsis):
        """1 when the player took no snaps for the team in its game of that week (past games only)."""
        return 0.0 if gsis in self.played.get((season, week, team), ()) else 1.0

    # ------------------------------------------------------------------ quarterbacks
    def qb_value(self, gsis, season, week, P):
        """Shrunk EPA per play before `week` of `season`: earlier seasons discounted by P['qb_decay'] per season, shrunk
        toward P['qb_prior'] with P['qb_n0'] pseudo plays."""
        key = (gsis, season, week, P["qb_decay"], P["qb_n0"], P["qb_prior"])
        if key in self._qbv: return self._qbv[key]
        q = self.qb[(self.qb.player_id == gsis) & ((self.qb.season < season) | ((self.qb.season == season) & (self.qb.week < week)))]
        wgt = P["qb_decay"] ** (season - q.season.to_numpy())
        n = float((wgt * q.plays.to_numpy()).sum()); e = float((wgt * q.epa.to_numpy()).sum())
        v = (e + P["qb_n0"] * P["qb_prior"]) / (n + P["qb_n0"])
        self._qbv[key] = (v, n)
        return v, n

    def qb_gap(self, usual, starter, season, week, P):
        """EPA per play lost when `starter` plays instead of `usual` (0 when they are the same or either is unknown)."""
        if not isinstance(usual, str) or not isinstance(starter, str) or usual == starter: return 0.0
        return self.qb_value(usual, season, week, P)[0] - self.qb_value(starter, season, week, P)[0]


def usual_qbs(done, decay=1.0):
    """{team: (id, starts)}: the team's usual starting quarterback from its finished games. decay=1 (the shipped rule,
    same as sim.usual_qb): most starts this season. decay<1: each start counts decay**(team games since it), so a
    replacement who keeps starting becomes the usual one sooner; starts is still his plain count of starts."""
    seq = team_starts(done); out = {}
    for t, qs in seq.items():
        if not qs: continue
        n = len(qs); c, raw = {}, {}
        for i, q in enumerate(qs):
            c[q] = c.get(q, 0.0) + decay ** (n - 1 - i); raw[q] = raw.get(q, 0) + 1
        best = max(c.items(), key=lambda kv: kv[1])[0]   # ties: the first one seen, as sim.usual_qb
        out[t] = (best, raw[best])
    return out


def team_starts(done):
    """{team: [starting quarterback of each finished game, in week order]} (games with no listed starter left out)."""
    seq = {}
    for x in done.sort_values("week", kind="stable").itertuples():
        for t, q in ((x.home_team, getattr(x, "home_qb_id", None)), (x.away_team, getattr(x, "away_qb_id", None))):
            seq.setdefault(t, [])
            if isinstance(q, str): seq[t].append(q)
    return seq


def qb_flag_cost(P, k):
    """Fixed cost of a change of starter when the replacement has already started k of the team's games this season.
    One value (beta_qbflag) unless P["qb_flag_bins"] splits it by k (beta_qbflag_bins, one value per bin)."""
    bins = P.get("qb_flag_bins")
    if not bins: return P["beta_qbflag"]
    return P["beta_qbflag_bins"][sum(k >= b for b in bins)]


def qb_settled(P, A, q, season, week, k):
    """True when the replacement counts as the team's starter now: P["qb_settle_plays"] plays this season before the
    week, or P["qb_settle_starts"] starts for the team (both off in the shipped parameters)."""
    if P.get("qb_settle_starts") and k >= P["qb_settle_starts"]: return True
    if P.get("qb_settle_plays") and isinstance(q, str) and A.qb_value(q, season, week, P)[1] >= P["qb_settle_plays"]: return True
    return False


def state_of(cat, missed):
    """State used for later weeks: report group at the info week and, when that game is over, whether he missed it."""
    grp = {"gone": "gone", "reserve": "reserve", "out": "out", "doubtful": "out", "q_dnp": "q", "q_lp": "q", "q_fp": "q"}.get(cat, "ok")
    return grp if missed is None else f"{grp}|{int(missed)}"


def miss_prob(P, cat, k=0, missed=None):
    """Chance a regular misses a game k weeks after his latest final report (k=0: the report is for that game)."""
    if k <= 0: return P["rates"][cat]
    if k > P.get("carry_max_k", 99): return 0.0
    st = state_of(cat, missed)
    if not P.get("carry_healthy", True) and st in ("ok", "ok|0", "q|0", "out|0", "reserve|0", "gone|0"):
        return 0.0   # only absences already known (missed the last game, or out or on a reserve list) are carried
    if k >= 2 and P.get("carry_long_states") is not None and st not in P["carry_long_states"]:
        return 0.0   # past next week, only players on a reserve list or no longer with the team are carried
    curve = P["surv"].get(st) or P["surv"][state_of(cat, None)]
    return curve[min(k, len(curve)) - 1]


def has_final_report(A, season, week, team, done_weeks):
    """A week's report counts once it carries game designations for the team, or once the team's game that week is over
    (a report with practice lines only, as on a Wednesday, is not used)."""
    rep = A.inj.get((season, week, team))
    if week in done_weeks: return True
    return bool(rep) and any(c not in ("listed", "none") for c in rep.values())


def losses(A, P, season, done, left, info_max=None, listed_max=None):
    """Availability losses in points for one season.

    done: finished REG games of the season; left: games to predict (any later weeks).
    info_max: latest week whose injury report and roster may be used (None: every final report there is, as in
    production). listed_max: latest week whose listed starting quarterbacks may be used (None: all that are listed).
    Returns (past, pre): past {game_id: (L_home, L_away)} for done games, measured from who played (regulars and
    quarterback values as of now); pre {game_id: {"home": (L, by_group, players), "away": ...}} for left games.
    A team's loss is positive when it is weaker than with its regulars."""
    teams = sorted(set(done.home_team) | set(done.away_team) | set(left.home_team) | set(left.away_team))
    nxt = {}
    for x in left.itertuples():
        for t in (x.home_team, x.away_team): nxt[t] = min(nxt.get(t, 99), int(x.week))
    dw = {t: set(done.week[(done.home_team == t) | (done.away_team == t)].astype(int)) for t in teams}
    asof = {t: nxt.get(t, max(dw[t], default=0) + 1) for t in teams}
    regs = {t: A.regulars(season, asof[t], t) for t in teams}
    usual = usual_qbs(done, P.get("qb_usual_decay", 1.0))
    wkq = {}   # team -> [(week, starting quarterback)] of its finished games
    for x in done.itertuples():
        for t, q in ((x.home_team, getattr(x, "home_qb_id", None)), (x.away_team, getattr(x, "away_qb_id", None))):
            if isinstance(q, str): wkq.setdefault(t, []).append((int(x.week), q))

    def kof(t, q, wk):   # starts for team t by q before week wk
        return sum(1 for w, qq in wkq.get(t, ()) if qq == q and w < wk)

    def qloss(t, uq, q, wk, k):   # points lost when q starts instead of the usual uq (0 when settled)
        if qb_settled(P, A, q, season, vw[t], k): return 0.0
        return qb_flag_cost(P, k) + P["beta_qb"] * (qbv(uq, t) - qbv(q, t))
    vw = {t: asof[t] for t in teams}

    def qbv(q, t):
        return A.qb_value(q, season, vw[t], P)[0] if isinstance(q, str) else P["qb_prior"]

    past = {}
    for x in done.itertuples():
        out = []
        for t, q in ((x.home_team, getattr(x, "home_qb_id", None)), (x.away_team, getattr(x, "away_qb_id", None))):
            u = usual.get(t, (None, 0)); Q = 0.0
            if u[0] is not None and u[1] >= P.get("qb_min_starts", 3) and isinstance(q, str) and q != u[0]:
                Q = qloss(t, u[0], q, int(x.week), kof(t, q, int(x.week)))
            if (season, int(x.week), t) not in A.played:   # no snap counts for this game: only the quarterback is measured
                out.append((Q, Q)); continue
            L = sum(P["beta"].get(grp, 0.0) * wt * A.missed(season, int(x.week), t, gs) for gs, (grp, wt) in regs[t].items())
            out.append((L + Q, Q))
        past[x.game_id] = (out[0][0], out[1][0], out[0][1], out[1][1])   # home total, away total, home QB part, away QB part

    # latest usable report week per team, and the other quarterback each team has used most recently
    alt = {}
    for x in done.sort_values("week").itertuples():
        for t, q in ((x.home_team, getattr(x, "home_qb_id", None)), (x.away_team, getattr(x, "away_qb_id", None))):
            if isinstance(q, str) and q != usual.get(t, (None,))[0]: alt[t] = q
    pre = {}
    for x in left.itertuples():
        wk = int(x.week); res = {}
        for side, t, q in (("home", x.home_team, getattr(x, "home_qb_id", None)), ("away", x.away_team, getattr(x, "away_qb_id", None))):
            if info_max is None:
                rws = [r for r in range(wk, 0, -1) if has_final_report(A, season, r, t, dw[t])]
            else:   # backtests: the report of every week up to info_max is final
                lim = min(wk, info_max)
                rws = [r for r in range(lim, 0, -1) if r in dw[t] or (season, r, t) in A.inj or (r == wk and r == lim)]
            r = rws[0] if rws else None
            probs = {}
            for gs in regs[t]:
                if r is None: probs[gs] = P["rates"]["none"]; continue
                cat = A.category(season, r, t, gs)
                k = wk - r
                m = A.missed(season, r, t, gs) if (r in dw[t] and (season, r, t) in A.played) else None
                probs[gs] = miss_prob(P, cat, k, m)
            L, by, who = team_loss(A, P, season, wk, t, regs[t], probs, 0.0)
            u = usual.get(t, (None, 0))
            if u[0] is not None and u[1] >= P.get("qb_min_starts", 3):
                if isinstance(q, str) and (listed_max is None or wk <= listed_max):
                    if q != u[0]:
                        qq = qloss(t, u[0], q, wk, kof(t, q, wk)); by["QB"] = qq; L += qq
                        if qq: who.append((u[0], "QB", qq))
                    res[side] = (L, by, who); continue
                elif r is not None:   # no listed starter: chance the usual one misses, replaced by the latest other starter
                    cat = A.category(season, r, t, u[0])
                    m = None
                    if r in dw[t]:
                        gr = done[(done.week == r) & ((done.home_team == t) | (done.away_team == t))]
                        if len(gr):
                            g0 = gr.iloc[0]; m = float((g0.home_qb_id if g0.home_team == t else g0.away_qb_id) != u[0])
                    qp = miss_prob(P, cat, wk - r, m)
                    a_ = alt.get(t); ka = kof(t, a_, wk) if isinstance(a_, str) else 0
                    qp = 0.0 if qb_settled(P, A, a_, season, vw[t], ka) else qp
                    qgap = qp * (qbv(u[0], t) - qbv(a_, t))
                    by["QB"] = qp * qb_flag_cost(P, ka) + P["beta_qb"] * qgap; L += by["QB"]
                    if by["QB"]: who.append((u[0], "QB", by["QB"]))
                    res[side] = (L, by, who); continue
            by["QB"] = 0.0   # no usual starter yet (fewer than qb_min_starts), or nothing known about this week
            res[side] = (L, by, who)
        pre[x.game_id] = res
    return past, pre


def adjusted_margins(done, past, qb_only=False):
    """Home margins with each side's measured loss added back: what the two teams would have scored at full strength."""
    i = 2 if qb_only else 0
    lh = np.array([past.get(g, (0.0,) * 4)[i] for g in done.game_id], float)
    la = np.array([past.get(g, (0.0,) * 4)[i + 1] for g in done.game_id], float)
    return (done.home_score - done.away_score).to_numpy(float) + lh - la


def team_loss(A, P, season, week, team, regs, probs, qb_gap):
    """Points lost: sum over regulars of group value x weight x chance he is missing, plus the quarterback gap x slope.
    Returns (total, {group: points}, [(gsis, group, points)])."""
    by = {g: 0.0 for g in GROUPS}; who = []
    for gsis, (grp, wgt) in regs.items():
        p = probs.get(gsis, 0.0)
        if p <= 0: continue
        pts = P["beta"].get(grp, 0.0) * wgt * p
        by[grp] += pts
        if pts: who.append((gsis, grp, pts))
    q = P["beta_qb"] * qb_gap
    by["QB"] = q
    return sum(by.values()), by, who
