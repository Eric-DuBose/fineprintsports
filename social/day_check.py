"""Standings and Tonight captions, NHL and NBA: every number, place, streak and result is worked out again from the day's own tables. Plain code,
no paid calls (Eric, Dec 29 2026).

    lock(text, day, plain) -> (text with every unconfirmed sentence cut, [what was cut])
    python social/day_check.py nhl 2026-12-28      what the captions saved for that day would go out as

The tables are the ones the graphic is drawn from; social/league_check.py compares them with the league's own feed before each post. Works like
claim_check.py: names become tags, each kind of claim in RULES crosses out what it has read, and a sentence with anything else left standing is
cut. When too little is left, the automatic sentence saved with the caption takes its place, checked the same way.
"""
import csv, datetime as dt, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / "social"): sys.path.append(str(p))
from league_check import FOE  # noqa: E402
WORDS = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12)
N = r"(\d+|" + "|".join(WORDS) + r")"
T = r"⟨(\w+)⟩"
TS = r"((?:the )?⟨\w+⟩(?:(?:, | and |, and )(?:the )?⟨\w+⟩)*)"
val = lambda s: WORDS[s.lower()] if s.lower() in WORDS else int(s)
ids = lambda s: re.findall(T, s)
DIV = r"(?:the )?(Atlantic|Metropolitan|Metro|Central|Pacific|Eastern Conference|Western Conference|East|West|NHL|NBA|league)"
W321 = r"(?:with (?:a )?regulation wins? worth 3(?: points)?,?|(?:make|count) (?:a )?regulation wins? (?:worth|as) 3(?: points)?(?: and)?|if (?:a )?regulation wins? (?:counted|were worth) (?:for |as )?3(?: points)?,?|under 3-2-1,?)"
KIND = {"standings": "nhl", "tonight": "nhl", "nba-standings": "nba", "nba-tonight": "nba"}


class Unreadable(Exception): pass


def rows_of(p): return list(csv.DictReader(open(p))) if p.exists() else None


class Day:
    def __init__(d, sport, day):
        d.sport, d.day = sport, dt.date.fromisoformat(str(day)); y, z = d.day - dt.timedelta(days=1), d.day - dt.timedelta(days=2)
        base = ROOT / ("data" if sport == "nhl" else "nba/data"); d.names = {}; d.last = []; d.slate = []; d.was = {}; d.run = {}; d.l10 = {}
        rows = rows_of(base / f"standings_{y}.csv")
        if not rows: raise Unreadable(f"no standings table for {y}")
        d.rec = {r["team"]: (int(r["w"]), int(r["l"])) + ((int(r["otl"]),) if sport == "nhl" else ()) for r in rows}
        if sport == "nhl":
            from build import compute, load_csv
            import captions
            nick = lambda n: [x for x in captions.NICKNAMES.get(n, "").split("|") if x]
            div = compute(load_csv(base / f"standings_{y}.csv")); d.row = {t["team"]: t for ts in div.values() for t in ts}
            d.group = {t["team"]: k for k, ts in div.items() for t in ts}; d.place = {t["team"]: t["rank"] for ts in div.values() for t in ts}
            d.pts = {k: t["pts"] for k, t in d.row.items()}; d.order = lambda k: d.pts[k]
            for r in rows: d.names[r["team"]] = [r["name"]] + nick(r["name"]) + ([f"New York {r['name']}", f"NY {r['name']}"] if r["name"] in ("Rangers", "Islanders") else [r["name"][3:], "New York " + r["name"][3:]] if r["name"].startswith("NY ") else [])
            if (base / f"standings_{z}.csv").exists(): d.was = {t["team"]: t["rank"] for ts in compute(load_csv(base / f"standings_{z}.csv")).values() for t in ts}
            seq = {}
            for f in sorted(base.glob("games_*.csv")):
                if f.stem[6:] > str(y): continue
                for g in rows_of(f):
                    a, h, x, w = g["away"], g["home"], int(g["away_goals"]), int(g["home_goals"])
                    for t, won in ((a, x > w), (h, w > x)): seq.setdefault(t, []).append("W" if won else "L" if g["decision"] == "REG" else "O")
                    if f.stem[6:] == str(y): d.last.append((a, x, h, w, g["decision"]))
            for t, s in seq.items():
                k = 0
                for c in reversed(s):
                    if (c == "W") != (s[-1] == "W"): break
                    k += 1
                d.run[t] = ("W" if s[-1] == "W" else "L", k, len(re.search("O*$", "".join(s))[0]), k == len(s)); q = s[-10:]
                if len(q) == 10: d.l10[t] = (q.count("W"), q.count("L"), q.count("O"))
            f = base / f"tonight/nhl_{d.day}.json"
            if f.exists():
                for g in json.loads(f.read_text())["games"]:
                    p = g.get("pct"); home = p if g.get("fav") == "home" else 100 - p if p is not None else None
                    d.slate.append(dict(a=g["away"]["abbr"], h=g["home"]["abbr"], time=g["time"], tv=g.get("tv") or "", gotn=bool(g.get("gotn")), home=home))
        else:
            sys.path.append(str(ROOT / "nba"))
            from teams import TEAMS
            for r in rows:
                k, full = r["team"], TEAMS[r["team"]][2]; nick = next((full[len(c):].strip() for c in ("Los Angeles", "LA", TEAMS[k][0]) if full.startswith(c) and full[len(c):].strip()), full.split()[-1])
                d.names[k] = [full, nick] + ([r["name"]] if r["name"] not in ("Los Angeles", "LA") else [f"LA {nick}"]) + (["Sixers"] if nick == "76ers" else []) + (["Blazers"] if nick == "Trail Blazers" else [])
                m = re.match(r"([WL])(\d+)", r["streak"]); d.run[k] = (m[1], int(m[2]), False, False); d.l10[k] = tuple(map(int, r["l10"].split("-")))
            d.row = {r["team"]: r for r in rows}; d.group = {r["team"]: r["conf"] for r in rows}; d.pts = {}; pct = lambda k: d.rec[k][0] / max(1, sum(d.rec[k])); d.order = pct
            d.place = {k: i for c in ("East", "West") for i, k in enumerate(sorted((k for k in d.group if d.group[k] == c), key=lambda k: -pct(k)), 1)}
            for g in rows_of(base / f"games_{y}.csv") or []: d.last.append((g["away"], int(g["away_pts"]), g["home"], int(g["home_pts"]), "?"))
            f = base / f"gotn_{d.day}.json"; top = json.loads(f.read_text()) if f.exists() else {}
            for g in rows_of(base / f"slate_{d.day}.csv") or []: d.slate.append(dict(a=g["away"], h=g["home"], time=g["time_et"], tv=g["tv"], gotn=(g["away"], g["home"]) == (top.get("away"), top.get("home")), home=None))
        d.conf = {k: {"Atlantic": "East", "Metropolitan": "East", "Central": "West", "Pacific": "West"}.get(v, v) for k, v in d.group.items()}

    def pool(d, name):
        n = {"Metro": "Metropolitan", "Eastern Conference": "East", "Western Conference": "West"}.get(name, name)
        return list(d.rec) if n in ("NHL", "NBA", "league") else [k for k in d.rec if n in (d.group[k], d.conf[k])]

    def leads(d, t, name):
        """First on its own, or first by the league's own tiebreaks inside a division or conference table."""
        p = d.pool(name); best = max(d.order(k) for k in p)
        if t not in p or d.order(t) != best: return False
        if [k for k in p if d.order(k) == best] == [t]: return True
        return (d.place[t] == 1) if name not in ("NHL", "NBA", "league") and (d.sport == "nba" or {"Metro": "Metropolitan"}.get(name, name) == d.group[t]) else None

    def game(d, a, h=None): return next((g for g in d.slate if (g["a"], g["h"]) == (a, h)), None)
    def result(d, t, o=None):
        """(our score, their score, at home?, decision) from last night."""
        for a, x, h, w, dec in d.last:
            if t == a and o in (None, h): return x, w, False, dec
            if t == h and o in (None, a): return w, x, True, dec


RULES = []
MAYBE = re.compile(r"\b(?:would|can|could|if|moves?|keeps?|lifts?|puts)\b", re.I)      # what a result tonight would do: not worked out here, so never confirmed
def rule(p):
    def deco(f): RULES.append((re.compile(p, re.I), f)); return f
    return deco


OT = r"(?: in (OT|overtime|a shootout|the shootout))?"
def dec_ok(d, said, dec): return True if not said else None if dec == "?" else dec == ("SO" if "shootout" in said.lower() else "OT")


@rule(rf"{T} (?:beat|topped|edged|defeated|downed|routed) (?:the )?{T}(?: (\d+)-(\d+))?{OT}(?: last night| on \w+day)?")
def _(d, m, s):
    r = d.result(m[1], m[2]); return bool(r) and r[0] > r[1] and (not m[3] or (int(m[3]), int(m[4])) == r[:2]) and dec_ok(d, m[5], r[3])

@rule(rf"{T} (won|lost)(?: (\d+)-(\d+))?{OT} (in|at home against|to|over|against|at) (?:the )?{T}(?: last night)?")
def _(d, m, s):
    r = d.result(m[1], m[7])
    if not r or (r[0] > r[1]) != (m[2].lower() == "won"): return False
    if m[3] and {int(m[3]), int(m[4])} != set(r[:2]): return False
    if m[6].lower() in ("in", "at") and r[2] or m[6].lower() == "at home against" and not r[2]: return False
    return dec_ok(d, m[5], r[3])

@rule(rf"{T} (won|lost)(?: (\d+)-(\d+))?{OT}(?: last night)(?! \w*\s*straight)")
def _(d, m, s):
    r = d.result(m[1]); return bool(r) and (r[0] > r[1]) == (m[2].lower() == "won") and (not m[3] or {int(m[3]), int(m[4])} == set(r[:2])) and dec_ok(d, m[5], r[3])

@rule(rf"{T} (won|lost)(?: (\d+)-(\d+))? in (OT|overtime|a shootout|the shootout)(?! (?:in|at|to|over|against)\b)")
def _(d, m, s):
    r = d.result(m[1]); return bool(r) and (r[0] > r[1]) == (m[2].lower() == "won") and (not m[3] or {int(m[3]), int(m[4])} == set(r[:2])) and dec_ok(d, m[5], r[3])

def streak(d, t, k, n): r = d.run.get(t); return None if not r else r[0] == k and r[1] == n
OTS = r"(?: (?:straight|in a row|consecutive)(?: games)?)"

@rule(rf"{TS},? (?:has|have|had)(?: each)?(?: now)? (won|lost)(?: (?:its|their) last)? {N}{OTS}?(?: (in overtime or a shootout))?")
def _(d, m, s):
    if not re.search(r"straight|in a row|consecutive|its last|their last", m[0]): return None
    n = val(m[3]); k = "W" if m[2].lower() == "won" else "L"
    if m[4]: return k == "L" and all(d.run[t][2] == n for t in ids(m[1]))
    return all(streak(d, t, k, n) for t in ids(m[1]))

@rule(rf"(?<=straight) and {T} {N}(?=[,.;]| and| in|$)")
def _(d, m, s):
    k = "W" if re.search(r"\bwon\b", s[:m.start()]) else "L"; return streak(d, m[1], k, val(m[2]))

@rule(rf"(?:have|has|and|but) (?:each )?(?:have |has )?(won|lost) {N}{OTS}(?: (in overtime or a shootout))?|winners of {N}{OTS}|(?:for|has|have) {N}{OTS}(?: wins)?|(?:for|with) (?:its|their) (\d+)(?:st|nd|rd|th) straight win|(?:on|riding|and is on|with) an? {N}-game win(?:ning)? streak")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t: return None
    if m[3]: return m[1].lower() == "lost" and d.run[t][2] == val(m[2])
    if m[1]: return streak(d, t, "W" if m[1].lower() == "won" else "L", val(m[2]))
    return streak(d, t, "W", val(next(x for x in m.groups()[3:] if x)))

@rule(r"(?:,? ?(?:and|which is|is|are|has|have)? ?)?(?:the )?(?:longest|hottest|best) (?:active )?(?:win(?:ning)? )?(?:streak|run) (?:in the (?:league|NHL|NBA)|going)(?: right now)?")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t or d.run[t][0] != "W": return False if t else None
    return all(r[1] < d.run[t][1] for k, r in d.run.items() if k != t and r[0] == "W")

@rule(r"(?:is |are |have gone |has gone |, )?\(?(\d+)-(\d+)(?:-(\d+))?\)?,? (?:in|over) (?:its|their) last 10(?: games)?")
def _(d, m, s):
    t = who(d, s, m.start()); return None if not t or t not in d.l10 else d.l10[t] == (tuple(int(x) for x in m.groups() if x) + (0,))[:len(d.l10[t])]

@rule(rf"(?:has|have) won {N} of (?:its|their) last 10")
def _(d, m, s): t = who(d, s, m.start()); return None if not t or t not in d.l10 else d.l10[t][0] == val(m[1])

@rule(rf"an? better record than {T}'s")
def _(d, m, s): t = who(d, s, m.start()); return None if not t else d.order(t) > d.order(m[1]) if d.sport == "nba" else None

@rule(rf"(?:(?:still |now )?(?:leads?|tops?|sits? (?:on top of|atop)|(?:is|are|sits?|on) (?:on )?top of|to lead) {DIV})")
def _(d, m, s): t = who(d, s, m.start()); return None if not t else d.leads(t, m[1])

@rule(r"(?:owns?|has|have|and has|and have|with) the best record in (?:the )?(East|West|NBA|NHL|league)")
def _(d, m, s): t = who(d, s, m.start()); return None if not t or d.sport == "nhl" else d.leads(t, m[1])

@rule(rf"{T} \(?(\d+)\)?(?:'s)? points|(?:is |are |sits? |still )?(?:with|at|has|have) (\d+)(?: points|(?=\.))")
def _(d, m, s):
    t = m[1] or who(d, s, m.start()); return None if not t or not d.pts else d.pts[t] == int(m[2] or m[3])

@rule(rf"(?:is |are |sits? |sit )?(?:tied|level) with (?:the )?{T}(?: (?:at|on) (\d+) points)?|(?:has |have )?tied (?:the )?{T} (?:at|on) (\d+) points")
def _(d, m, s):
    t, o, n = who(d, s, m.start()), m[1] or m[3], m[2] or m[4]; return None if not t or not d.pts else d.pts[t] == d.pts[o] and (not n or d.pts[t] == int(n))

SPOT = r"(\d)(?:st|nd|rd|th)(?: place)?"
@rule(rf"(?:so )?{SPOT} in {DIV} is (?:still )?an? {N}-point race|{T} (?:leads|is|are) (?:the )?{T} by {N} points? for {SPOT} in {DIV}")
def _(d, m, s):
    if not d.pts: return None
    if m[1]:
        p = d.pool(m[2]); at = {d.place[k]: k for k in p}; n = int(m[1]); return d.pts[at[n]] - d.pts[at[n + 1]] == val(m[3])
    return d.pts[m[4]] - d.pts[m[5]] == val(m[6]) and d.place[m[4]] == int(m[7]) and m[4] in d.pool(m[8]) and d.group[m[4]] == d.group[m[5]] and d.place[m[5]] == int(m[7]) + 1

@rule(rf"(?:,? ?(?:is |are |sits? )?(?:just )?(an?|{N[1:-1]}|half a) (?:points?|games?) (behind|back of|ahead of|up on) (?:the )?{T})")
def _(d, m, s):
    t, o = who(d, s, m.start()), m[3]; n = .5 if "half" in m[1].lower() else 1 if m[1].lower() in ("a", "an") else val(m[1]); up = m[2] in ("ahead of", "up on")
    if not t or t == o: return None
    if "point" in m[0]: return None if not d.pts else (d.pts[t] - d.pts[o]) * (1 if up else -1) == n
    return ((d.rec[t][0] - d.rec[o][0]) + (d.rec[o][1] - d.rec[t][1])) / 2 * (1 if up else -1) == n if d.sport == "nba" else None

@rule(rf"(?:,? ?(?:and )?(?:the ⟨\w+⟩ )?(?:have |has |just )?(?:moved|jumped|climbed|dropped|fell)(?: up)?(?: from {SPOT})? (?:to|into) {SPOT}(?: in {DIV})?)")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t or not d.was: return None
    up = not re.search("dropped|fell", m[0]); return d.place[t] == int(m[2]) and (d.was[t] == int(m[1]) if m[1] else True) and (d.was[t] > d.place[t] if up else d.was[t] < d.place[t]) and (not m[3] or t in d.pool(m[3]))

@rule(rf"(?:and |have |has )?passed (?:the )?{T}(?: for {SPOT}(?: in {DIV})?)?")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t or not d.was or d.group[t] != d.group[m[1]]: return None
    return d.place[t] < d.place[m[1]] and d.was[t] > d.was[m[1]] and (not m[2] or d.place[t] == int(m[2])) and (not m[3] or t in d.pool(m[3]))

@rule(rf"(?:is |are )?(an?|{N[1:-1]}) points? (?:back of|behind|out of) {SPOT} in {DIV}")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t or not d.pts: return None
    k = next((k for k in d.pool(m[3]) if d.group[k] == d.group[t] and d.place[k] == int(m[2])), None); return bool(k) and d.pts[k] - d.pts[t] == (1 if m[1].lower() in ("a", "an") else val(m[1]))

@rule(rf"(?:has|have) {N} more wins? than (?:the )?{T}")
def _(d, m, s): t = who(d, s, m.start()); return None if not t else d.rec[t][0] - d.rec[m[2]][0] == val(m[1])

# ---- the same standings with a regulation win worth 3
PLAYOFF = r"(?:in a playoff spot|a playoff spot|the last playoff spot|in)"
@rule(rf"{TS} would (still )?(?:be|hold) {SPOT}(?: in {DIV})?(?: instead of (\d)(?:st|nd|rd|th))?")
def _(d, m, s):
    if d.sport != "nhl" or not re.search(W321, s, re.I): return None
    t, = ids(m[1]) if len(ids(m[1])) == 1 else (None,)
    return t and d.row[t]["adj"] == int(m[3]) and (d.place[t] == int(m[5]) if m[5] else True) and (not m[4] or t in d.pool(m[4]))

def flips(d): return {k for k, r in d.row.items() if r["in_321"] and not r["in_off"]}, {k for k, r in d.row.items() if r["in_off"] and not r["in_321"]}

@rule(rf"{TS} (?:would (?:be|hold|have|get)|gets?) (?:back )?{PLAYOFF}(?: for now)?(?:,? (?:instead of|in place of|over) {TS}(?: if the season ended today)?|(?:,| and) (?:and )?{TS} (?:would be )?(?:out|drops? out)| if the season ended today)?")
def _(d, m, s):
    if d.sport != "nhl" or not re.search(W321, s, re.I): return None
    a, b = set(ids(m[1])), set(ids(m[2] or m[3] or "")); i, o = flips(d)
    return a <= i and b <= o

@rule(r"the playoff picture stays the same|no playoff spots would flip")
def _(d, m, s): return None if d.sport != "nhl" or not re.search(W321, s, re.I) else flips(d) == (set(), set())

@rule(rf"and would (?:hold|be in) a playoff spot(?: for now)?(?= (?:if|with|under)\b)")
def _(d, m, s): t = who(d, s, m.start()); return None if d.sport != "nhl" or not t or not re.search(W321, s, re.I) else t in flips(d)[0]

@rule(r"(?:and )?(?:still )?holds? a playoff spot(?: for now)?")
def _(d, m, s): t = who(d, s, m.start()); return None if not t or d.sport != "nhl" or MAYBE.search(s) else d.row[t]["in_off"]

@rule(rf"(?:(?:is|are|sits?|holds?|and holds?|and is|to|in) )?{SPOT} in {DIV}(?: for now)?")
def _(d, m, s):
    t = who(d, s, m.start()); return None if not t or (m[2] in ("East", "West") and d.sport == "nhl") or MAYBE.search(s) else d.place[t] == int(m[1]) and t in d.pool(m[2])

# ---- tonight
@rule(rf"((?:our )?game of the night(?: is|:)? )?(?:the )?{T}(?: \(([\d-]+)\))? (at|visits?|hosts?) (?:the )?{T}(?: \(([\d-]+)\))?(?:,? (?:at |tonight at )?(\d+:\d\d) ET)?(?: on ([A-Z][\w+/ ]*[\w+]))?(?: tonight| in the game of the night)?(?:,? is the (?:one|game) to watch(?: at (\d+:\d\d) ET)?)?")
def _(d, m, s):
    a, h = (m[5], m[2]) if m[4].lower().startswith("host") else (m[2], m[5]); g = d.game(a, h)
    if not d.slate: return None
    if not g: return False
    for t, r in ((m[2], m[3]), (m[5], m[6])):
        if r and "-".join(map(str, d.rec[t])) != r: return False
    return (not (m[7] or m[9]) or g["time"] == (m[7] or m[9])) and (g["gotn"] if "game of the night" in m[0].lower() else True) and (not m[8] or m[8].lower() in g["tv"].lower() or None)

@rule(rf"(?:(?:and |, )?(?:now )?(?:they |tonight they )?)(hosts?|visits?|plays? (?:at|in)) (?:the )?{T}(?: \(([\d-]+)\))?(?:,? (?:tonight )?at (\d+:\d\d) ET)?(?: tonight)?")
def _(d, m, s):
    t = who(d, s, m.start())
    if not t or t == m[2] or not d.slate: return None
    g = d.game(m[2], t) if m[1].lower().startswith("host") else d.game(t, m[2])
    return bool(g) and (not m[4] or g["time"] == m[4]) and (not m[3] or m[3] == "-".join(map(str, d.rec[m[2]])))

@rule(r"(?:they meet|the two (?:tip off|meet)|(?:and )?tips? off|(?:and )?(?:visits?|hosts?)) (?:again )?(?:tonight )?at (\d+:\d\d) ET(?: tonight)?")
def _(d, m, s):
    t = who(d, s, m.start()); g = next((g for g in d.slate if t in (g["a"], g["h"])), None)
    if not g: return None
    return g["time"] == m[1] and not ("visit" in m[0] and g["h"] == t) and not ("host" in m[0] and g["a"] == t)

@rule(r"(?:and )?both (?:play|are in action) (?:today|tonight)")
def _(d, m, s): a = set(re.findall(T, s[:m.start()])); return None if len(a) != 2 or not d.slate else a <= {t for g in d.slate for t in (g["a"], g["h"])}

@rule(r"(?:tip(?:-off)?|puck drop|first puck drop|first puck drop at) (?:is )?(?:at )?(\d+:\d\d) ET(?: tonight)?")
def _(d, m, s):
    if "first" in m[0].lower(): return min((int(g["time"].split(":")[0]) % 12, g["time"]) for g in d.slate)[1] == m[1] if d.slate else None
    t = who(d, s, m.start()); g = next((g for g in d.slate if t in (g["a"], g["h"])), None); return None if not g else g["time"] == m[1]

@rule(rf"our model gives (?:the )?{T} an? (\d+)% chance")
def _(d, m, s):
    g = next((g for g in d.slate if m[1] in (g["a"], g["h"])), None)
    if not g or g["home"] is None: return None
    return round(g["home"] if g["h"] == m[1] else 100 - g["home"]) == int(m[2])


@rule(r"(?:comes? in |sits? |and sits? |is |are |and is |and are )?(?:at )?\(?(?<![\d-])(\d+)-(\d+)(?:-(\d+))?(?![\d-])\)?(?: against|,)?")
def _(d, m, s):
    near = re.search(rf"{T}(?:'s?|, (?:which|who))? $", s[:m.start()]) if not re.match("and ", m[0], re.I) else None; t = near[1] if near else who(d, s, m.start())      # "the Spurs (20-5)": theirs, whoever the sentence is about
    return None if not t else d.rec[t] == tuple(int(x) for x in m.groups() if x)

@rule(rf"in {DIV}")
def _(d, m, s): t = re.findall(T, s[:m.start()]); return None if not t else t[-1] in d.pool(m[1])


OKAY = set("the a an and but so while with in at on is are both their its it they for of to now today tonight still each when this season game night last who which as".split())
CTX, SEEN = [None], set()
def fresh(): CTX[0] = None; SEEN.clear()
def who(d, s, pos):
    """The team the words at pos are about: the last one named before them that is not somebody's opponent, else the last sentence's."""
    s = re.sub(r"\bthe (?=⟨)", "", s[:pos]); w = re.search(rf"{T},?(?: \w+){{0,2}} (?:who|which|that)(?: \w+){{0,3}} ?$", s)
    if w: return w[1]      # "hosts Montreal, which has won 4 straight"
    m = [x[1] for x in re.finditer(T, s) if not re.search(FOE, s[:x.start()], re.I)]
    return m[-1] if m else CTX[0]


def tagged(d, text):
    s = " " + re.sub(r"[’‘]", "'", text) + " "
    for n, k in sorted(((n, k) for k, ns in d.names.items() for n in ns), key=lambda x: -len(x[0])): s = re.sub(rf"(?<![\w⟨]){n if '(?!' in n else re.escape(n)}(?![\w])", f"⟨{k}⟩", s)
    la = SEEN & {"LAL", "LAC"}
    if d.sport == "nba" and len(la) == 1: s = re.sub(r"(?<![\w⟨])Los Angeles(?!\w)", f"⟨{min(la)}⟩", s)
    return s.strip()


def sentences(ln): return [x for x in re.split(r"(?<=[.!?])(?<!\bSt\.)\s+(?=[A-Z\d⟨])", ln.strip()) if x]


def read(d, sent):
    """(status, why) of one sentence: ok, wrong or unsure."""
    s = tagged(d, sent); left = list(s); bad, huh = [], []
    m = re.search(W321, s, re.I)
    if m: left[m.start():m.end()] = "\0" * (m.end() - m.start())
    for rx, f in RULES:
        for m in rx.finditer(s):
            if all(left[i] == "\0" or s[i] == " " for i in range(m.start(), m.end())): continue
            if any(left[i] == "\0" for i in range(m.start(), m.end()) if s[i].isdigit() or s[i] == "⟨" and m[0].count("⟨") == 0): continue
            v = f(d, m, s)
            if v is False: bad.append(m[0].strip())
            elif v is None: continue
            left[m.start():m.end()] = "\0" * (m.end() - m.start())
    rest = [w for w in re.findall(r"[^\s.,;:()'\"!?\0-]+", "".join(left)) if w.lower() not in OKAY and not re.fullmatch(T, w)]
    names = re.findall(T, s); CTX[0] = names[0] if names else CTX[0]; SEEN.update(names)
    if bad: return "wrong", "the tables disagree with: " + "; ".join(bad)
    if rest: return "unsure", "unread: " + ", ".join(rest)
    if "\0" not in left: return "unsure", "nothing confirmed"
    return "ok", ""


def head_ok(d, ln):
    """The headline: the date it covers and the number of games."""
    day = d.day - dt.timedelta(days=1) if "through" in ln else d.day
    if not re.search(rf"\b{day:%b} {day.day}\b", ln): return False
    m = re.search(r"\b(\d+) games?\b", ln); return not m or not d.slate or int(m[1]) == len(d.slate)


foot = lambda b: b.startswith("#") or "Fine Print ⬇" in b


def lock(text, d, plain=None):
    """d: a Day, or None when the tables can't be read (headline and tags only)."""
    cut, blocks = [], text.split("\n\n"); out = []
    if d and not head_ok(d, blocks[0]): raise Unreadable(f"the headline does not match the day's tables: {blocks[0]}")
    out = [sentences(b.replace("\n", " ")) for b in blocks[1:] if not foot(b)]
    while True:      # a cut can leave "they" pointing at nobody, so what is left is read again
        n = len(cut); fresh(); left = []
        for b in out:
            keep, gone = [], False
            for s in b:
                st, why = read(d, s) if d else ("unsure", "the day's tables could not be read")
                if st == "ok" and not (gone and re.match(r"(?:They|It|Its|Their|That|This|But|And)\b", s)): keep.append(s); gone = False
                else: cut.append((s, st, why or "leaned on the sentence cut before it")); gone = True
            left.append(keep)
        out = [k for k in left if k]
        if len(cut) == n: break
    out = [" ".join(k) for k in out]
    if not cut: return text, []
    feet = [b for b in blocks[1:] if foot(b)]; size = 276 - len(blocks[0]) - sum(len(b) + 2 for b in feet) - 2
    if d and plain and len(" ".join(out)) < 60:
        fresh(); ok = [s for s in sentences(re.sub(r"(\d ET) on [\w+/ ]+(?=\.)", r"\1", plain)) if read(d, s)[0] == "ok"]; full = []      # the channel is not in our tables
        for s in ok:
            if len(" ".join(full + [s])) <= size: full.append(s)
        if full: out = [" ".join(full)]
    return "\n\n".join([blocks[0]] + out + feet), cut


def last_look(kind, day, cap, texts):
    """[captions as they go out], note. Called by social/post.py after the last edit."""
    try: d = Day(KIND[kind], day)
    except Exception as e:  # noqa: BLE001
        print(f"[day check] {kind} {day}: tables not read ({type(e).__name__}: {e})"); d = None
    out, cuts = [], []
    for x in texts:
        if x:
            y, c = lock(x, d, (cap or {}).get("plain")); cuts += [q for q in c if q not in cuts]
            if c and d and (cap or {}).get("text"):      # the writer's own words before the edit, when more of them can be confirmed
                old, oc = lock(cap["text"], d); body = lambda t: sum(len(b) for b in t.split("\n\n")[1:] if not foot(b))
                if not oc and body(old) > body(y): y = old
            x = y
        out.append(x)
    for s, st, why in cuts: print(f"::warning title=Sentence cut {kind} {day}::{s} | {why[:200]}")
    return out, {"tables": "read" if d else "not readable: headline only", "cut": [c[0] for c in cuts]} | ({"went out as": out[0]} if cuts else {})


if __name__ == "__main__":
    sport = sys.argv[1]
    for day in sys.argv[2:]:
        f = ROOT / (f"graphics/captions/{day}.json" if sport == "nhl" else f"graphics/nba/captions/{day}.json")
        for k, c in json.loads(f.read_text()).items():
            if k in KIND: print(f"--- {k} {day}\n{last_look(k, day, c, [c['text']])[0][0]}\n")
