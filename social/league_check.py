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
    m = re.search(r"\b(\d{1,2}):(\d\d)\b", str(s or ""))
    return f"{int(m[1])}:{m[2]}" if m else None


def pregame(g, time=None, records=None, goalies=None, moved=False):
    """A game not played yet: start time, records going in, expected goalies. `moved`: it already started, so records may include it."""
    out, tag = [], f"{g['away']} at {g['home']}: "
    if clock(time) and not g["tbd"] and clock(time) != g["start"].strftime("%-I:%M"):
        out.append(f"{tag}we say {clock(time)}, the league says {g['start']:%-I:%M} ET")
    for t, r in (records or {}).items():
        real = g["record"].get(t)
        if real and record(r) and not (moved or g["done"]) and record(r) != record(real): out.append(f"{tag}we have {t} at {re.match(r'[0-9-]+', str(r).strip())[0]}, the league has {real}")
    for t, name in (goalies or {}).items():
        real = g["goalie"].get(t)
        if name and real and key(name).split()[-1] != key(real[0]).split()[-1]:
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
            gl = {t: row[0] for t, row in zip((a, h), rows) if row[0] != "Not announced"} if len(rows) == 2 else {}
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
SENT = re.compile(r"(?<=[.!?;])\s+|\n+")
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


def runs(texts, streaks, skip=()):
    """"San Jose has won 5 straight" when it is 6 (Dec 28 2026). The team is the last one named before the words in that sentence.
    skip: teams already playing or done today, whose streak in the league table may have moved on."""
    out = []
    for s in {s for t in texts for s in SENT.split(re.sub(r"<[^>]+>", "", t or ""))}:
        for m in RUN.finditer(s):
            n = int(m[1]) if m[1].isdigit() else COUNT[m[1].lower()]; lead = " " + key(s[:m.start()]) + " "
            at = [(lead.rfind(f" {x} "), len(x), t) for t, (_, names) in streaks.items() for x in names if f" {x} " in lead]
            if not at: continue
            t = max(at)[2]
            if t not in skip and streaks[t][0] != n: out.append(f"the words say {t} won {n} straight; the league has {streaks[t][0]}")
    return out


def said(texts, games):
    """"Florida at Nashville" in any words we publish: when those two meet that day, the second one must be at home."""
    out = []; words = [" " + key(re.sub(r"<[^>]+>|[.!?;:\n]", " | ", t or "").replace("|", " zz ")) + " " for t in texts]
    for g in games:
        if g["neutral"]: continue
        for x in g["names"].get(g["home"], []):
            for y in g["names"].get(g["away"], []):
                if any(re.search(rf"\b{re.escape(x)} (?:at|visits?|travels? to) (?:the )?{re.escape(y)}\b", w) for w in words):
                    out.append(f"the words say {x.title()} at {y.title()}; the league has {g['away']} at {g['home']}")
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
        if any(g["done"] or g["live"] for g in board(sport, date)): return []   # today's games are already in the league's table
        return standings(ours, parse_table(sport, get(TABLE.format(p=PATHS[sport]))))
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
    if kind in ("nfl-recap", "nfl-preview"):
        gid = str(F.get("game_id") or cap.get("game_id") or stem.removeprefix("nfl-").removesuffix("_preview")); _, _, a, h = gid.split("_")[:4]
        real = board("nfl", date)
        if kind == "nfl-recap": return final(a, h, {t: n for t, n in (F.get("score") or {}).items()}, real) + said(texts, real)
        g, bad = matchup(a, h, real)
        return bad + (pregame(g, F.get("clock"), F.get("rec")) if g and not bad else []) + said(texts, real)
    if kind == "nhl-preview":
        real = board("nhl", date); g, bad = matchup(F["away"], F["home"], real)
        T = F.get("teams") or {}
        return bad + (pregame(g, (F.get("listing") or {}).get("time"), {t: T[t].get("record") for t in T}, {t: x["name"] for t, x in (F.get("goalies") or {}).items() if x},
                              moved=g["live"]) if g and not bad else []) + said(texts, real)
    if kind in ("nfl-schedule", "nfl-standings", "nfl-odds", "nfl-clinch"):
        out, L = [], cap.get("league") or {}
        if L.get("rows"): out = standings(L["rows"], parse_table("nfl", get(TABLE.format(p=PATHS["nfl"]))))
        real = [g for d in range(-1, 7) for g in board("nfl", dt.date.fromisoformat(date) + dt.timedelta(days=d))]
        return out + (sum((matchup(x[0], x[1], real)[1] for x in L.get("slate") or []), [])) + said(texts, real)
    if kind == "preview-words":   # replay only: a posted NHL preview keeps its words and matchup, not its facts file
        real = board("nhl", date); return matchup(*cap["game"].split("@"), real)[1] + said(texts, real)
    return any_sport(texts, date)   # one-off posts carry no fixed facts: their words are still checked


def any_sport(texts, date):
    day = date or str(dt.datetime.now(ET).date())
    return [x for s in PATHS for x in said(texts, board(s, day))]


def streak_words(kind, day, texts):
    """Only for posts about games still to come: after a game the league table can lag our recap."""
    if kind.endswith("-recap") or kind in ("promo", "nhl-special") or not any(RUN.search(t or "") for t in texts): return []
    sport = "nba" if kind.startswith("nba") else "nfl" if kind.startswith("nfl") else "nhl"
    skip = {t for g in board(sport, day) if g["live"] or g["done"] for t in (g["away"], g["home"])}
    return runs(texts, parse_streaks(sport, get(TABLE.format(p=PATHS[sport]))), skip)


def gate(kind, date, label, png, cap, texts):
    """Called by social/post.py before every post. Returns when the post is clear; exits when it must wait."""
    import held
    if held.released(label, png):
        print(f"[league-check] {label}: released by hand, not checked"); return
    day = date or str(dt.datetime.now(ET).date())
    try:
        bad = problems(kind, day, label, cap, texts) + streak_words(kind, day, texts)
    except Unreachable as e:
        sys.exit(f"[league-check] {label}: {e}. Nothing posted; the next run tries again.")
    if bad:
        held.hold(label, png, [f"league check: {b}" for b in bad], again=20)
        sys.exit(f"[league-check] {label}: HELD, nothing posted: {'; '.join(bad)}")
    held.clear(label, league=True)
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
    for f in sorted((ROOT / f"graphics/nfl/{day}").glob("20*.json")): yield "nfl-recap", day, f"nfl-{f.stem}", (c := json.loads(f.read_text())), t(c)
    for f in sorted((ROOT / f"graphics/nhl/previews/{day}").glob("[0-9]*.json")):
        c = json.loads(f.read_text()); yield "preview-words", day, f"nhl-preview-{f.stem}", c, [c.get("game")] + [p.get("text") for p in c.get("posts") or [] if isinstance(p, dict)]
    for f in sorted((ROOT / "graphics/scheduled").glob("*.json")) + sorted((ROOT / "graphics/promo").glob("*.json")):
        c = json.loads(f.read_text())
        if str(c.get("at") or c.get("date"))[:10] == day: yield "promo", day, f.stem, c, t(c)


def replay(days):
    n = 0
    for day in days:
        for kind, d, label, cap, texts in published(day):
            try: bad = problems(kind, d, label, cap, texts)
            except Unreachable as e: bad = [f"COULD NOT CHECK: {e}"]
            except Exception as e: bad = [f"CHECK BROKE: {type(e).__name__}: {e}"]  # noqa: BLE001
            print(f"{'WRONG' if bad else 'ok   '} {day} {kind:13} {label}" + "".join(f"\n        {b}" for b in bad[:12])); n += bool(bad)
    print(f"{n} posts disagree with the league")


if __name__ == "__main__":
    replay(sys.argv[2:] if sys.argv[1:2] == ["--replay"] else [str(dt.datetime.now(ET).date())])
