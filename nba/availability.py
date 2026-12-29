"""Who plays tonight and what it is worth: the player layer of the NBA pregame number (model 14 version 3, Dec 12 2026;
whitepaper docs/whitepapers/nba-game-prediction.md, review docs/whitepapers/review/nba-injuries.md).

  table(asof)                 every rostered player before `asof`: team, typical minutes, value (players.py)
  past_adjustment(asof)       for each game this season before `asof`, each team's strength with the players it had
                              that night minus its full-strength lineup (points); models.rating subtracts it from each
                              game's margin, so the team rating means "at full strength"
  tonight(team, asof, inj)    expected strength tonight minus full strength, from ESPN's injury report and who missed
                              the team's recent games, with the players named for the card
  future(asof, inj, games)    the same for every remaining game, for the season simulation (long absences carried)

Player value: his Game Score per 48 minutes in points (GS_COEF x GS48; this season plus earlier seasons at half weight
per season back, 300 minutes of shrinkage, players.Chain). Until the Dec 12 2026 retest the value was half Game Score
and half a regularized plus-minus from lineup stretches (W_RAPM 0.5); on production-like inputs the two tie on unseen
games (blend minus Game Score only +0.0001 [-0.0006, +0.0009] log loss, development seasons -0.0003 [-0.0009, +0.0004]),
so the simpler value ships and W_RAPM = 0 skips the lineup fit. Last season's state comes from
nba/ref/player_prior_2026_27.csv (built by nba/review/inj_rapm.py from the 2017-18 to 2025-26 seasons); this season's
from nba/data. The roster is every player with minutes this season, on the team of his latest box-score row, or on his
new team once ESPN's rosters or injury report list him there (rosters.py, from Dec 30 2026).

Chance a player sits tonight:
  ESPN "Out" or a suspension           Q_OUT (1.0); Out after missing his team's last 5+ games with no future return
                                       date in the comment: Q_OUT_LONG (0.86). Out with a return date still ahead, or
                                       season-ending news, counts Q_OUT until that date (Model Reviewer C2, Dec 12 2026)
  ESPN "Day-To-Day" (questionable)     Q_DTD (0.45: 7 of 16 sat, Dec 8 and Dec 10 reports), or the streak chance if higher
  not listed, missed the last k games  Q_STREAK[k] (0.54 after one game, 0.966 after 21+; 2017-18 to 2021-22)
  not listed, played last game         0
Minutes: players.allocate (the missing minutes go down the depth chart). Points: K_T x (home gap - away gap), the
gap between the teams capped at CAP points first (a guard: it has never bound).
"""
import datetime as dt, hashlib, json, pathlib, pickle, re, unicodedata
import numpy as np, pandas as pd

import models as M
import players as PL
import rosters as RO

ROOT = pathlib.Path(__file__).resolve().parent
PRIOR_FILE = ROOT / "ref" / "player_prior_2026_27.csv"
CACHE = ROOT / "raw" / "player_values.pkl"
VERSION = 2   # 2: min_now (this season's minutes) in the tables, Dec 12 2026

# Fitted on 2017-18 to 2021-22 with the win-chance scale held at models.SIGMA and production-like availability (ten
# simulated morning reports per game, log loss averaged over them; nba/review/inj_retest.py, Dec 12 2026 retest).
# The first fit (K_R 1.3, K_T 0.9) used who actually played, which production never knows.
W_RAPM = 0.0     # player value: share of the lineup plus-minus (0 = Game Score per 48 only; see above)
GS_COEF = 0.393  # Game Score per 48 -> points per 48 on the floor (lineup stretches, 2017-18 to 2021-22)
K_R = 0.95       # multiple of each past game's missing-player value taken out of the rating's margin
K_T = 0.7        # points per point of tonight's availability gap
CAP = 12.0       # the two teams' availability gap counts at most this many points (before K_T); never reached so far
Q_OUT, Q_DTD = 1.0, 0.45
Q_OUT_LONG, LONG_K = 0.86, 5   # Out after missing his team's last 5+ games: 31 of 36 sat on Dec 8 and 10 (the 5 who
                               # played were all returning from long absences); shorter streaks: 14 of 14 sat. Only
                               # for open-ended listings: Out with a return date still ahead (or season-ending) counts
                               # Q_OUT until the date (11 of 11 such listings sat; the open-ended ones 20 of 25, kept at
                               # 0.86 until the Jan 2 refit on every saved report, as pre-registered)
MIN_SEASON = True  # the roster needs minutes this season: a player whose only rows are DNPs carries no minutes (F7)
Q_STREAK = ((1, 0.54), (2, 0.69), (3, 0.76), (5, 0.83), (10, 0.89), (20, 0.946), (10 ** 6, 0.966))
ROSTER_DAYS = 400  # players kept in the value tables; the roster itself is this season's (see prepared)
LISTED_MIN = 0.3  # a player is named on the card when his expected absence is worth this many points or more


def q_streak(k):
    """Chance a player who has missed his team's last k games misses the next one."""
    if k <= 0:
        return 0.0
    for hi, q in Q_STREAK:
        if k <= hi:
            return q
    return Q_STREAK[-1][1]


# ---------------------------------------------------------------- this season's tables
def season_tables():
    """(games, box, events) for this season from nba/data, in the shape players.lineup_segments reads."""
    t = M.tg(); h = t[t.home]
    g = pd.DataFrame({"game_id": h.game_id.astype(str), "date": h.date, "home": h.team, "away": h.opp,
                      "home_score": h.pts, "away_score": h.pts_o, "poss": h.poss}).sort_values(["date", "game_id"])
    b = M.PB.copy()
    b["played"] = (~b.dnp.astype(bool)) & (pd.to_numeric(b.MIN, errors="coerce").fillna(0) > 0)
    b["starter"] = b.starter.astype(bool)
    for c, (x, y) in {"FG": ("FGM", "FGA"), "3PT": ("TPM", "TPA"), "FT": ("FTM", "FTA")}.items():
        mk = b[c].fillna("0-0").astype(str).str.split("-", expand=True)
        b[x], b[y] = pd.to_numeric(mk[0], errors="coerce"), pd.to_numeric(mk[1], errors="coerce")
    b["date"] = b.game_id.map(dict(zip(g.game_id, g.date)))
    for c in ["MIN", "PTS", "FGM", "FGA", "TPM", "TPA", "FTM", "FTA", "OREB", "DREB", "AST", "STL", "BLK", "TO", "PF"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b[b.date.notna()]
    if W_RAPM <= 0:                                    # Game Score value: no play-by-play needed
        return g.reset_index(drop=True), b.reset_index(drop=True), None
    p = M.plays()
    gi = M.GAMES.set_index("game_id")
    sub = p.type.eq("Substitution")
    ev = pd.DataFrame({"game_id": p.game_id, "period": p.period.astype(int), "clock": p.clock, "team": p.team.fillna(""),
                       "type": p.type.fillna(""), "p1": p.p1.fillna(""), "p2": p.p2.fillna(""), "p3": "",
                       "pts": (pd.to_numeric(p.value, errors="coerce").fillna(0) * p.scoring.astype(str).eq("True")).astype(int),
                       "home": p.game_id.map(gi.home), "away": p.game_id.map(gi.away),
                       "sub_in": np.where(sub, p.p1.fillna(""), ""), "sub_out": np.where(sub, p.p2.fillna(""), "")})
    return g.reset_index(drop=True), b.reset_index(drop=True), ev


# ---------------------------------------------------------------- values before every game date
_TABLES = None


def _key():
    h = hashlib.sha1()
    h.update(f"v{VERSION}|{PL.PARAMS}|{PL.BETA}|{PL.ROT_SHARE}|{PL.MIN_CAP}|{W_RAPM > 0}".encode())
    h.update(PRIOR_FILE.read_bytes())
    h.update(",".join(sorted(M.GAMES.game_id.astype(str))).encode())
    h.update(str(len(M.PB)).encode())
    return h.hexdigest()


def tables():
    """{date: roster table before that date's games, 'end': after every final on file}; cached in nba/raw/."""
    global _TABLES
    if _TABLES is not None:
        return _TABLES
    key = _key()
    if CACHE.exists():
        try:
            d = pickle.loads(CACHE.read_bytes())
            if d.get("key") == key:
                _TABLES = d["tables"]
                return _TABLES
        except Exception:  # noqa: BLE001 (a stale or partial cache is rebuilt)
            pass
    g, b, ev = season_tables()
    # the lineup plus-minus is only needed when it is part of the value (W_RAPM > 0); typical minutes, teams and Game
    # Score come from the box scores alone
    seg = PL.lineup_segments(ev, b)[0] if W_RAPM > 0 else pd.DataFrame(columns=["game_id", "h", "a", "dur", "hp", "ap"])
    ch = PL.Chain.from_export(pd.read_csv(PRIOR_FILE, dtype={"player_id": str, "team": str, "seen": str}).set_index("player_id"))
    out = {}
    for st in ch.season(g, b, seg, PL.PARAMS, final=True):
        v, _, b0 = PL.values(st, PL.PARAMS, PL.BETA)
        out[st["date"]] = PL.roster_table(ch, st, v, b0, ROSTER_DAYS)
    _TABLES = out
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_bytes(pickle.dumps({"key": key, "tables": out}))
    return out


def table(asof=None):
    """Roster table before `asof` (YYYY-MM-DD): the state before the first game date on or after it."""
    T = tables()
    if asof is None:
        return T["end"]
    later = sorted(d for d in T if d != "end" and d >= asof)
    return T[later[0]] if later else T["end"]


def season_start():
    """First game date of this season on file."""
    return str(M.GAMES.date_et.min())


_MOVES = {}


def moves(asof=None):
    """{player id: (new team, first day listed there)}: traded players who have no box score yet for the new team."""
    if asof not in _MOVES:
        V = table(asof); V = V[V.seen >= season_start()]
        _MOVES[asof] = RO.moves(dict(zip(V.index, zip(V.team, V.seen))), asof, names(), name_key)
    return _MOVES[asof]


def prepared(asof=None):
    """(roster table with the value used, column 'val'; bench value). The roster is every player with a box-score
    row (played or DNP) this season, on the team of his latest row (his new team once he is listed there: moves); a player last seen in an earlier season (a summer
    departure, a two-way player gone to another league) is left out, as is a player hurt since before opening night
    until he first appears. Each half of the value is filled, for a player who has none yet, with its bench level
    (average of players under 12 typical minutes); the bench value also prices minutes no rostered player covers."""
    V = table(asof); V = V[V.mpg.notna() & (V.seen >= season_start())].copy()
    if MIN_SEASON:
        V = V[V.min_now > 0]
    mv = moves(asof)
    if mv:
        V["team"] = [mv[p][0] if p in mv else t for p, t in zip(V.index, V.team)]
    if V.empty:                                        # opening night: nobody has a row yet, nothing to adjust
        return V.assign(val=pd.Series(dtype=float)), 0.0
    r_rep = float(V.v[(V.mpg < 12) & V.v.notna()].mean())
    vg = GS_COEF * V.gs48
    g_rep = float(vg[(V.mpg < 12) & vg.notna()].mean())
    V["val"] = W_RAPM * V.v.fillna(r_rep) + (1 - W_RAPM) * vg.fillna(g_rep)
    return V, W_RAPM * r_rep + (1 - W_RAPM) * g_rep


def roster(V, team, asof=None):
    """The team's rostered players from a prepared table (typical minutes above 0). Dropping players after N straight
    missed games was tested (N 10 and 25) and not adopted: no gain on the development seasons."""
    return V[(V.team == team) & (V.mpg > 0)]


def _played():
    b = M.PB
    ok = (~b.dnp.astype(bool)) & (pd.to_numeric(b.MIN, errors="coerce").fillna(0) > 0)
    return b[ok].groupby(["game_id", "team"]).player_id.agg(set).to_dict()


def _team_games(team, asof):
    G = M.GAMES[(M.GAMES.date_et < asof) & ((M.GAMES.home == team) | (M.GAMES.away == team))]
    return G.sort_values(["date_et", "game_id"]).game_id.astype(str).tolist()


def _gap(m, v, rep, avail):
    """Strength with `avail` (chance each player plays; rows) minus full strength, points per game."""
    vv = np.r_[np.asarray(v, float), rep]
    full = PL.allocate(m, np.ones(len(m)))[0] @ vv / 48.0
    return PL.allocate(m, avail) @ vv / 48.0 - full


# ---------------------------------------------------------------- the rating: games adjusted to full strength
_PAST = {}


def past_adjustment(asof=None):
    """{(game_id, team): points} for every final before `asof`: the team's strength with the players who played that
    night minus its full-strength roster as of `asof`, with every player valued as of `asof` (earlier games only)."""
    key = asof or "end"
    if key in _PAST:
        return _PAST[key]
    V, rep = prepared(asof)
    played = _played()
    G = M.GAMES if asof is None else M.GAMES[M.GAMES.date_et < asof]
    out = {}
    for T in sorted(set(M.GAMES.home) | set(M.GAMES.away)):
        lst = G[(G.home == T) | (G.away == T)].sort_values(["date_et", "game_id"]).game_id.astype(str).tolist()
        if not lst:
            continue
        R = roster(V, T, asof or "9999")
        U = sorted(set(R.index) | (set().union(*[played.get((g, T), set()) for g in lst]) & set(V.index)))
        VU = V.loc[U]; inR = np.isin(U, R.index)
        av = np.array([[p in played.get((g, T), set()) for p in U] for g in lst], float)
        vv = np.r_[VU.val.values, rep]
        full = PL.allocate(VU.mpg.values[inR], np.ones(inR.sum()))[0] @ np.r_[vv[:-1][inR], rep] / 48.0
        for g, x in zip(lst, PL.allocate(VU.mpg.values, av) @ vv / 48.0 - full):
            out[(g, T)] = float(x)
    _PAST[key] = out
    return out


# ---------------------------------------------------------------- tonight
def name_key(name):
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))


_NAMES = None


def names():
    """{player id: display name} from this season's box scores, else the prior file."""
    global _NAMES
    if _NAMES is None:
        pr = pd.read_csv(PRIOR_FILE, dtype={"player_id": str}, usecols=["player_id", "name"]).dropna()
        _NAMES = dict(zip(pr.player_id, pr.name))
        _NAMES.update(dict(zip(M.PB.player_id.astype(str), M.PB.name)))
    return _NAMES


def _report_status(team, R, inj):
    """{player id: (status, detail, report entry)} for the team's report entries, matched by ESPN id, else by name."""
    nm = names(); by_name = {name_key(nm.get(p, "")): p for p in R.index}
    out = {}
    for i in inj or ():
        if i.get("team") != team:
            continue
        p = str(i.get("id") or "")
        p = p if p in R.index else by_name.get(name_key(i.get("name", "")))
        if p:
            out[p] = (str(i.get("status", "")), str(i.get("detail", "")), i)
    return out


def _stints(asof):
    """{player id: [(first day, team), ...]}, newest first, for players with more than one team this season, a listed move
    included. A player's missed games are his own team's at the time, not every game his new team has played."""
    b = M.PB.assign(date=M.PB.game_id.astype(str).map(dict(zip(M.GAMES.game_id.astype(str), M.GAMES.date_et))))
    b = b[b.date.notna() & (b.date < asof)].sort_values("date", kind="stable"); mv = moves(asof)
    many = b.groupby("player_id").team.transform("nunique") > 1
    out = {}
    for p, x in b[many | b.player_id.isin(mv)].groupby("player_id"):
        st = []
        for d, t in zip(x.date, x.team):
            if not st or st[-1][1] != t:
                st.append((d, t))
        if p in mv:
            st.append((mv[p][1], mv[p][0]))
        out[p] = st[::-1]
    return out


_STINTS = {}


def _streaks(team, asof, R):
    if asof not in _STINTS:
        _STINTS[asof] = _stints(asof) if asof >= RO.FROM else {}
    played = _played(); lst = _team_games(team, asof); out = {}
    date = dict(zip(M.GAMES.game_id.astype(str), M.GAMES.date_et))
    for p in R.index:
        games, end = [(g, team) for g in reversed(lst)], "9999"
        if p in _STINTS[asof]:
            games = []
            for d, t in _STINTS[asof][p]:
                games += [(g, t) for g in reversed(_team_games(t, asof)) if d <= date[g] < end]; end = d
            first = _STINTS[asof][p][-1][1]               # before his first box score: that team's earlier games
            games += [(g, first) for g in reversed(_team_games(first, asof)) if date[g] < end]
        k = 0
        for g in games:
            if p in played.get(g, set()):
                break
            k += 1
        out[p] = k
    return out


def _chance_out(status, k, dated=False):
    """Chance a player sits tonight from his report status and missed-game streak k. dated: the report comment gives a
    return date still ahead of tonight, or season-ending news (sure_out_until), so a long-absent Out player counts 1."""
    st = status.lower()
    if "out" in st or "suspen" in st:
        return Q_OUT_LONG if ("out" in st and k >= LONG_K and not dated) else Q_OUT
    if "day" in st or "question" in st or "doubt" in st:
        return max(Q_DTD, q_streak(k))
    return q_streak(k)


def _label(status, k):
    st = status.lower()
    if "suspen" in st:
        return "suspended"
    if "out" in st:
        return "out"
    if "day" in st or "question" in st or "doubt" in st:
        return "day-to-day"
    return f"missed last {k}" if k < 20 else "missed 20+ games"


def tonight(team, asof, inj=()):
    """(expected strength tonight minus full strength in points, [(name, label, points)] for players worth LISTED_MIN or
    more on their own, largest first). Points are before K_T and the cap."""
    V, rep = prepared(asof)
    R = roster(V, team, asof)
    if R.empty:
        return 0.0, []
    rs = _report_status(team, R, inj)
    k = _streaks(team, asof, R)
    q = np.array([_chance_out(rs.get(p, ("", ""))[0], k[p], _dated(rs.get(p), k[p], asof, p)) for p in R.index])
    total = float(_gap(R.mpg.values, R.val.values, rep, (1 - q)[None, :])[0])
    rows = []
    for j, p in enumerate(R.index):
        if q[j] <= 0:
            continue
        a = np.ones(len(R)); a[j] = 1 - q[j]
        pts = float(_gap(R.mpg.values, R.val.values, rep, a[None, :])[0])
        if -pts >= LISTED_MIN:
            rows.append((names().get(p, p), _label(rs.get(p, ("", ""))[0], k[p]), round(-pts, 1)))
    rows.sort(key=lambda r: -r[2])
    return total, rows


_DATED = {}


def _dated(rs_entry, k, asof, pid):
    """True when a listed-Out player with a long streak has a return date still ahead of `asof` (or season-ending news)
    in his report comment: he counts Q_OUT, not Q_OUT_LONG, until then. Same rule as the season sim's first game."""
    if not rs_entry or k < LONG_K or "out" not in rs_entry[0].lower():
        return False
    if asof not in _DATED:
        _DATED[asof] = (report_ledger(asof), _last_played(asof))
    ledger, lastp = _DATED[asof]
    ent = rs_entry[2]
    until = sure_out_until(ent, asof, lastp.get(pid), ledger)
    return until is not None and until > asof


def margin_effect(gap_home, gap_away):
    """Points added to the home margin: K_T x the teams' availability gap, capped at CAP points before K_T."""
    return K_T * float(np.clip(gap_home - gap_away, -CAP, CAP))


# ---------------------------------------------------------------- the season: long absences carried forward
def return_days(detail):
    """Days a report comment says a player is out for sure: 'season' for season-ending news, else the lower end of
    'N days / weeks / months' when the comment says out, miss, sidelined or re-evaluated, else None."""
    d = str(detail).lower()
    if re.search(r"(rest of|remainder of|miss|out for) the (\d{4}-\d{2} )?(regular )?season|season-ending|out for the season", d):
        return "season"
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "a": 1, "a couple of": 2, "several": 3, "few": 2, "a few": 2}
    m = re.search(r"(?:re-?evaluat\w*|out|miss|sidelined|shelved)[^.]*?(?:in|for|at least|approximately|another|roughly|about|"
                  r"around|an additional)?\s*(?:approximately |at least |roughly |about |another )?"
                  r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|a couple of|several|a few|a)"
                  r"(?:\s*(?:-to-|-|to)\s*\w+)?\s*(?:more |additional |further )?(day|week|month)s?", d)
    if not m:
        return None
    n = m.group(1); n = int(n) if n.isdigit() else words.get(n, 1)
    return n * {"day": 1, "week": 7, "month": 30}[m.group(2)]


# ---------------------------------------------------------------- when the news first appeared
_MONTHS = {m: k + 1 for k, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _ledger_key(e):
    """Team, name and comment: the feed had no player ids before Dec 10 2026, so the name is the stable key."""
    return (str(e.get("team", "")), name_key(e.get("name", "")), str(e.get("detail", "")))


def report_ledger(asof):
    """{(player id or name key, comment): first date that exact comment was on a saved report} from the reports the
    daily run commits (nba/data/injuries_<date>.json), dates on or before `asof` only."""
    out = {}
    for f in sorted((ROOT / "data").glob("injuries_*.json")):
        d = f.stem.split("_", 1)[1]
        if d > asof:
            continue
        try:
            rep = json.loads(f.read_text())
        except ValueError:
            continue
        for e in rep:
            out.setdefault(_ledger_key(e), d)
    return out


def comment_dates(detail, ref):
    """Dates written in a comment, resolved against `ref` (a date): 'Nov. 18' -> the latest Nov 18 within a year of
    ref; a weekday ('underwent surgery Tuesday') -> the latest such day on or before ref."""
    d = str(detail).lower(); out = []
    for m in re.finditer(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (\d{1,2})\b", d):
        mo, day = _MONTHS[m.group(1)], int(m.group(2))
        for y in (ref.year + 1, ref.year, ref.year - 1):
            try:
                x = dt.date(y, mo, day)
            except ValueError:
                continue
            if abs((x - ref).days) <= 200:
                out.append(x); break
    for k, w in enumerate(_WEEKDAYS):
        if re.search(rf"\b{w}\b", d):
            out.append(ref - dt.timedelta(days=(ref.weekday() - k) % 7))
    return out


def news_date(entry, asof, ledger=None):
    """The date a report entry's news first appeared: the earliest of the first saved report carrying the same comment
    for the same player, the date ESPN gives the entry (when the feed has one), and a date written in the comment
    before those ('surgery Nov. 18'). Never after `asof`, so an unchanged comment keeps the same return date day after
    day (Model Reviewer F1, Dec 12 2026)."""
    ledger = report_ledger(asof) if ledger is None else ledger
    first = dt.date.fromisoformat(min(ledger.get(_ledger_key(entry), asof), asof))
    cands = [first]
    since = str(entry.get("since") or "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        cands.append(dt.date.fromisoformat(since))
    cands += [x for x in comment_dates(entry.get("detail", ""), first) if x <= first]
    return min(x for x in cands if (first - x).days <= 200)


def sure_out_until(entry, asof, last_played=None, ledger=None):
    """Last date (exclusive, ISO) the report's comment keeps a listed-Out player out for sure, '9999' for season-ending
    news, or None: no time in the comment, not listed Out, or he has played since the news (a stale comment)."""
    st = str(entry.get("status", "")).lower()
    if not ("out" in st or "suspen" in st):
        return None
    days = return_days(entry.get("detail", ""))
    if days is None:
        return None
    nd = news_date(entry, asof, ledger)
    if last_played and last_played >= nd.isoformat():
        return None
    return "9999" if days == "season" else (nd + dt.timedelta(days=days)).isoformat()


def _last_played(asof):
    """{player id: date of his last game played before `asof`} (any team)."""
    b = M.PB
    ok = (~b.dnp.astype(bool)) & (pd.to_numeric(b.MIN, errors="coerce").fillna(0) > 0)
    d = b[ok].assign(date=b[ok].game_id.astype(str).map(dict(zip(M.GAMES.game_id.astype(str), M.GAMES.date_et))))
    d = d[d.date < asof]
    return d.groupby(d.player_id.astype(str)).date.max().to_dict()


def future(asof, inj, games):
    """{team: [points for its 1st, 2nd, ... remaining game in `games` order]} (before K_T and the cap). games: list of
    (date, home, away) in ESPN codes. A listed player is out for sure until the date his report comment gives (the
    whole season for season-ending news), and after that, like a player with no date, misses each next game with the
    streak chance q(k), q(k + 1), ... where k counts the games he has missed."""
    V, rep = prepared(asof)
    sched = {}
    for d, h, a in games:
        sched.setdefault(h, []).append(d); sched.setdefault(a, []).append(d)
    out = {}
    ledger, lastp = report_ledger(asof), _last_played(asof)
    for team, dates in sched.items():
        R = roster(V, team, asof)
        if R.empty:
            out[team] = np.zeros(len(dates)); continue
        rs = _report_status(team, R, inj)
        k0 = _streaks(team, asof, R)
        A = np.ones((len(dates), len(R)))
        for j, p in enumerate(R.index):
            st, det, ent = rs.get(p, ("", "", None))
            until = sure_out_until(ent, asof, lastp.get(p), ledger) if ent else None
            q_open = _chance_out(st, k0[p])                 # no return date ahead: Q_OUT_LONG after a long streak
            q_held = _chance_out(st, k0[p], dated=True)     # before the comment's return date: Out counts Q_OUT (C2)
            if max(q_open, q_held) <= 0:
                continue
            k = k0[p]; po = None
            for i, d in enumerate(dates):
                if until is not None and d < until:
                    po = q_held                            # the report's chance, held until the return date
                elif po is None:
                    po = q_open                            # tonight (or the first game, no date or the date passed)
                else:
                    po *= q_streak(k + i)                  # still out after k + i missed games
                A[i, j] = 1.0 - po
        out[team] = _gap(R.mpg.values, R.val.values, rep, A)
    return out
