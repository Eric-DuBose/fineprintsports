"""Before anything posts: do its basic facts match the league's own scoreboard, read fresh at that moment?

Eric, Dec 28 2026, after a goalie who wasn't starting and a page with all seven games' home and away swapped both went out:
"This stops today. Fix this from ever happening again." Every earlier check compared a graphic with the file it was drawn from,
so a wrong file passed. This one never reads our schedule or standings to decide what is true. It asks ESPN's public feed.

Checked, for NHL, NBA and NFL:
  Tonight pages     every game: who plays, home and away, start time, both records; the expected goalies (NHL)
  standings         every team's wins, losses and overtime losses
  previews          who plays, home and away, date, start time, records, goalies (NHL)
  recaps            who played, home and away, date, final score, and that the game is over
  every caption     "A at B" for two teams that meet that day must have B at home

What happens: a mismatch holds the post (social/held.py), the post watch shows why, and the check runs again 20 minutes later.
If ESPN can't be reached after four tries, nothing posts on that run and the next run tries again.
ESPN is independent of our NHL (NHL.com) and NFL (nflverse) data. Our NBA data is ESPN's too, so for the NBA this catches our
mistakes and stale files, not an ESPN error.

    python social/league_check.py --replay 2026-12-27 2026-12-28     reads back what we published on those days; posts nothing
"""
import csv, datetime as dt, json, pathlib, re, sys, time, unicodedata, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
ET = ZoneInfo("America/New_York")
PATHS = {"nhl": "hockey/nhl", "nba": "basketball/nba", "nfl": "football/nfl"}
BOARD = "https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates={ymd}&limit=100"
TABLE = "https://site.api.espn.com/apis/v2/sports/{p}/standings"
SAME = {"nhl": {"NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK", "UTAH": "UTA", "MON": "MTL"},
        "nba": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
        "nfl": {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}}
_SEEN = {}


class Unreachable(Exception):
    """The league feed did not answer, so nothing could be checked."""


def get(url, tries=4):
    if url not in _SEEN:
        for i in range(tries):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fineprint-stats)"}), timeout=20) as r:
                    _SEEN[url] = json.load(r); break
            except Exception as e:  # noqa: BLE001
                if i == tries - 1: raise Unreachable(f"ESPN did not answer ({type(e).__name__}: {str(e)[:80]})")
                time.sleep(3 * (i + 1))
    return _SEEN[url]


def key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", "", s.replace("-", " ")).split())


def code(sport, ab):
    return SAME[sport].get(str(ab).upper(), str(ab).upper())


def record(s):
    """The W-L(-OTL or -T) at the start of a string as numbers, a closing zero dropped (an NFL 10-4 is ESPN's 10-4)."""
    m = re.match(r"\s*(\d+)-(\d+)(?:-(\d+))?", str(s or ""))
    n = [int(x) for x in m.groups() if x is not None] if m else []
    return tuple(n[:2] if len(n) == 3 and n[2] == 0 else n)


def parse_board(sport, raw):
    """[{away, home, start (ET), done, live, score {team: n}, record {team: "W-L"}, names {team: [..]}, goalie {team: (name, confirmed)}}]"""
    out = []
    for ev in raw.get("events", []) or []:
        c = (ev.get("competitions") or [{}])[0]; side = {x.get("homeAway"): x for x in c.get("competitors", [])}
        st = ((c.get("status") or ev.get("status") or {}).get("type") or {})
        if set(side) != {"home", "away"} or st.get("name") in ("STATUS_POSTPONED", "STATUS_CANCELED"): continue
        t = {k: code(sport, v["team"].get("abbreviation", "")) for k, v in side.items()}
        g = dict(id=str(ev.get("id")), away=t["away"], home=t["home"], done=bool(st.get("completed")), live=st.get("state") == "in",
                 start=dt.datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ET), neutral=bool(c.get("neutralSite")),
                 tbd=c.get("timeValid") is False, score={}, record={}, names={}, goalie={})
        for k, v in side.items():
            tm = v["team"]; a = t[k]
            if str(v.get("score", "")).isdigit(): g["score"][a] = int(v["score"])
            r = next((r.get("summary") for r in v.get("records") or [] if r.get("type") == "total" or r.get("name") == "overall"), None)
            if r: g["record"][a] = r
            g["names"][a] = [key(n) for n in (tm.get("displayName"), tm.get("location"), tm.get("name"), tm.get("shortDisplayName")) if n]
            for p in v.get("probables") or []:
                if "goal" in key(p.get("name")) and (p.get("athlete") or {}).get("displayName"):
                    g["goalie"][a] = (p["athlete"]["displayName"], key((p.get("status") or {}).get("type") or "") == "confirmed")
        out.append(g)
    return out


def board(sport, day):
    """That ET day's games. ESPN files a late game under the ET date, the same as we do."""
    return parse_board(sport, get(BOARD.format(p=PATHS[sport], ymd=str(day).replace("-", ""))))


def parse_table(sport, raw):
    """{team: (w, l[, otl or t])} from ESPN's standings."""
    out = {}
    def walk(n):
        for e in (n.get("standings") or {}).get("entries", []) or []:
            st = {}
            for s in e.get("stats", []):
                for k in (s.get("name"), s.get("type")):
                    if k: st.setdefault(k.lower(), s)
            v = lambda *ks: next((int(st[k]["value"]) for k in ks if k in st and st[k].get("value") is not None), None)
            w, l, o = v("wins"), v("losses"), v("otlosses", "overtimelosses", "ties") if sport != "nba" else None
            if w is not None and l is not None: out[code(sport, e["team"].get("abbreviation", ""))] = record(f"{w}-{l}" + (f"-{o}" if o is not None else ""))
        for c in n.get("children", []) or []: walk(c)
    walk(raw)
    return out


# ---------- the comparisons (no network: tests feed them documented shapes) ----------
def matchup(a, h, games, what=""):
    """(the league's game or None, [what is wrong])"""
    for g in games:
        if (g["away"], g["home"]) == (a, h): return g, []
        if (g["home"], g["away"]) == (a, h): return g, [f"{what}{a} at {h} is backwards: the league has {g['away']} at {g['home']}"]
    return None, [f"{what}{a} at {h} is not on the league schedule that day"]


def clock(s):
    """("7:30", "P" or "A" or "" when the page doesn't say)"""
    m = re.search(r"\b(\d{1,2}):(\d\d)\s*([AaPp])?", str(s or ""))
    return (f"{int(m[1])}:{m[2]}", (m[3] or "").upper()) if m else None


def pregame(g, time=None, records=None, goalies=None, moved=False):
    """A game not played yet: start time, records going in, expected goalies. `moved`: it already started, so records may include it."""
    out, tag = [], f"{g['away']} at {g['home']}: "
    c = clock(time)
    if c and not g["tbd"] and (c[0] != g["start"].strftime("%-I:%M") or (c[1] or "P") != g["start"].strftime("%p")[0]):   # our pages print PM unless they say AM
        out.append(f"{tag}we say {c[0]}{' ' + c[1] + 'M' if c[1] else ''}, the league says {g['start']:%-I:%M %p} ET")
    for t, r in (records or {}).items():
        real = g["record"].get(t)
        if real and record(r) and not (moved or g["done"]) and record(r) != record(real): out.append(f"{tag}we have {t} at {re.match(r'[0-9-]+', str(r).strip())[0]}, the league has {real}")
    for t, name in (goalies or {}).items():
        real = g["goalie"].get(t)
        if not name and real and not (moved or g["done"]):
            out.append(f"{tag}we name no goalie for {t}, the published starter is {real[0]}{' (confirmed)' if real[1] else ''}")
        elif name and real and key(name).split()[-1] != key(real[0]).split()[-1]:
            out.append(f"{tag}we have {name} in goal for {t}, the published starter is {real[0]}{' (confirmed)' if real[1] else ''}")
    return out


def tonight(games, real):
    """games: the page's own list, saved by tonight_page.py (away/home blocks with abbr and subs, time, box rows)."""
    out = []
    for g in games:
        a, h = g["away"]["abbr"], g["home"]["abbr"]
        r, bad = matchup(a, h, real); out += bad
        if r and not bad:
            rows = (g.get("box") or {}).get("rows") or []
            gl = {t: None if row[0] == "Not announced" else row[0] for t, row in zip((a, h), rows)} if len(rows) == 2 else {}
            out += pregame(r, g["time"], {t["abbr"]: t["subs"] for t in (g["away"], g["home"])}, gl)
    ours = {frozenset((g["away"]["abbr"], g["home"]["abbr"])) for g in games}
    return out + [f"{r['away']} at {r['home']} is on the league schedule but not on our page" for r in real if frozenset((r["away"], r["home"])) not in ours]


def final(a, h, score, games):
    g, out = matchup(a, h, games) if a and h else (next((g for g in games if set(score) == {g["away"], g["home"]}), None), [])
    if g is None: return out or [f"{' and '.join(score)} did not play each other that day"]
    if not g["done"]: return out + [f"{g['away']} at {g['home']} is not final in the league feed yet"]
    return out + [f"{t} scored {g['score'][t]}, we say {n}" for t, n in score.items() if t in g["score"] and g["score"][t] != int(n)]


def standings(ours, real):
    """ours: {team: "W-L-OTL"}"""
    if len(real) < 30: raise Unreachable(f"ESPN's standings came back with {len(real)} teams")
    miss = [f"{t} is not in the league standings" for t in ours if t not in real]
    return miss + [f"{t} is {'-'.join(map(str, record(r)))} on ours, {'-'.join(map(str, real[t]))} in the league standings" for t, r in ours.items() if t in real and record(r) != real[t]]


COUNT = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split())}
SENT = re.compile(r"(?<=[.!?;])(?<!\bSt\.)\s+|\n+")      # "St. Louis" is one name
RUN = re.compile(r"\b(?:(?:has|have|had) )?won (?:(?:its|their) (?:last|past) )?(\d+|" + "|".join(COUNT) + r")(?: games)? (?:straight|in a row)\b", re.I)


def parse_streaks(sport, raw):
    """{team: (wins in a row, [names])}, 0 when the last game was not a win."""
    out = {}
    def walk(n):
        for e in (n.get("standings") or {}).get("entries", []) or []:
            s = next((s for s in e.get("stats", []) if str(s.get("name")).lower() == "streak" or str(s.get("type")).lower() == "streak"), None)
            m = re.match(r"([WLTO]+)\s*(\d+)", str((s or {}).get("displayValue") or "")); t = e["team"]
            if m: out[code(sport, t.get("abbreviation", ""))] = (int(m[2]) if m[1] == "W" else 0, [key(x) for x in (t.get("displayName"), t.get("location"), t.get("name"), t.get("shortDisplayName")) if x])
        for c in n.get("children", []) or []: walk(c)
    walk(raw)
    return out


# words that make the next team somebody's opponent, not the team the sentence is about; social/day_check.py reads records and streaks with the same list
FOE = (r"\b(?:beat|beats|beating|beaten|topped|topping|tops|edged|edging|defeated|defeating|downed|downing|stunned|stunning|blanked|blanking|routed|routing|crushed|outlasted|"
       r"outscored|held off|shut out|in|at|against|over|past|visits?|visiting|hosts?|hosting|faces?|facing|meets?|meeting|passed|passing|behind|ahead of|with|than|instead of|"
       r"in place of|to|from|by|vs|versus|plays|playing|leads?|trails?) (?:the |a |an )?$")


def about(lead, streaks):
    """[teams] the words after `lead` could be about, best reading only. "Washington beat the Islanders 4-2 and" is about Washington
    (Dec 31 2026: the last team named got the streak, and a true standings post was held)."""
    got = {}      # where a name starts: the longest name there
    for t, (_, names) in streaks.items():
        for x in names:
            for m in re.finditer(rf"(?<= ){re.escape(x)}(?= )", lead):
                if len(x) > len(got.get(m.start(), ("", ""))[1]): got[m.start()] = (t, x)
    seen, end = [], -1      # [team, start, end, is an opponent]
    for i, (t, x) in sorted(got.items()):
        if i < end: continue      # "rangers" inside "new york rangers"
        end = i + len(x); foe = bool(re.search(FOE, lead[:i]))
        if seen and not foe and seen[-1][3] and re.fullmatch(r" and (?:the )?", lead[seen[-1][2]:i]) and lead[end:].strip(): foe = True      # "beat Boston and Buffalo and has won"
        seen.append([t, i, end, foe])
    if not seen: return []
    t, i, end, foe = seen[-1]; tail = lead[end:].strip()
    if re.fullmatch(r"(?:\w+ ){0,2}(?:who|which|that)(?: \w+){0,3}", tail): return [t]      # "hosts Montreal, which has won 4 straight"
    if re.search(r"\b(?:they|it)$", tail) and len({x[0] for x in seen}) > 1: return list(dict.fromkeys(x[0] for x in seen))      # either one: held only when it fits neither
    own = [x for x in seen if not x[3]]
    if not own: return [t]
    return [own[-1][0]]


def runs(texts, streaks, skip=()):
    """"San Jose has won 5 straight" when it is 6 (Dec 28 2026). about() says which team the words belong to.
    skip: teams already playing or done today, whose streak in the league table may have moved on."""
    out = []
    for s in {s for t in texts for s in SENT.split(re.sub(r"<[^>]+>", "", t or ""))}:
        for m in RUN.finditer(s):
            n = int(m[1]) if m[1].isdigit() else COUNT[m[1].lower()]
            ts = about(" " + key(s[:m.start()]) + " ", streaks)
            if ts and not any(t in skip or streaks[t][0] == n for t in ts): out.append(f"the words say {ts[0]} won {n} straight; the league has {streaks[ts[0]][0]}")
    return out


def said(texts, games):
    """"Florida at Nashville" in any words we publish: when those two meet that day, the second one must be at home."""
    out = []; words = [" " + key(re.sub(r"<[^>]+>|[.!?;:\n]", " | ", re.sub(r"\(\d+-\d+(?:-\d+)?\)", " ", t or "")).replace("|", " zz ")) + " " for t in texts]
    for g in games:
        if g["neutral"]: continue
        for x in g["names"].get(g["home"], []):
            for y in g["names"].get(g["away"], []):
                if any(re.search(rf"\b{re.escape(x)} (?:at|visits?|travels? to) (?:the )?{re.escape(y)}\b", w) for w in words):
                    out.append(f"the words say {x.title()} at {y.title()}; the league has {g['away']} at {g['home']}")
                    break
                if any(re.search(rf"\b{re.escape(y)} (?:hosts?|is hosting|are hosting|welcomes?) (?:the )?{re.escape(x)}\b", w) for w in words):
                    out.append(f"the words say {y.title()} hosts {x.title()}; the league has {g['away']} at {g['home']}")
                    break
            else: continue
            break
    return out


# ---------- what one post claims ----------
def load(p):
    p = ROOT / p
    return json.loads(p.read_text()) if p.exists() else None


def table_rows(p, cols):
    p = ROOT / p
    return {r["team"]: "-".join(r[c] for c in cols) for r in csv.DictReader(open(p))} if p.exists() else None


def problems(kind, date, stem, cap, texts=()):
    """Everything about this post that disagrees with the league. Raises Unreachable when the league can't be asked."""
    cap, F = cap or {}, (cap or {}).get("facts") or {}
    sport = "nba" if kind.startswith("nba") else "nfl" if kind.startswith("nfl") else "nhl"
    if kind in ("tonight", "nba-tonight"):
        d = load(f"{'nba/data' if sport == 'nba' else 'data'}/tonight/{sport}_{date}.json")
        real = board(sport, date)
        if d is None: return [f"no saved game list for {date}, so the page could not be checked"]
        return tonight(d["games"], real) + said(texts, real)
    if kind in ("standings", "nba-standings"):
        y = dt.date.fromisoformat(date) - dt.timedelta(days=1)
        ours = table_rows(f"data/standings_{y}.csv", ("w", "l", "otl")) if sport == "nhl" else table_rows(f"nba/data/standings_{y}.csv", ("w", "l"))
        if ours is None: return [f"no standings file for {y}, so the page could not be checked"]
        busy = {t for g in board(sport, date) if g["done"] or g["live"] for t in (g["away"], g["home"])}   # their games today are already in the league's table
        return standings({t: r for t, r in ours.items() if t not in busy}, parse_table(sport, get(TABLE.format(p=PATHS[sport]))))
    if kind == "nhl-recap":
        day = F.get("date") or date; real = board("nhl", day)
        m = re.findall(r"(.+?) (\d+)(?:, | \(|$)", str(F.get("final", "")))
        side = {key(F.get(k)): k for k in ("away", "home")}
        if len(m) != 2: return ["no final score in the recap's facts, so it could not be checked"]
        sc = {}
        for nm, n in m:
            t = next((t for g in real for t, ns in g["names"].items() if key(nm) in ns), None)
            if t is None: return [f"{nm} did not play on {day}"]
            sc[t] = n
        a, h = list(sc)   # facts "final" is written away team first
        return final(a, h, sc, real) + said(texts, real)
    if kind == "nba-recap":
        sc = {code("nba", t): n for t, n in (F.get("score") or {}).items()}; real = board("nba", F.get("date") or date)
        return (final(None, None, sc, real) if sc else ["no final score in the recap's facts, so it could not be checked"]) + said(texts, real)
    if kind in ("nfl-recap", "nfl-preview") and not re.search(r"\d{4}_\d+_[A-Z]{2,3}_[A-Z]{2,3}", str(F.get("game_id") or cap.get("game_id") or stem)):
        kind = "nfl-card"   # the Scorecard and other cards that are not about one game
    if kind in ("nfl-recap", "nfl-preview"):
        gid = re.search(r"\d{4}_\d+_([A-Z]{2,3})_([A-Z]{2,3})", str(F.get("game_id") or cap.get("game_id") or stem)); a, h = gid[1], gid[2]
        real = board("nfl", date)
        L = cap.get("league") or {}
        if kind == "nfl-recap": return final(a, h, {t: n for t, n in (F.get("score") or {}).items()}, real) + block("nfl", L, real, after=True) + said(texts, real)
        g, bad = matchup(a, h, real)
        return bad + (pregame(g, F.get("clock"), F.get("rec")) + ([] if g["live"] or g["done"] else block("nfl", L, real)) if g and not bad else []) + said(texts, real)
    if kind == "nhl-preview":
        real = board("nhl", date); g, bad = matchup(F["away"], F["home"], real)
        T = F.get("teams") or {}
        return bad + (pregame(g, (F.get("listing") or {}).get("time"), {t: T[t].get("record") for t in T}, {t: x["name"] for t, x in (F.get("goalies") or {}).items() if x},
                              moved=g["live"]) if g and not bad else []) + said(texts, real)
    if kind == "preview-words":   # replay only: a posted NHL preview keeps its words and matchup, not its facts file
        real = board("nhl", date); ah = re.split(r"\s*@\s*|\s+at\s+", str(cap.get("game")))
        return (matchup(ah[0], ah[1], real)[1] if len(ah) == 2 else []) + said(texts, real)
    if sport == "nfl":            # weekly graphics and cards: whatever the caption file's "league" block states, plus the words
        real = [g for d in range(-1, 7) for g in board("nfl", dt.date.fromisoformat(date) + dt.timedelta(days=d))]
        return block("nfl", cap.get("league") or {}, real) + said(texts, real)
    L = cap.get("league") or {}   # one-off posts: their words, and a "league" block when the file has one
    return (block(L.get("sport", "nfl"), L, board(L.get("sport", "nfl"), date)) if L else []) + any_sport(texts, date)


def parse_extra(sport, raw):
    """{team: {"seed": n, "streak": "W2"}} from ESPN's standings, for whatever it lists."""
    out = {}
    def walk(n):
        for e in (n.get("standings") or {}).get("entries", []) or []:
            d = {}
            for s in e.get("stats", []):
                nm = str(s.get("name") or s.get("type") or "").lower()
                if nm == "playoffseed" and s.get("value") is not None: d["seed"] = int(s["value"])
                if nm == "streak" and s.get("displayValue"): d["streak"] = str(s["displayValue"]).upper().replace(" ", "")
            out[code(sport, e["team"].get("abbreviation", ""))] = d
        for c in n.get("children", []) or []: walk(c)
    walk(raw)
    return out


def block(sport, L, real, after=False):
    """A caption file's "league" block, each key it carries against the league: rows {team: "W-L-T"}, seeds {team: n},
    streaks {team: "W2"}, slate [[away, home, "YYYY-MM-DD", "8:15 PM"]] (date and time optional),
    finals [[away, pts, home, pts, "YYYY-MM-DD"]]. real: the league's games for the days around the post.
    after: a recap, whose records and streaks count the game just played; the league's table may be one game behind for a few minutes."""
    if not L: return []
    out, table = [], None
    if L.get("rows") or L.get("seeds") or L.get("streaks"): table = get(TABLE.format(p=PATHS[sport]))
    if L.get("rows"):
        tb = parse_table(sport, table)
        rows = {t: r for t, r in L["rows"].items() if not (after and t in tb and sum(tb[t]) == sum(record(r)) - 1)}
        out += standings(rows, tb)
    ex = parse_extra(sport, table) if table else {}
    busy = {t for g in real if g["live"] for t in (g["away"], g["home"])}
    for t, n in (L.get("seeds") or {}).items():
        r = ex.get(t, {}).get("seed")
        if r is not None and t not in busy and int(n) != r: out.append(f"{t} is seed {n} on ours, {r} in the league standings")
    for t, s in (L.get("streaks") or {}).items():
        r = ex.get(t, {}).get("streak")
        if r and t not in busy and not after and str(s).upper().replace(" ", "") != r: out.append(f"{t}'s streak is {s} on ours, {r} in the league standings")
    for x in L.get("slate") or []:
        day = x[2] if len(x) > 2 and x[2] else None
        games = board(sport, day) if day else real
        g, bad = matchup(x[0], x[1], games); out += [b + (f" ({day})" if day else "") for b in bad]
        if g and not bad and len(x) > 3: out += pregame(g, x[3])
    for a, sa, h, sh, *day in L.get("finals") or []:
        out += final(a, h, {a: sa, h: sh}, board(sport, day[0]) if day else real)
    return out


def any_sport(texts, date):
    day = date or str(dt.datetime.now(ET).date())
    return [x for s in PATHS for x in said(texts, board(s, day))]


def streak_words(kind, day, texts):
    """Only for posts about games still to come: after a game the league table can lag our recap."""
    if kind.endswith("-recap") or kind in ("promo", "nhl-special") or not any(RUN.search(t or "") for t in texts): return []
    sport = "nba" if kind.startswith("nba") else "nfl" if kind.startswith("nfl") else "nhl"
    skip = {t for g in board(sport, day) if g["live"] or g["done"] for t in (g["away"], g["home"])}
    return runs(texts, parse_streaks(sport, get(TABLE.format(p=PATHS[sport]))), skip)


def words(kind, day, cap, texts):
    """Only the words (free, no files): used again on the final caption, after the Copy Editor may have rewritten it."""
    sport = "nba" if kind.startswith("nba") else "nfl" if kind.startswith("nfl") else "nhl"
    day = ((cap or {}).get("facts") or {}).get("date") or day if kind.endswith("-recap") else day
    if kind in ("promo", "post", "nhl-special"): games = [g for s in PATHS for g in board(s, day)]
    elif sport == "nfl" and kind not in ("nfl-recap", "nfl-preview"): games = [g for d in range(-1, 7) for g in board("nfl", dt.date.fromisoformat(day) + dt.timedelta(days=d))]
    else: games = board(sport, day)
    return said(texts, games) + streak_words(kind, day, texts)


def stop(label, png, bad, why="HELD, nothing posted"):
    import held
    held.hold(label, png, [f"league check: {b}" for b in bad], again=20)
    sys.exit(f"[league-check] {label}: {why}: {'; '.join(bad)}")


def page_words(kind, day):
    """Every line printed on a Tonight page (callouts, notes, stake lines), from the game list the page saved: read like the caption."""
    if kind not in ("tonight", "nba-tonight"): return []
    d = load(f"{'nba/data' if kind.startswith('nba') else 'data'}/tonight/{'nba' if kind.startswith('nba') else 'nhl'}_{day}.json") or {}
    out = []
    def walk(x):
        if isinstance(x, str) and " " in x: out.append(x)
        elif isinstance(x, dict): [walk(v) for v in x.values()]
        elif isinstance(x, list): [walk(v) for v in x]
    walk(d.get("games"))
    return out


def gate(kind, date, label, png, cap, texts):
    """Called by social/post.py before every post. Returns when the post is clear; exits when it must wait.
    A hand release (social/held.py) lets through only the exact findings it was given for; anything new is held again.
    A check that breaks holds the post too: an unchecked post never goes out."""
    import held, signoff
    day = date or str(dt.datetime.now(ET).date())
    try:
        texts = list(texts) + page_words(kind, day)
        bad = problems(kind, day, label, cap, texts) + streak_words(kind, day, texts)
    except Unreachable as e:
        sys.exit(f"[league-check] {label}: {e}. Nothing posted; the next run tries again.")
    except Exception as e:  # noqa: BLE001
        bad = [f"the check itself broke ({type(e).__name__}: {str(e)[:120]}), so this post was not checked"]
    if bad and all("is not final in the league feed yet" in b for b in bad):   # the league's feed is a minute behind ours: wait, no hold, no alarm
        sys.exit(f"[league-check] {label}: {'; '.join(bad)}. Nothing posted; the next run tries again.")
    if bad:
        r = held.record(label, png) or {}
        if r.get("release") and sorted(r.get("problems") or []) == sorted(f"league check: {b}" for b in bad):
            print(f"[league-check] {label}: released by hand with these findings: {'; '.join(bad)}")
            signoff.review(label, "league check", "released by hand", "; ".join(bad)); return
        stop(label, png, bad)
    held.clear(label, league=True)
    signoff.review(label, "league check", "pass", f"{kind} against ESPN's feed")
    print(f"[league-check] {label}: matches the league feed")


# ---------- reading back what is already out ----------
def published(day):
    """(kind, date, label, cap, texts) for everything we recorded as posted for that day."""
    P = ROOT / "graphics/posted"
    t = lambda c: [c.get(k) for k in ("text", "text_bsky", "alt", "headline")]
    caps = load(f"graphics/captions/{day}.json") or {}; nba = load(f"graphics/nba/captions/{day}.json") or {}
    for k in ("standings", "tonight"):
        if (P / f"{day}-{k}.json").exists(): yield k, day, f"{day}-{k}", caps.get(k, {}), t(caps.get(k, {}))
    for k in ("nba-standings", "nba-tonight"):
        if (P / f"{day}-{k}.json").exists(): yield k, day, f"{day}-{k}", nba.get(k, {}), t(nba.get(k, {}))
    for f in sorted((ROOT / f"graphics/nhl/recaps/{day}").glob("[0-9]*.json")): yield "nhl-recap", day, f"nhl-game-{f.stem}", (c := json.loads(f.read_text())), t(c)
    for f in sorted((ROOT / f"graphics/nba/{day}").glob("[0-9]*.json")): yield "nba-recap", day, f"nba-{f.stem}", (c := json.loads(f.read_text())), t(c)
    for f in sorted((ROOT / f"graphics/nfl/{day}").glob("20*.json")):
        if (P / f"nfl-{f.stem}.json").exists(): yield ("nfl-preview" if f.stem.endswith("_preview") else "nfl-recap"), day, f"nfl-{f.stem}", (c := json.loads(f.read_text())), t(c)
    for k in ("nfl-standings", "nfl-schedule", "nfl-odds", "nfl-clinch"):
        c = load(f"graphics/nfl/weekly/nfl_{k.split('-')[1]}_{day}.json")
        if c and (P / f"{day}-{k}.json").exists(): yield k, day, f"{day}-{k}", c, t(c)
    for f in sorted((ROOT / "graphics/nfl/games").glob("*_preview.json")):
        c = json.loads(f.read_text())
        if str(c.get("date"))[:10] == day and (P / f"nfl-{f.stem}.json").exists(): yield "nfl-preview", day, f"nfl-{f.stem}", c, t(c)
    for f in sorted((ROOT / f"graphics/nhl/previews/{day}").glob("[0-9]*.json")):
        c = json.loads(f.read_text()); yield "preview-words", day, f"nhl-preview-{f.stem}", c, [c.get("game")] + [p.get("text") for p in c.get("posts") or [] if isinstance(p, dict)]
    for f in sorted((ROOT / "graphics/scheduled").glob("*.json")) + sorted((ROOT / "graphics/promo").glob("*.json")):
        c = json.loads(f.read_text())
        if str(c.get("at") or c.get("date"))[:10] == day: yield "promo", day, f.stem, c, t(c)


def replay(days):
    n = 0
    for day in days:
        for kind, d, label, cap, texts in published(day):
            if kind.endswith("standings") and day < str(dt.datetime.now(ET).date()):
                print(f"skip  {day} {kind:13} {label}: the league's table is today's, an earlier day can't be read back"); continue
            try: bad = problems(kind, d, label, cap, texts)
            except Unreachable as e: bad = [f"COULD NOT CHECK: {e}"]
            except Exception as e: bad = [f"CHECK BROKE: {type(e).__name__}: {e}"]  # noqa: BLE001
            print(f"{'WRONG' if bad else 'ok   '} {day} {kind:13} {label}" + "".join(f"\n        {b}" for b in bad[:12])); n += bool(bad)
    print(f"{n} posts disagree with the league")
    for sp in PATHS:   # what the league's table carries, so a renamed field shows up here and not as a missed check
        try: ex = parse_extra(sp, get(TABLE.format(p=PATHS[sp]))); tb = parse_table(sp, get(TABLE.format(p=PATHS[sp])))
        except Unreachable as e: print(f"table {sp}: {e}"); continue
        print(f"table {sp}: {len(tb)} records, {sum('seed' in v for v in ex.values())} seeds, {sum('streak' in v for v in ex.values())} streaks; e.g. {dict(list(ex.items())[:2])}")


if __name__ == "__main__":
    replay(sys.argv[2:] if sys.argv[1:2] == ["--replay"] else [str(dt.datetime.now(ET).date())])
