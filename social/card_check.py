"""Card check: the figures printed on a recap's cards (as its alt text lists them), worked out again from the game's own box score and plays.

    check(text, truth, facts) -> [(status, what, why)]      status: "ok", "wrong" or "unsure"; plus the sentences claim_check reads

Lists of figures ("at the rim 20, other twos 14 ...", "Rattler (18/27, 293 yds, 3 TD)") are read here; the sentences left over go to claim_check.
"""
import re, sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import claim_check as C, game_truth as T  # noqa: E402

num = lambda x: None if x is None else int(T.num(x))
LIST = []
def card(rx, *sports):
    def deco(f): LIST.append((re.compile(rx), f, sports)); return f
    return deco


def team(g, name):
    n = C.plain(name).lower().strip(); return next((k for k, v in g.teams.items() if n in [C.plain(x).lower() for x in v["names"]] or n == k.lower()), None)


def person(g, name, side=None):
    """The player a printed name means, or None when none or two fit."""
    n = C.plain(name).lower().strip(); hit = [x for x, p in g.t["players"].items() if C.plain(x).lower() == n] or [x for x, p in g.t["players"].items() if p["played"] and (side in (None, p["team"])) and re.sub(r" (jr|sr|ii|iii|iv)\.?$", "", C.plain(x).lower()).endswith(" " + n.split(". ")[-1])]
    return hit[0] if len(hit) == 1 else None


def say(v, what, why=""): return ("ok" if v is True else "wrong" if v is False else "unsure", what, why)


@card(r"^(?:[^.,:]*?(?:graphic|recap) for (?:the )?|[^.,:]*?recap: )?([^.,:]+?) (\d+), ([^.,:]+?) (\d+)(?: \((OT|\dOT|SO)\))?(?=[.,]| showing)")
def head(g, m):
    a, b = team(g, m[1]), team(g, m[3]); return say(None if not a or not b else (g.score[a], g.score[b]) == (int(m[2]), int(m[4])) and (not m[5] or (g.t["so"] if m[5] == "SO" else g.t["ot"])), m[0], g.score)


@card(r"([A-Z][^\d:;.]*?(?: (?:Jr|Sr)\.)?) (\d+) pts, (\d+) reb, (\d+) ast", "nba")
def box(g, m):
    n = person(g, m[1].split("Best games: ")[-1].strip(" ;")); s = g.t["players"][n]["stats"] if n else {}
    return say(None if not n else [num(s.get(k)) for k in ("points", "rebounds", "assists")] == [int(m[i]) for i in (2, 3, 4)], m[0], {k: s.get(k) for k in ("points", "rebounds", "assists")})


@card(r"([A-Z7][\w ]+?): at the rim (\d+), other twos (\d+), corner threes (\d+), other threes (\d+), free throws (\d+)", "nba")
def zones(g, m):
    k = team(g, m[1]); v = [int(m[i]) for i in range(2, 7)]
    if not k: return say(None, m[0], "team?")
    made = lambda key: int(str(g.tstat(k, key)).split("-")[0]); t3, ft, fg = made("threePointFieldGoalsMade-threePointFieldGoalsAttempted"), made("freeThrowsMade-freeThrowsAttempted"), made("fieldGoalsMade-fieldGoalsAttempted")
    return say(sum(v) == g.score[k] and v[2] + v[3] == 3 * t3 and v[4] == ft and v[0] + v[1] == 2 * (fg - t3), m[0], f"score {g.score[k]}, threes {3 * t3}, free throws {ft}")


@card(r"Expected: (?:(\w[\w ]*?) by (\d+)|even)\. Final: (\w[\w ]*?) by (\d+)", "nba")
def margin(g, m):
    return say(team(g, m[3]) == g.win and int(m[4]) == abs(g.score[g.home] - g.score[g.away]), m[0], g.score)


@card(r"(\d+)-point shooting swing to the (\w[\w ]*?)(?=,|\.|$)", "nba")
def shoot(g, m):
    e = re.search(r"Expected: (?:(\w[\w ]*?) by (\d+)|even)", m.string); k = team(g, m[2])
    if not e or not k: return say(None, m[0], "no expected margin")
    x = 0 if not e[1] else int(e[2]) * (1 if team(g, e[1]) == k else -1); f = g.score[k] - g.score[g.other(k)]
    return say(abs((f - x) - int(m[1])) <= 1, m[0], f"expected {x:+d}, final {f:+d}")


@card(r"Q(\d) (\d+:\d\d), ([A-Z][^,;%]*?), (>?\d+)% to (>?\d+)%", "nba")
def nbaswing(g, m):
    t = g.span(int(m[1]))[1] - T.secs(m[2]) if int(m[1]) <= g.n else None
    near = [p for p in g.plays if t is not None and abs(p["t"] - t) <= 1]; w = C.plain(m[3])
    if t is None: return say(None, m[0], "overtime")
    hit = [p for p in near if any(C.plain(n) in w for n in p["who"][:1])]
    if not hit: return say(False if near else None, m[0], [p["who"][:1] for p in near][:4])
    foot = re.search(r"(\d+)-foot", w); three = "three" in w; mk = " makes " in w; ft = "free throw" in w
    want = (1,) if ft else (3,) if three else (2, 3) if foot and int(foot[1]) >= 24 else (2,)      # a long shot not called a three could be either
    ok = any((not mk or p["pts"] in want) for p in hit); return say(ok, m[0], [(p["who"][:1], p["pts"]) for p in hit][:3])


@card(r"([A-Z][^();,:]*?) (?:\((?:PP|EN|SH|PS)[^)]*\) )?\(([^)]+)\), (1st|2nd|3rd|OT|SO) (\d+:\d\d), (\d+) feet", "nhl")
def goal(g, m):
    p = {"1st": 1, "2nd": 2, "3rd": 3, "OT": 4}.get(m[3]); t = (p - 1) * g.L + T.secs(m[4]) if p else None; k = team(g, m[2]); n = C.plain(m[1].split("Goals: ")[-1]).strip().lower()
    hit = [q for q in C.goals(g) if t is not None and abs(q["t"] - t) <= 2 and q["team"] == k and C.plain(q["who"][0]).lower().endswith(n)]
    return say(bool(hit), m[0], [(q["team"], q["who"][:1], q["t"]) for q in C.goals(g) if t is not None and abs(q["t"] - t) < 60])


@card(r"Faceoffs won (\d+) \(\d+%\) to (\d+)", "nhl")
def fo(g, m):
    k = team(g, re.search(r"The chances, (.+?) then ", m.string)[1]) if "The chances, " in m.string else None
    if not k: return say(None, m[0], "whose")
    a, b = num(g.tstat(k, "faceoffsWon")), num(g.tstat(g.other(k), "faceoffsWon")); d = max(abs(a - int(m[1])), abs(b - int(m[2])))
    return say(True if d <= 1 else None if d <= 3 else False, m[0], (a, b))


@card(r"Power-play goals (\d+) for (\d+) to (\d+) for (\d+)", "nhl")
def pp(g, m):
    k = team(g, re.search(r"The chances, (.+?) then ", m.string)[1]) if "The chances, " in m.string else None
    if not k: return say(None, m[0], "whose")
    x = [num(g.tstat(t, s)) for t in (k, g.other(k)) for s in ("powerPlayGoals", "powerPlayOpportunities")]; return say(x == [int(m[i]) for i in (1, 2, 3, 4)], m[0], f"official {x[0]} for {x[1]} to {x[2]} for {x[3]}")


@card(r"Time in the lead (\d+:\d\d) to (\d+:\d\d)", "nhl")
def lead(g, m):
    k = team(g, re.search(r"The chances, (.+?) then ", m.string)[1]) if "The chances, " in m.string else None
    if not k: return say(None, m[0], "whose")
    x = [g.seconds(lambda s: g.lead(t, s) > 0) for t in (k, g.other(k))]; return say(all(abs(a - T.secs(m[i])) <= 3 for a, i in zip(x, (1, 2))), m[0], [f"{int(a // 60)}:{int(a % 60):02d}" for a in x])


@card(r"([A-Z][\w'’\-]+(?: [A-Z][\w'’\-]+)*)(?: (?:stopped|saved|made))? (\d+) of (\d+)(?=[,.;]| shots| and|$)", "nhl")
def goalie(g, m):
    n = person(g, m[1].split("Goalies: ")[-1]); i = g.names.index(n) if n else None; c = C.goalie(g, i) if n else set()
    if not c: return say(None, m[0], "which goalie")
    a, b = int(m[2]), int(m[3]); return say(True if (a, b) in c else None if any(abs(x - a) <= 2 and abs(y - b) <= 2 for x, y in c) else False, m[0], sorted(c))


@card(r"([A-Z][\w.'’\- ]+?) \((\d+) goals?(?:, (\d+) assists?)?\)", "nhl")
def star(g, m):
    n = person(g, m[1].split("stars: ")[-1].strip(" ,")); s = g.t["players"][n]["stats"] if n else {}; return say(None if not n else num(s.get("goals")) == int(m[2]) and (not m[3] or num(s.get("assists")) == int(m[3])), m[0], {k: s.get(k) for k in ("goals", "assists")})


@card(r"([A-Z][\w.'’\- +]+?) \(([^)]*?(?:\d+/\d+|car|rec|FG)[^)]*)\)", "nfl")
def unit(g, m):
    """One line of the position table: the named players' own box lines, added up."""
    who = [w.strip() for w in re.split(r" \+ ", re.sub(r"^(?:QB|RB|WR1|WR2|TE|ST|against)\W*", "", m[1]))]; side = None; ps = []
    for w in who:
        c = [x for x, p in g.t["players"].items() if re.sub(r" (jr|sr|ii|iii|iv)\.?$", "", C.plain(x).lower()).endswith(" " + re.sub(r" (jr|sr|ii|iii|iv)\.?$", "", C.plain(w).lower()))]
        ps.append(c)
    line = m[2]; q = re.search(r"(\d+)/(\d+), (\d+) yds(?:, (\d+) TD)?(?:, (\d+) INT)?", line)
    if any(not c for c in ps): return say(None, m[0], "who")
    def tot(names, *keys): return [sum(int(T.num(str(g.t["players"][n]["stats"].get(k) or 0).split("/")[0])) for n in names) for k in keys]
    import itertools
    best = None
    for names in itertools.product(*ps):
        if len({g.t["players"][n]["team"] for n in names}) > 1: continue
        ok = []; seen = {}
        if q:
            s = g.t["players"][names[0]]["stats"]; c = str(s.get("passing.completions/passingAttempts") or "0/0").split("/"); seen = {"pass": c, "yds": s.get("passing.passingYards"), "td": s.get("passing.passingTouchdowns"), "int": s.get("passing.interceptions")}
            ok.append([int(c[0]), int(c[-1]), num(s.get("passing.passingYards")), num(s.get("passing.passingTouchdowns")), num(s.get("passing.interceptions"))] == [int(q[1]), int(q[2]), int(q[3]), int(q[4] or 0), int(q[5] or 0)])
        r = re.search(r"(\d+) car, (-?\d+) yds(?:, (\d+) TD)?", line)
        if r and not q: x = tot(names, "rushing.rushingAttempts", "rushing.rushingYards", "rushing.rushingTouchdowns"); seen["rush"] = x; ok.append(x == [int(r[1]), int(r[2]), int(r[3] or 0)])
        c = re.search(r"(\d+) rec, (-?\d+) yds(?:, (\d+) TD)?", line)
        if c: x = tot(names, "receiving.receptions", "receiving.receivingYards", "receiving.receivingTouchdowns"); seen["rec"] = x; ok.append(x == [int(c[1]), int(c[2]), int(c[3] or 0)])
        f = re.search(r"(\d+) of (\d+) FG", line)
        if f:
            k = g.t["players"][names[0]]["team"]; made = sum(1 for _, t, p, *_ in g.scoring() if t == k and p == 3); seen["fg"] = made; ok.append(made == int(f[1]))
        if ok and all(ok): return say(True, m[0], seen)
        best = best or seen
    return say(False if best else None, m[0], best)


def check(text, truth, facts=None):
    text = re.sub(r"[\u00a0\u2009\u202f]", " ", text).replace("‑", "-").replace("’", "'")
    g = truth if isinstance(truth, C.Game) else C.Game(truth, facts); out, used = [], [False] * len(text)
    for rx, f, sports in LIST:
        if sports and g.sport not in sports: continue
        for m in rx.finditer(text):
            if any(used[m.start():m.end()]): continue
            r = f(g, m)
            if r: out.append(r); used[m.start():m.end()] = [True] * (m.end() - m.start())
    return out, "".join(" " if u else c for c, u in zip(text, used))
