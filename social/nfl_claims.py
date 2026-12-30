"""The claim check's football wording: single plays, turnovers, team and position-free totals. Loaded by claim_check.py, read before its general rules.

A play that is described ("a 41-yard TD to Watkins with 1:52 left") has to exist: same yards, same kind, the same players in the same roles, the same
moment and the right team. When no play fits, the sentence is wrong if everything needed to look it up was there, else it stays unconfirmed.
`team` on a play is the team that had the ball when it was snapped.
"""
import re
import claim_check as C
from claim_check import TEAM, WHO, OK, NO, DUNNO, N, N0, T, val, window, put, either, plain, nfl_stat, streaks

MINE = []
def rule(rx):
    def deco(f): MINE.append((re.compile(rx, re.I), f, ("nfl",))); return f
    return deco


num = lambda v: None if v is None else int(T.num(v))
short = lambda n: (lambda w: (w[0][0] + "." + re.sub(r" (Jr|Sr|II|III|IV)\.?$", "", " ".join(w[1:]))).lower())(plain(n).split()) if " " in n else plain(n).lower()
def names(p): return [re.sub(r"\s*(Jr|Sr|II|III|IV)\.?$", "", plain(x)).lower().replace(". ", ".") for x in p.get("names") or []]
def same(x, i, g):
    """A name as the plays print it ("Br.Robinson" when a team has two) is this player's."""
    a, _, b = x.partition("."); s = short(g.names[i]); w = plain(g.names[i]).lower(); return x == s or (len(a) > 1 and s.endswith("." + b) and w.startswith(a))
def has(g, p, i): return any(same(x, i, g) for x in names(p))
def passers(g):
    if not hasattr(g, "_passers"): g._passers = {short(n) for n, q in g.t["players"].items() if q["stats"].get("passing.completions/passingAttempts")}
    return g._passers


def acts(g, p):
    """The names from the one who had the ball on: a lineman who reported as eligible is listed first."""
    n = names(p)
    if "Pass" in p["kind"] or p["pick"]: n = n[next((i for i, x in enumerate(n) if x in passers(g)), 0):]
    elif td(p) and rushing(p) and p.get("sdesc"): n = n[next((i for i, x in enumerate(n) if x.split(".")[-1] in plain(p["sdesc"]).lower()), 0):]
    return n


def lead(g, p, i): return any(same(x, i, g) for x in acts(g, p)[:1])
def caught(g, p, i):
    """Player i has this interception. The play's text can name another man than the box score (tipped balls, later corrections): the box score rules."""
    if not p["pick"] or p["team"] == side(g, i) or not num(g.stat(i, "interceptions.interceptions")): return False
    if has(g, p, i): return True
    had = {short(n) for n, q in g.t["players"].items() if q["team"] == side(g, i) and num(q["stats"].get("interceptions.interceptions"))}
    return not any(q["pick"] and has(g, q, i) for q in g.plays) and not had & set(names(p))


def side(g, i): return g.t["players"][g.names[i]]["team"]
def td(p): return p.get("score") == "touchdown"
def passing(p): return not p["pick"] and ("Pass" in p["kind"] or (len(names(p)) > 1 and p.get("sdesc") and "pass from" in p["sdesc"]))
def rushing(p): return "Rush" in p["kind"]
def clause(r, a):
    """(start, end) of the thought the words at a belong to, cut at ; : and ', and/but/then'."""
    cut = [0] + [m.end() for m in re.finditer(r"[;:.](?=\s)|,? (?:and|but|then|before|after|while) (?=(?:then )?(?:⟨|the |it |its |an? |never ))|, ", r.s)] + [len(r.s)]
    return next((x, y) for x, y in zip(cut, cut[1:]) if x <= a < y or y == len(r.s))


def people(r, a, b): return [int(m.group(1)) for m in re.finditer(WHO, r.s[a:b])]


def when(r, m, ps):
    """The plays among ps inside the time words tied to m, and those words. Coming after or before a moment is not a time for this play."""
    w = window(r, m.start(), m.end())
    if w and re.match(r"(?:after|before) ", r.s[w[3][0]:]): w = None
    if w and w[2]:      # an exact clock: the one at the snap (the feed stamps a score with the clock after the play)
        t = w[0] + 1.1; return [p for p in ps if abs(p["t"] - t) <= 1.1 or (p.get("score") and -1.1 <= p["t"] - t <= 8)], w
    return ([p for p in ps if w[0] - 1 <= p["t"] <= w[1] + 1] if w else ps), w


def settle(r, m, ps, why, w=None, sure=True):
    """ps: the plays that fit. One or more: confirmed, and the sentence now has a moment."""
    v = OK if ps else NO if sure else DUNNO; put(r, m, v, f"{why}: {[(p['kind'], p['yds'], names(p)[:3], p['t']) for p in ps][:3]}", w and w[3])
    if ps and len({p["t"] for p in ps}) == 1: r.when.append((m.start(), ps[0]["t"]))
    return v


WHAT = r"(touchdown (?:pass|catch|run|throw)|TD (?:pass|catch|run|throw)|touchdown|TD|scoring (?:pass|run|catch)|scores?|field goal|pick-six|pass|catch|throw|completion|reception|run|punt return|kick(?:off)? return)"
VERB = r"(?:hit|found|threw|caught|ran|kicked|made|scored(?: on)?|missed|broke|returned|connected with|took)"


def fits(g, p, what, n):
    w = what.lower(); y = p["yds"] == n
    if "field goal" in w: return p["kind"] in ("Field Goal Good", "Field Goal Missed") and y
    if "pick-six" in w: return p["pick"] and td(p) and y
    if "return" in w: return y and ("Punt" if "punt" in w else "Kickoff") in p["kind"] or p.get("long") == n and ("Punt" if "punt" in w else "Kickoff") in p["kind"]
    if p["pick"] or p["fum"] and not td(p) and "Fumble" not in p["kind"]: return False
    if re.search("touchdown|td|scor", w) and not td(p): return False
    if re.search("pass|catch|throw|completion|reception", w): return y and passing(p) and "Incompletion" not in p["kind"]
    if "run" in w: return y and rushing(p)
    return y


@rule(rf"(?:⟨P:(\d+)⟩(?:'s?)? )?(?:(?:then |later |also )?({VERB}) )?(?:⟨P:(\d+)⟩ )?(?:(?:with|for|on|from) )?(?:an? |the |his |its |their )?(\d+)(?:-| )yards? (?:(winning|game-winning|go-ahead|tying) )?(?:⟨P:(\d+)⟩ )?{WHAT}(?: (winner))?(?:(?: pass| throw)? (to|from|by) ⟨P:(\d+)⟩(?: to ⟨P:(\d+)⟩)?| wide (?:left|right))?")
def play(r, m):
    g = r.g; n = int(m.group(4)); what = m.group(7); verb = (m.group(2) or "").lower(); a, b = clause(r, m.start(4)); who = people(r, min(a, m.start()), max(b, m.end()))
    first = [int(x) for x in (m.group(1),) if x]; miss = "missed" in verb or " wide " in m.group(0); ps = [p for p in g.plays if fits(g, p, what, n)]
    fg = "field goal" in what.lower()
    if fg: ps = [p for p in ps if ("Missed" in p["kind"]) == miss]
    elif miss: put(r, m, DUNNO, "missed what"); return
    pre = r.s[max(0, m.start() - 25):m.start()]
    if who: ps = [p for p in ps if all(has(g, p, i) for i in who)]
    # roles: who threw it and who caught it
    q = m.group(10) and int(m.group(10)); to = (m.group(9) or "").lower(); thr = cat = None; s0 = first[0] if first else None; mid = m.group(3) or m.group(6); mid = int(mid) if mid else None
    if to == "to": cat, thr = q, s0 if s0 is not None else mid
    elif to == "from": thr, cat = q, s0
    if m.group(11): thr, cat = int(m.group(10)), int(m.group(11))
    if verb in ("hit", "found", "threw", "connected with"): thr, cat = s0, mid if mid is not None else cat
    if verb == "caught" or (re.search("catch|reception", what) and to != "to" and s0 is not None): cat = s0
    if re.search("throw", what) and s0 is not None and verb != "caught": thr = s0
    if not fg and not re.search("return|pick", what):
        if thr is not None: ps = [p for p in ps if lead(g, p, thr) and passing(p)]
        if cat is not None: ps = [p for p in ps if passing(p) and any(same(x, cat, g) for x in acts(g, p)[1:2])]
        if verb == "ran" and s0 is not None: ps = [p for p in ps if rushing(p) and lead(g, p, s0)]
    k = side(g, (who or first)[0]) if who else r.subject(m.start(4))[0]; t2 = re.findall(TEAM, r.s[a:m.start(4)]); own = lambda p: p.get("scorer_team") or p["team"]
    if not who and t2: k = t2[-1]
    if not who and k and not re.search("return|pick", what): ps = [p for p in ps if own(p) == k]
    ps, w = when(r, m, ps)
    if re.search(r"\bwinn", m.group(0), re.I):
        last = max([x[0] for x in g.scoring() if x[1] == g.win and g.lead(g.win, x[3]) <= 0 < g.lead(g.win, x[4])] or [-9]); ps = [p for p in ps if abs(p["t"] - last) < 1]
    elif re.search("go-ahead", m.group(0), re.I): ps = [p for p in ps if any(abs(p["t"] - x[0]) < 1 and g.lead(x[1], x[3]) <= 0 < g.lead(x[1], x[4]) for x in g.scoring())]
    elif re.search("tying", m.group(0), re.I): ps = [p for p in ps if any(abs(p["t"] - s[0]) < 1 and s[1] == s[2] for s in g.steps)]
    settle(r, m, ps, f"a {n}-yard {what}", w, sure=bool(who or k))


@rule(rf"⟨P:(\d+)⟩ (?:then |also )?(?:intercepted|picked off) (?:a (?:pass|throw) (?:from|by) )?(?:⟨P:(\d+)⟩|⟨T:(\w+)⟩)?(?: (?:to seal it|to end it|for the second time))?")
def pickoff(r, m):
    g = r.g; i = int(m.group(1)); ps = [p for p in g.plays if caught(g, p, i)]
    if m.group(2): ps = [p for p in ps if lead(g, p, int(m.group(2)))]
    if m.group(3): ps = [p for p in ps if p["team"] == m.group(3)]
    if "second" in m.group(0): ps = ps if len(ps) >= 2 else []
    ps, w = when(r, m, ps)
    if re.search("seal|end it", m.group(0)): ps = [p for p in ps if p["t"] >= g.n * g.L - 180]
    settle(r, m, ps, "interception", w)


@rule(rf"⟨P:(\d+)⟩'s? (?:(first|second|third|fourth)-quarter |late )?(interception|pick|strip-sack|sack|fumble recovery|fumble return)\b(?! of| that| six)")
def hisplay(r, m):
    g = r.g; i = int(m.group(1)); w0 = m.group(3).lower(); d = lambda k: num(g.stat(i, k)) or 0; q = C.ORD.get((m.group(2) or "").lower())
    if w0 in ("interception", "pick"):
        if d("passing.interceptions") and not d("interceptions.interceptions"): put(r, m, DUNNO, "thrown, not caught"); return
        ps = [p for p in g.plays if caught(g, p, i)]
    elif w0 == "strip-sack": ps = [p for p in g.plays if has(g, p, i) and p["fum"] and p["team"] != side(g, i) and (p["sack"] or "Sack" in p["kind"])]
    elif w0 == "sack": ps = [p for p in g.plays if has(g, p, i) and p["sack"] and p["team"] != side(g, i)]
    else: ps = [p for p in g.plays if has(g, p, i) and p["fum"] and p["team"] != side(g, i)]
    if q: ps = [p for p in ps if p["p"] == q]
    if "late " in m.group(0): ps = [p for p in ps if p["t"] >= 3.5 * g.L]
    ps, w = when(r, m, ps) if not q else (ps, None); settle(r, m, ps, w0, w)


@rule(rf"⟨P:(\d+)⟩ (?:(?:had )?lost a fumble|fumbled it away)")
def lostfumble(r, m):
    g = r.g; i = int(m.group(1)); w = window(r, m.start(), m.end()); n = num(g.stat(i, "fumbles.fumblesLost")) or 0
    ps, w = when(r, m, [p for p in g.plays if p["fum"] and has(g, p, i)]); ps = ps if n else []
    settle(r, m, ps, f"{g.names[i]} fumbles lost {n}", w)


@rule(rf"⟨P:(\d+)⟩ (?:kicked|made|hit) (?:the winner|the winning field goal)|⟨T:(\w+)⟩ kicked the winner|⟨P:(\d+)⟩'?s? (?:winning )?field goal(?= with| in overtime| as time)")
def winnerkick(r, m):
    g = r.g; i = m.group(1) or m.group(3); k = m.group(2) or side(g, int(i)); ps = [p for p in g.plays if p["kind"] == "Field Goal Good" and p["team"] == k and (not i or has(g, p, int(i)))]
    if m.group(3) and "winning" not in m.group(0): pass
    else: ps = [p for p in ps if any(abs(x[0] - p["t"]) < 1 and x[1] == g.win and g.lead(k, x[3]) <= 0 < g.lead(k, x[4]) for x in g.scoring())][-1:]
    w = window(r, m.start(), m.end()); ot = re.search(r"\bin overtime\b", r.s[m.end():])
    if w and not w[2] and ot is None and False: pass
    if w: ps = [p for p in ps if w[0] - 1 <= p["t"] <= w[1] + 1]
    x = re.match(r" with (\d+) seconds left in overtime", r.s[m.end():])
    settle(r, m, ps, "the winning kick", w)


@rule(rf"⟨P:(\d+)⟩(?::| had| finished with| caught) {N0}(?: passes| catches)?(?: for|,| and) (\d+) yards(?:(?:,| and| with) (?:an? |{N0} )touchdowns?)?")
def catches(r, m):
    i = int(m.group(1)); g = r.g; a, b, c = (num(g.stat(i, "receiving." + x)) for x in ("receptions", "receivingYards", "receivingTouchdowns")); n = val(m.group(4)) if m.group(4) else 1
    put(r, m, a == val(m.group(2)) and b == int(m.group(3)) and ("touchdown" not in m.group(0) or c == n), f"{g.names[i]} {a} catches, {b} yards, {c} TD")


@rule(rf"⟨P:(\d+)⟩ (?:threw|passed) (?:for )?(?:an? |{N0} )?(touchdowns?|TDs?|picks|interceptions|yards)(?: and (no|{N0}) (touchdowns?|picks|interceptions))? on (?:just |only )?(\d+) (passing yards|passes|attempts|throws)")
def onpasses(r, m):
    g = r.g; i = int(m.group(1)); ca = str(g.stat(i, "passing.completions/passingAttempts") or "").split("/"); KEY = lambda w: "passing." + ("passingYards" if "yard" in w else "interceptions" if re.match("pick|int", w) else "passingTouchdowns")
    ok = num(g.stat(i, KEY(m.group(3).lower()))) == (val(m.group(2)) if m.group(2) else 1) and len(ca) == 2
    if m.group(6): ok = ok and num(g.stat(i, KEY(m.group(6)))) == (0 if m.group(4) == "no" else val(m.group(5)))
    ok = ok and (num(g.stat(i, "passing.passingYards")) if "yards" in m.group(8) else int(ca[1])) == int(m.group(7)); put(r, m, ok, f"{g.names[i]} {ca}, {g.stat(i, 'passing.passingTouchdowns')} TD, {g.stat(i, 'passing.passingYards')} yds")


@rule(rf"⟨P:(\d+)⟩ threw {N0} (picks|interceptions|touchdowns) and (no|{N0}) (picks|interceptions|touchdowns)")
def picksand(r, m):
    g = r.g; i = int(m.group(1)); K = lambda w: num(g.stat(i, "passing." + ("passingTouchdowns" if w.startswith("t") else "interceptions")))
    put(r, m, K(m.group(3)) == val(m.group(2)) and K(m.group(6)) == (0 if m.group(4) == "no" else val(m.group(5))), f"{g.names[i]} {K('t')} TD, {K('p')} INT")


@rule(rf"⟨P:(\d+)⟩ (?:threw|had) (?:only |just )?{N0} incompletions|⟨P:(\d+)⟩ (?:went|was) (\d+) (?:of|for) (\d+)(?: with {N0} (?:touchdowns?|TDs?))?")
def inc(r, m):
    g = r.g; i = int(m.group(1) or m.group(3)); a = [int(x) for x in str(g.stat(i, "passing.completions/passingAttempts") or "0/0").split("/")]
    put(r, m, a[1] - a[0] == val(m.group(2)) if m.group(1) else a == [int(m.group(4)), int(m.group(5))] and (not m.group(6) or num(g.stat(i, "passing.passingTouchdowns")) == val(m.group(6))), f"{g.names[i]} {a}")


@rule(rf"⟨T:(\w+)⟩ (threw|passed|ran|rushed) for (?:only |just )?(\d+) yards(?: to (?!⟨T:\1⟩)⟨T:\w+⟩'?s? (\d+))?")
def teamyards(r, m):
    g = r.g; k = m.group(1); air = m.group(2) in ("threw", "passed")
    def f(t): return {num(g.tstat(t, "netPassingYards")), C.nflsum(g, t, "passing.passingYards")} if air else {num(g.tstat(t, "rushingYards"))}
    put(r, m, int(m.group(3)) in f(k) and (not m.group(4) or int(m.group(4)) in f(g.other(k))), f"{k} {sorted(f(k))}, {g.other(k)} {sorted(f(g.other(k)))}")


@rule(rf"⟨T:(\w+)⟩ stopped (?!⟨T:\1⟩)⟨T:\w+⟩ on fourth down {N}(?: times)?")
def fourthstops(r, m):
    g = r.g; a = [int(x) for x in str(g.tstat(g.other(m.group(1)), "fourthDownEff") or "0-0").split("-")]; put(r, m, a[1] - a[0] == val(m.group(2)), f"fourth downs {a}")


@rule(rf"(?:an? |the )?(?:4th|fourth)[- ]and[- ](\d+|goal|inches)(?: (stop|incomplete pass|incompletion|sack))")
def fourthand(r, m):
    g = r.g; n = 1 if m.group(1) in ("goal", "inches") else int(m.group(1)); ps = [p for p in g.plays if p["down"] == 4 and p["togo"] == n and p["yds"] < n and not td(p) and re.match(r"Rush|Pass|Sack|Fumble", p["kind"])]
    if "incomp" in m.group(0): ps = [p for p in ps if "Incompletion" in p["kind"]]
    k, _ = r.subject(m.start()); ps, w = when(r, m, ps); settle(r, m, ps, "a fourth-down stop", w)


@rule(rf"\b(?:{N} (?:⟨P:\d+⟩ )?field goals were all ⟨T:(\w+)⟩ had|⟨T:(\w+)⟩'?s? only points came on {N} (?:⟨P:\d+⟩ )?field goals)")
def onlyfgs(r, m):
    g = r.g; k = m.group(2) or m.group(3); n = val(m.group(1) or m.group(4)); sc = [x for x in g.scoring() if x[1] == k]; who = people(r, m.start(), m.end())
    made = [p for p in g.plays if p["kind"] == "Field Goal Good" and p["team"] == k]; put(r, m, len(sc) == n and all(x[2] == 3 for x in sc) and all(has(g, p, i) for p in made for i in who), f"{k} scores {[x[2] for x in sc]}")


@rule(rf"⟨T:(\w+)⟩ (?:(?:has|have|had) )?(?:now )?(lost|won|dropped) {N} (?:straight|in a row)|(?:with|for) {N} (wins|losses) in a row|(?:an?|its|their) {N}-game (winning|win|losing) streak")
def runof(r, m):
    """The streak after this game, as the graphic has it. One that this game ended is not kept, so it can't be confirmed."""
    g = r.g; k = m.group(1) or r.subject(m.start())[0]; q = (g.facts.get("streaks") or {}).get(k); n = val(m.group(3) or m.group(4) or m.group(6)); w = "W" if re.match("w", m.group(2) or m.group(5) or m.group(7)) else "L"
    if re.search(r"\b(?:ended|snapped|stopped|broke)\b", r.s[:m.start()]) or not q: put(r, m, DUNNO, "a streak that ended is not kept"); return
    put(r, m, q[0] == w and int(q[1]) == n, f"{k} streak {q}")


@rule(r"(?<!it )(?:falls?|fell|drops?|dropped|improves?|improved|moves?|moved|is|are|was) (?:to )?(\d+-\d+(?:-\d+)?)(?= with|[,.]| and|$)")
def recordnfl(r, m):
    g = r.g; k = r.subject(m.start())[0]; q = k and g.teams[k].get("record")
    if not q: return False
    put(r, m, T.LC.record(q) == T.LC.record(m.group(1)), f"{k} record {q}")


@rule(rf"\bwon (?:all three (?:phases|units))")
def phases(r, m):
    g = r.g; k = r.subject(m.start())[0]; q = g.facts.get("phases") or {}; put(r, m, None if len(q) < 3 else set(q.values()) == {k}, f"phases {q}")


@rule(rf"⟨T:(\w+)⟩ (?:intercepted|picked off) ⟨P:(\d+)⟩(?: {N}(?: times)?)?")
def teampick(r, m):
    g = r.g; i = int(m.group(2)); n = num(g.stat(i, "passing.interceptions")) or 0; ps = [p for p in g.plays if p["pick"] and lead(g, p, i) and p["team"] != m.group(1)]
    if m.group(3): put(r, m, n == val(m.group(3)) and side(g, i) != m.group(1), f"{g.names[i]} interceptions {n}"); return
    y = re.match(r" at (?:its|their) own (\d+)", r.s[m.end():])
    if y: put(r, m, DUNNO, "where"); return
    ps, w = when(r, m, ps); settle(r, m, ps, "interception", w)


@rule(rf"(?:sacked|got to) ⟨P:(\d+)⟩ {N}(?: times)?(?: and (?:picked (?:him|⟨P:\d+⟩) off|intercepted him) {N}(?: times)?)?")
def sackhim(r, m):
    g = r.g; i = int(m.group(1)); s = num(str(g.stat(i, "passing.sacks-sackYardsLost") or "0-0").split("-")[0]); x = num(g.stat(i, "passing.interceptions"))
    put(r, m, s == val(m.group(2)) and (not m.group(3) or x == val(m.group(3))), f"{g.names[i]} sacked {s}, picked {x}")


@rule(rf"⟨P:(\d+)⟩ (?:ran for|had|threw for|rushed for) (\d+) yards and {N0} touchdowns")
def yardstds(r, m):
    g = r.g; i = int(m.group(1)); w = m.group(0); base = "passing.passing" if "threw" in w else "rushing.rushing" if re.search("ran|rushed", w) else None
    if not base: return False
    y, t = num(g.stat(i, base + "Yards")), num(g.stat(i, base + "Touchdowns")); put(r, m, (y, t) == (int(m.group(2)), val(m.group(3))), f"{g.names[i]} {y} yards, {t} TD")


@rule(rf"⟨P:(\d+)⟩ (?:then )?ran for {N0} touchdowns")
def ranfor(r, m):
    g = r.g; i = int(m.group(1)); t = num(g.stat(i, "rushing.rushingTouchdowns")); put(r, m, t == val(m.group(2)), f"{g.names[i]} {t} rushing TD")
    q = [p["t"] for p in g.plays if td(p) and rushing(p) and has(g, p, i)]
    if q: r.when.append((m.start(), q[0]))


@rule(rf"⟨T:(\w+)⟩ (?:led|was ahead|was up) (\d+)-0 before ⟨T:(\w+)⟩ scored")
def ledbefore(r, m):
    g = r.g; a, b = m.group(1), m.group(3); s = [g.pts(a, x) for x in g.steps if g.pts(b, x) == 0]; put(r, m, a != b and max(s) == int(m.group(2)), f"{a} had {max(s)} before {b} scored")


@rule(rf"\b(caught|scored|threw|ran for) the (?:winning|game-winning|go-ahead) (touchdown|score|TD)(?: pass)?")
def thewinner(r, m):
    g = r.g; i = C.who_or_team(r, m.start())[1]; last = max([x[0] for x in g.scoring() if x[1] == g.win and g.lead(g.win, x[3]) <= 0 < g.lead(g.win, x[4])] or [-9]); v = m.group(1).lower()
    if i is None: put(r, m, DUNNO, "who"); return
    ps = [p for p in g.plays if td(p) and abs(p["t"] - last) < 1 and has(g, p, i) and p.get("scorer_team") == side(g, i) and (v not in ("caught", "threw") or passing(p) and lead(g, p, i) == (v == "threw"))]
    settle(r, m, ps, "the winning touchdown")


@rule(rf"⟨P:(\d+)⟩ (?:hit|found|connected with) ⟨P:(\d+)⟩(?= with| in the| late| early|[,.]| for the (?:win|winner))(?: for the (?:winner|win)\b)?")
def hitwho(r, m):
    g = r.g; i, j = int(m.group(1)), int(m.group(2)); ps = [p for p in g.plays if passing(p) and "Incompletion" not in p["kind"] and lead(g, p, i) and any(same(x, j, g) for x in acts(g, p)[1:2])]
    if "for the win" in m.group(0): ps = [p for p in ps if td(p) and p["t"] >= max(x[0] for x in g.scoring() if x[1] == g.win and g.lead(g.win, x[3]) <= 0) - 1]
    ps, w = when(r, m, ps); settle(r, m, ps, "a completion", w)


@rule(r"(?:gave|giving) (?:it|them|⟨T:\w+⟩) (?:the |their |its |a )(first )?lead\b")
def gavelead(r, m):
    """The play just named put its team ahead ("first": it had never led)."""
    g = r.g; t = r.when[-1][1] if r.when else None; x = next((x for x in g.scoring() if t is not None and abs(x[0] - t) < 1 and x[2] > 1), None)
    if not x: put(r, m, DUNNO, "which play"); return
    k = r.subject(m.start())[0]; ok = g.lead(x[1], x[3]) <= 0 < g.lead(x[1], x[4]) and (not m.group(1) or all(g.lead(x[1], s) <= 0 for s in g.steps if s[0] < x[0])); put(r, m, ok if k == x[1] else DUNNO, f"{x[1]} from {x[3][1:]} to {x[4][1:]}")


@rule(r"broke an? (\d+)-(\d+) tie")
def broketie(r, m):
    g = r.g; t = r.when[-1][1] if r.when else None; x = next((x for x in g.scoring() if t is not None and abs(x[0] - t) < 1 and x[2] > 1), None)
    put(r, m, DUNNO if not x else list(x[3][1:]) == [int(m.group(1)), int(m.group(2))], f"the score before it {x and x[3][1:]}")


@rule(rf"(?:took the ball away|got|had|forced|with|of ⟨T:\w+⟩'?s?) {N0}(?: times)?(?: ⟨T:\w+⟩)?(?: (takeaways|turnovers))?")
def takeaways(r, m):
    """The box score's turnovers. "Forced" and "takeaways" are the other team's."""
    g = r.g; w = m.group(0).lower()
    if not m.group(2) and not w.startswith("took"): return False
    mm = re.match(r"of ⟨T:(\w+)⟩", m.group(0), re.I); k = mm.group(1) if mm else r.subject(m.start())[0]; own = m.group(2) == "turnovers" and not w.startswith("forced")
    if not k: put(r, m, DUNNO, "who"); return
    q = num(g.tstat(k if own else g.other(k), "turnovers")); put(r, m, q is not None and q == val(m.group(1)), f"turnovers {({t: g.tstat(t, 'turnovers') for t in g.teams})}")


@rule(rf"⟨T:(\w+)⟩ scored (once|twice)(?=,| on| all)|⟨T:(\w+)⟩ (?:then )?answered with the last (\d+) points")
def scoredonce(r, m):
    g = r.g
    if m.group(1): n = sum(1 for x in g.scoring() if x[1] == m.group(1) and x[2] > 1); put(r, m, n == val(m.group(2)), f"{m.group(1)} scored {n} times"); return
    q = streaks(g)[-1:]; put(r, m, bool(q) and q[0][0] == m.group(3) and q[0][1] == int(m.group(4)), f"last run {q}")
    if q: r.when.append((m.start(), q[0][2]))


@rule(r"(?:(?:the |was the |came on |did the )*(?:game's )?(?:biggest (?:swing|play)|most to decide it|(?:play that )?helped (?:the )?⟨T:\w+⟩ most)(?: of the game| in win chance)?(?: was| came)?)")
def bigswing(r, m):
    """Our model's biggest swing has to be the play this sentence describes: same moment."""
    g = r.g; q = g.facts.get("turning") or []; ts = {t for a, t in r.when}
    if not q or not ts: return False
    if "helped" in m.group(0):      # the most for that team: its own best move
        k = re.search(TEAM, m.group(0)).group(1); q = [x for x in q if (x[3] > 0) == (k == g.win)]
        if not q: put(r, m, DUNNO, "no swing its way kept"); return
    top = max(q, key=lambda x: abs(x[3])); c = re.search(r"Q(\d)|OT", top[0]); clock = re.search(r"(\d*):(\d\d)", top[0])
    if not c or not clock: put(r, m, DUNNO, "when"); return
    left = int(clock[1] or 0) * 60 + int(clock[2]); at = (g.span(int(c[1]))[1] if c[1] else g.n * g.L + g.otl) - left
    put(r, m, OK if any(abs(t - at) <= 2 for t in ts) else DUNNO, f"biggest swing {top[:2]}")


@rule(r"(?:from )(\d+)% to (\d+)%")
def fromto(r, m):
    """Both numbers belong to one play on the graphic, for this team, and to the play this sentence names when it names one."""
    g = r.g; q = g.facts.get("turning") or []; x, y = int(m.group(1)), int(m.group(2)); a = r.s[:m.start()]
    t2 = re.search(r"(?:moved|took|lifted|flipped|swung|gave) (?:the )?⟨T:(\w+)⟩[^.;⟨%]*$", a) or re.search(r"⟨T:(\w+)⟩'?s? (?:win )?chances?[^.;⟨%]*$", a); k = t2.group(1) if t2 else r.subject(m.start())[0]
    if not q or not k: put(r, m, DUNNO, "no swings kept"); return
    def at(w):
        c = re.search(r"Q(\d)", w); z = re.search(r"(\d*):(\d\d)", w); left = int(z[1] or 0) * 60 + int(z[2]) if z else 0
        return (g.span(int(c[1]))[1] if c else g.n * g.L + g.otl) - left
    p = lambda v, t: min(99, max(1, 100 * v if t == g.win else 100 - 100 * v))      # printed as 1% to 99% (Eric, Dec 29 2026)
    ok = {t: [at(w) for w, _, v, d in q if abs(p(v, t) - x) <= .61 and abs(p(v + d, t) - y) <= .61] for t in g.teams}
    ts = {t for _, t in r.when}; fit = [t for t in ok[k] if not ts or any(abs(t - z) <= 9 for z in ts)]; pron = not t2
    put(r, m, OK if fit else DUNNO if pron or ok[k] else NO, f"model number: {k} {x}% to {y}%; swings {[(w, round(100 * v), round(100 * (v + d))) for w, _, v, d in q]} for {g.win}")
    if fit and not ts: r.when.append((m.start(), fit[0]))


LATE = []
def late(rx):
    def deco(f): LATE.append((re.compile(rx, re.I), f, ("nfl",))); return f
    return deco


@late(r"\bwin chance\b(?: jumped| went)?")
def winchance(r, m):
    if any(v is OK and re.search(r"model number|% at that time", str(w)) for v, w, _ in r.found): put(r, m, OK, "goes with the percent")
    else: return False


@late(r"\bthen\b")
def thenplay(r, m):
    if r.used[m.start()]: return False
    b = C.after_that(r, m.start()); a = [t for x, t in r.when if x > m.start()]; put(r, m, DUNNO if b is None or not a else a[0] >= b - 2, f"order {b} then {a[:1]}")


C.RULES[:0] = MINE; C.RULES += LATE
