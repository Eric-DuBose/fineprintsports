"""Claim check: every number, lead, streak and order of events in a recap's words is worked out again from the game itself. Plain code, no paid calls.

    check(text, truth, facts) -> [Sentence(text, status, why)]      status: "ok", "wrong" or "unsure"

How it reads a sentence: team and player names are replaced by tags, the sentence is cut into clauses, and each kind of claim below (RULES)
looks for its own wording and compares it with the plays, box score and records in `truth` (social/game_truth.py), or with our model's own
numbers in `facts`. Whatever a rule has read is crossed out. If a number, a name or a word that tells what happened is still standing at the
end, the sentence is "unsure": we can't confirm it, so it doesn't go out. New wording is therefore dropped, never let through.
"""
import re, sys, pathlib, unicodedata
from collections import namedtuple

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import game_truth as T  # noqa: E402

Sentence = namedtuple("Sentence", "text status why")
WORDS = dict(zero=0, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, thirteen=13, fourteen=14, fifteen=15,
             sixteen=16, seventeen=17, eighteen=18, nineteen=19, twenty=20, once=1, twice=2)
ORD = dict(first=1, second=2, third=3, fourth=4, opening=1, final=-1, **{"1st": 1, "2nd": 2, "3rd": 3, "4th": 4})
N = r"(\d+|" + "|".join(WORDS) + r")"
N0 = r"(\d+|" + "|".join(w for w in WORDS if w not in ("once", "twice", "zero")) + r")"
TEAM, WHO = r"⟨T:(\w+)⟩", r"⟨P:(\d+)⟩"
OK, NO, DUNNO = True, False, None
val = lambda s: WORDS[s.lower()] if s.lower() in WORDS else int(s)
plain = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


class Game:
    """truth plus the questions the rules ask of it."""
    def __init__(g, truth, facts=None):
        truth = {**truth, "players": {**{n: dict(team=None, played=False, stats={}) for n in truth.get("out") or []}, **truth["players"]}}      # on the injury report, not in the box score
        g.t, g.sport, g.facts = truth, truth["sport"], facts or {}
        g.home, g.away = truth["home"], truth["away"]; g.teams = truth["teams"]
        g.score = {k: v["score"] for k, v in g.teams.items()}
        g.win = max(g.score, key=g.score.get); g.lose = g.other(g.win)
        g.n, g.L, g.otl = T.REG[g.sport]
        g.plays = truth["plays"]; g.end = max([p["t"] for p in g.plays] + [g.n * g.L])
        g.steps = [(0.0, 0, 0)]                    # (time, home, away) after each score
        for p in g.plays:
            if p["p"] > g.n + 1 and g.sport == "nhl": continue      # shootout
            if g.sport == "nfl" and p.get("score") and max(p["h"] - g.steps[-1][1], p["a"] - g.steps[-1][2]) in (7, 8):   # the touchdown stands before the kick
                b = g.steps[-1]; g.steps.append((p["t"], b[1] + 6, b[2]) if p["h"] > b[1] else (p["t"], b[1], b[2] + 6))
            if p["h"] >= g.steps[-1][1] and p["a"] >= g.steps[-1][2] and (p["h"], p["a"]) != g.steps[-1][1:]:
                g.steps.append((p["t"], p["h"], p["a"]))
        g.names = list(truth["players"]); g.facts_pct = model_numbers(g)

    def other(g, k): return g.away if k == g.home else g.home
    def lead(g, k, st): return (st[1] - st[2]) * (1 if k == g.home else -1)
    def pts(g, k, st): return st[1] if k == g.home else st[2]

    def at(g, t):
        """The score at a moment. A score at exactly that moment may or may not count: both are returned."""
        a = [s for s in g.steps if s[0] < t] or [g.steps[0]]; b = [s for s in g.steps if s[0] <= t] or [g.steps[0]]
        return {a[-1], b[-1]}

    def during(g, lo, hi):
        """Every score that stood at some point in the window."""
        out = [s for s in g.steps if lo <= s[0] <= hi]; before = [s for s in g.steps if s[0] < lo]
        return ([before[-1]] if before else []) + out

    def seconds(g, test, lo=0, hi=None):
        hi = hi if hi is not None else g.end; tot = 0
        for i, s in enumerate(g.steps):
            e = g.steps[i + 1][0] if i + 1 < len(g.steps) else g.end
            if test(s): tot += max(0, min(e, hi) - max(s[0], lo))
        return tot

    def span(g, p):
        """(start, end) in seconds of a period; -1 = the last of regulation; 5 or "ot" = overtime."""
        if p == -1: p = g.n
        if p > g.n: return g.n * g.L, g.end
        return (p - 1) * g.L, p * g.L

    def scoring(g):
        """[(time, team, points, step before, step after)]"""
        out = []
        for a, b in zip(g.steps, g.steps[1:]):
            if b[1] > a[1]: out.append((b[0], g.home, b[1] - a[1], a, b))
            if b[2] > a[2]: out.append((b[0], g.away, b[2] - a[2], a, b))
        return out

    def stat(g, i, *keys):
        s = g.t["players"][g.names[i]]["stats"]
        for k in keys:
            if k in s: return s[k]

    def tstat(g, k, *keys):
        for x in keys:
            if x in g.teams[k]["stats"]: return g.teams[k]["stats"][x]


def model_numbers(g):
    """[(team, percent, kind, period or None, seconds left or None)] our own model printed for this game."""
    f, out = g.facts, []
    code = {}
    for k, v in g.teams.items():
        for n in v["names"] + [k]: code[plain(n).lower()] = k
    c = lambda s: code.get(plain(str(s)).lower())
    def when(s):
        s = str(s); m = re.search(r"Q(\d) (\d+:\d+)", s) or None
        if m: return int(m.group(1)), T.secs(m.group(2))
        m = re.search(r"(\d+:\d\d) left(?: in (?:the )?(\w+))?", s)
        if m:
            w = (m.group(2) or "").lower(); return (ORD.get(w) if w in ORD else g.n + 1 if w.startswith(("ot", "over")) else g.n), T.secs(m.group(1))
        return None, None
    if g.sport == "nba" and f.get("pregame_home") is not None:
        out += [(g.home, 100 * f["pregame_home"], "pregame", 0, None), (g.away, 100 - 100 * f["pregame_home"], "pregame", 0, None)]
        if f.get("low"): out.append((g.win, 100 * f["low"][0], "low", *when(f["low"][1])))
        for k, s in (f.get("how_rare") or {}).items():
            m = re.search(r"with (\d+:\d\d) left in the (\w+).*?: (\d+)% to >?(\d+)%", str(s)); q = when(s)
            if m: out += [(g.win, int(m.group(3)), "before", *q), (g.win, int(m.group(4)), "after", *q)]
        for s in f.get("swings") or []:
            pass
    if g.sport == "nhl":
        for k, v in (f.get("pregame_win_chance_pct") or {}).items(): out.append((c(k), v, "pregame", 0, None))
        for k, v in (f.get("deserve_to_win_pct") or {}).items(): out.append((c(k), v, "deserve", None, None))
        p = f.get("loser_peak_win_chance")
        if isinstance(p, dict): out.append((g.lose, p.get("pct"), "peak", *when(p.get("when"))))
        ch = f.get("win_chance_after_each_goal_home_pct") or []
        goals = g.scoring()
        if len(ch) == len(goals):
            for x, gl in zip(ch, goals):
                p_ = int(min(gl[0], g.end - .1) // g.L) + 1; left = p_ * g.L - gl[0]
                out += [(g.home, x, "after", p_, left), (g.away, 100 - x, "after", p_, left)]
    if g.sport == "nfl":
        if f.get("pre_w") is not None: out += [(g.win, 100 * f["pre_w"], "pregame", 0, None), (g.lose, 100 - 100 * f["pre_w"], "pregame", 0, None)]
        if f.get("min_w") is not None: out.append((g.win, 100 * f["min_w"], "low", None, None))
        if f.get("DW") is not None: out.append((g.win, 100 * f["DW"], "deserve", None, None))
        for w, _, after, d in f.get("turning") or []:
            q = when(w); out += [(g.win, 100 * after, "x", *q), (g.win, 100 * (after - d), "x", *q), (g.win, 100 * (after + d), "x", *q)]
    # printed as 1% to 99% until the game is over (Eric, Dec 29 2026), so 99.7 is said as 99
    return [(k, min(99, max(1, x)) if 0 < x < 100 and what != "deserve" else x, what, *z) for k, x, what, *z in out if k and x is not None]


# ---------- reading the words ----------
def tag(text, g):
    """Names to tags. A name that could mean two people, or both teams, becomes ⟨?⟩: nothing said about it can be confirmed."""
    s = " " + re.sub(r"[’‘]", "'", re.sub(r"[‑–]", "-", plain_keep(text))) + " "
    pairs = {}
    def put(name, tok):
        name = plain(name)
        if len(name) < 3: return
        pairs[name] = tok if pairs.get(name, tok) == tok else "⟨?⟩"
    for k, v in g.teams.items():
        for n in v["names"]: put(n, f"⟨T:{k}⟩")
    for k in g.teams: put(k, f"⟨T:{k}⟩")
    if g.sport == "nhl" and "UTA" in g.teams: put("Utah", "⟨T:UTA⟩")
    last = {}
    for i, n in enumerate(g.names):
        p = g.t["players"][n]; put(n, f"⟨P:{i}⟩"); b = re.sub(r" (Jr|Sr|II|III|IV)\.?$", "", plain(n)); put(b, f"⟨P:{i}⟩"); w = b.split()
        if len(w) > 1:
            put(f"{w[0][0]}. {' '.join(w[1:])}", f"⟨P:{i}⟩")
            for ln in {" ".join(w[1:]), w[-1]} | ({w[0]} if p["played"] and len(w[0]) > 5 else set()): last.setdefault(ln, []).append((p["played"], i))
    for ln, who in last.items():
        on = [i for pl, i in who if pl] or [i for _, i in who]
        if ln not in pairs: pairs[ln] = f"⟨P:{on[0]}⟩" if len(on) == 1 else "⟨?⟩"
    for n in sorted(pairs, key=len, reverse=True):
        s = re.sub(rf"(?<![\w⟨:]){re.escape(n)}(?: (?:Jr|Sr)\.)?(?![\w])", pairs[n], s)
    return re.sub(r"\b[Tt]he (?=⟨T:)", "", s).strip()      # "outshot the Rangers 29-19" reads like "outshot New York 29-19"


def plain_keep(s):
    return "".join(c if c in "’‘‑–—⬇️₋−" else (unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode() or " ") for c in s).replace("−", "-")


def sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])(?<!\bSt\.)(?<!\b[A-Z]\.)(?<!\bJr\.)(?<!\bSr\.)\s+(?=[A-Z\"0-9])|\n+", text) if x.strip()]


def clauses(s):
    """[(start, text)] of a sentence, cut where a new thought begins."""
    cut = [0] + [m.end() for m in re.finditer(r"[;:]\s|,\s(?:and|but|while|then|with)\s(?=⟨|then|still|it |its |they |their |the )|\s(?:and|but|while|as|after|before|when|until)\s(?=⟨[TP])|\.\s", s)] + [len(s)]
    return [(a, s[a:b]) for a, b in zip(cut, cut[1:]) if s[a:b].strip()]


class Reader:
    """One sentence being read: which words have been accounted for, and what was found."""
    def __init__(r, s, g, ctx):
        r.s, r.g, r.ctx = s, g, ctx; r.used = [False] * len(s); r.found = []; r.when = []; r.margin = []; r.pct = []      # when: (place in the sentence, moment in the game)

    def mark(r, a, b, verdict, why):
        r.found.append((verdict, why, r.s[a:b]))
        for i in range(a, b): r.used[i] = True

    def subject(r, pos):
        """The team the words at pos are about: the first name in their clause, else the subject before it, else the last sentence's."""
        cur = r.ctx.get("team"); person = r.ctx.get("who"); m = re.search(rf"{TEAM}(?: still| then| never| also)? $", r.s[:pos])
        if m: return m.group(1), None
        for a, c in clauses(r.s):
            if a > pos: break
            seg = c[:pos - a] if a + len(c) > pos else c
            m = re.search(rf"(?<!outscored )(?<!outshot )(?<!beat )(?<!beating )(?<!trailed )(?<!against )(?<!over )(?<!defeated )(?<!from )(?<!to )(?:{TEAM}|{WHO}|⟨\?⟩)", seg)
            if m:
                if m.group(0) == "⟨?⟩": cur = person = None
                elif m.group(1): cur, person = m.group(1), None
                else: person = int(m.group(2)); cur = r.g.t["players"][r.g.names[person]]["team"]
        return cur, person

    def person(r, pos):
        """The last player named before pos in this sentence, else the one the last sentence was about."""
        m = list(re.finditer(WHO, r.s[:pos])); return int(m[-1].group(1)) if m else r.ctx.get("who")


def window(r, a, b):
    """The time words tied to a claim at r.s[a:b]: (lo, hi, exact, span) in seconds of play, or None when there are none."""
    g, s = r.g, r.s; best = None
    pats = [
        (rf"(?:with |at )?(?:(\d+):(\d\d)|(\d+(?:\.\d+)?) seconds?|a minute|(\d+) minutes?) (?:left|to go|to play|remaining)(?: in (?:the )?(first|second|third|fourth|1st|2nd|3rd|4th|half|game|regulation|overtime|OT)(?: (?:period|quarter|half))?)?", "left"),
        (r"\bat (?:the )?(\d+):(\d\d)(?: of (?:the )?(\w+))?", "at"),
        (r"\b(?:(early|midway|late|deep) )?(?:in|through|into|by|during) (?:the )?(first|second|third|fourth|1st|2nd|3rd|4th|opening|final)(?: (?:period|quarter))?\b(?! (?:half|minutes?|\d|seconds?|straight|unit|time))", "in"),
        (r"\b(?:the )?(first|second|third|fourth)[- ](?:period|quarter)\b", "adj"),
        (r"\bfrom (?:the )?(\d+:\d\d)(?: mark)? to (\d+:\d\d) (?:of|in) the (first|second|third|fourth)(?: quarter)?\b", "range"),
        (r"\b(?:(early|late) )?(?:in|of) the (first|second) half\b|\b(after|before) halftime\b", "halves"),
        (r"\b(?:at|by) (?:halftime|the half|the break)\b", "half"),
        (r"\b(?:after|through|entering|heading into) (?:the )?(one|two|three|first|second|third|fourth)(?: (?:periods?|quarters?))?\b", "after"),
        (r"\b(?:in|over) (?:the )?(?:final|last) (?:(\d+):(\d\d)|([\w.]+) (minutes?|seconds?)|(minute))\b", "lastn"),
        (r"\bin overtime\b|\bin OT\b", "ot"),
        (r"\b(?:early on|early)\b", "early"), (r"\blate\b", "late"),
    ]
    for p, kind in pats:
        for m in re.finditer(p, s, re.I):
            d = 0 if m.start() < b and m.end() > a else min(abs(m.start() - b), abs(a - m.end())); gap = s[b:m.start()] if m.start() >= b else s[m.end():a]
            d += 30 * len(re.findall(r" and | but | then ", gap)) + (70 if "," in gap and m.start() != 0 and s[:m.start()].strip() else 0)
            if m.start() > b and re.search(r"[;.]|, (?:and|but|then) ", s[b:m.start()]): continue
            if best is None or d < best[0] or (d == best[0] and m.end() - m.start() > best[3] - best[2]): best = (d, kind, m.start(), m.end(), m)
    if not best or best[0] > 60: return None
    _, kind, i, j, m = best; L, n = g.L, g.n; sl = 1.1
    pn = lambda w: n if not w or w.lower() in ("game", "regulation") else {"half": 2, "overtime": n + 1, "ot": n + 1}.get(w.lower(), ORD.get(w.lower(), n))
    if kind == "left":
        left = int(m.group(1)) * 60 + int(m.group(2)) if m.group(1) else float(m.group(3)) if m.group(3) else int(m.group(4)) * 60 if m.group(4) else 60
        p = pn(m.group(5)); e = g.span(p)[1] if p <= n else n * L + g.otl; t = e - left
        slack = sl if (m.group(1) or m.group(3)) else 40
        if g.sport == "nfl": return t - slack, t + slack + 8, True, (i, j)      # the feed stamps a score with the clock after the play
        return t - slack, t + slack, True, (i, j)
    if kind == "at":
        p = pn(m.group(3)) if m.group(3) else n; t = g.span(p)[1] - int(m.group(1)) * 60 - int(m.group(2)); return t - sl, t + sl, True, (i, j)
    if kind in ("in", "adj"):
        lo, hi = g.span(ORD[m.group(m.lastindex).lower()]); how = (m.group(1) or "").lower() if kind == "in" else ""
        if how == "early": hi = lo + .5 * L
        elif how in ("late", "deep"): lo = hi - .5 * L
        elif how == "midway": lo, hi = lo + .25 * L, hi - .25 * L
        return lo, hi, False, (i, j)
    if kind == "range": e = g.span(ORD[m.group(3).lower()])[1]; return e - T.secs(m.group(1)) - 2, e - T.secs(m.group(2)) + 2, False, (i, j)
    if kind == "halves":
        h = n * L / 2; k = (m.group(2) or "").lower(); lo, hi = (0, h) if k == "first" or m.group(3) == "before" else (h, 2 * h)
        if m.group(1): lo, hi = (lo, lo + h / 2) if m.group(1).lower() == "early" else (hi - h / 2, hi)
        return lo, hi, False, (i, j)
    if kind == "half": t = n * L / 2; return t - 1, t, True, (i, j)
    if kind == "after":
        w = m.group(1).lower(); k = ORD.get(w) or WORDS[w]; k = k - 1 if re.match(r"entering|heading", m.group(0), re.I) else k; t = k * L; return t - 1, t, True, (i, j)
    if kind == "lastn":
        if m.group(1): k = int(m.group(1)) * 60 + int(m.group(2))
        elif m.group(5): k = 60
        else:
            try: k = val(m.group(3)) * (60 if m.group(4).startswith("min") else 1)
            except ValueError:
                try: k = float(m.group(3))
                except ValueError: return None
        return n * L - k - 2, g.end, False, (i, j)
    if kind == "ot": return n * L, g.end + 1, False, (i, j)
    if kind == "early": return 0, L, False, (i, j)
    return (n - 1) * L, g.end, False, (i, j)


RULES = []
def rule(pattern, flags=re.I, sports=("nba", "nhl", "nfl"), first=False):
    def deco(f): RULES.insert(0 if first else len(RULES), (re.compile(pattern, flags), f, sports)); return f
    return deco


def timed(r, m, test, needs=False):
    """test(step) true at the claim's time? Uses the time words near it, which then count as read."""
    w = window(r, m.start(), m.end()); g = r.g
    if not w:
        hit = [s[0] for s in g.steps if test(s)]
        if hit: r.when.append((m.start(), hit[0]))
        return bool(hit), None
    lo, hi, exact, sp = w
    r.when.append((m.start(), hi if exact else lo))
    st = set().union(*(g.at(t) for t in (lo, (lo + hi) / 2, hi))) | (set(g.during(lo, hi)) if g.sport == "nfl" else set()) if exact else g.during(lo, hi)
    return any(test(s) for s in st), sp


def put(r, m, verdict, why, *spans):
    r.mark(m.start(), m.end(), verdict, why)
    for s in spans:
        if s: r.mark(s[0], s[1], verdict, "time words")


def either(r, k, f):
    """f(team) for the subject; a claim true only of the other team is wrong, and says so."""
    if k is None: return DUNNO, "no team named"
    if f(k): return OK, ""
    return NO, "true of the other team" if f(r.g.other(k)) else ""


# ---- scores and leads
@rule(rf"{TEAM} (\d+), {TEAM} (\d+)(?: \((OT|SO|\d?OT)\))?")
def headline(r, m):
    g = r.g; v = g.score.get(m.group(1)) == int(m.group(2)) and g.score.get(m.group(3)) == int(m.group(4)); x = m.group(5)
    if x: v = v and (g.t["so"] if x == "SO" else g.t["ot"])
    put(r, m, v, "final score")


def finals(g, a, b): return sorted((a, b)) == sorted(g.score.values())


@rule(rf"\b(?:won|win|wins|beat ⟨T:\w+⟩|beating ⟨T:\w+⟩|lost|fell|losing|winning)(?: big| it)? (\d+)-(\d+)\b(?! on)")
def finalscore(r, m):
    k, _ = r.subject(m.start()); g = r.g; a, b = int(m.group(1)), int(m.group(2)); w = m.group(0).lower()
    side = g.lose if re.match(r"lost|fell|losing", w) else g.win
    put(r, m, finals(g, a, b) and k in (side, None), f"final {g.score}, {k}")


@rule(rf"\b(?:won|win|wins|beat ⟨T:\w+⟩|lost|losing|winning|defeated ⟨T:\w+⟩) by (?:just |only )?{N}\b(?: points?| goals?| runs?)?")
def wonby(r, m):
    k, _ = r.subject(m.start()); g = r.g; side = g.lose if m.group(0).lower().startswith("los") else g.win
    put(r, m, abs(g.score[g.home] - g.score[g.away]) == val(m.group(1)) and k in (side, None), f"margin {g.score}")


@rule(rf"\b(led|leading|ahead|up|trailed|trailing|down|behind|fell behind|jumped ahead|lead)(?: ⟨T:\w+⟩)? (?:by )?(?:just |only |as many as |as much as )?(\d+)-(\d+)\b(?! run| in shots| on (?:faceoffs|draws|shots|the boards)| in faceoffs)(?: lead)?")
def ledscore(r, m):
    g = r.g; k, _ = r.subject(m.start()); a, b = int(m.group(2)), int(m.group(3)); w = m.group(1).lower(); hi, lo = max(a, b), min(a, b)
    behind = w in ("trailed", "trailing", "down", "behind", "fell behind"); f = {}
    if hi == lo: put(r, m, NO, "a tie is not a lead"); return
    for t in g.teams:
        x = g.other(t) if behind else t; f[t], sp = timed(r, m, lambda s: g.pts(x, s) == hi and g.pts(g.other(x), s) == lo)
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{w} {hi}-{lo} {why}", sp); r.margin.append((m.start(), k, (lo - hi) if behind else hi - lo))


@rule(rf"\b(?:a |an |its |their |the )?(\d+)-(\d+) (lead|deficit|hole|advantage)\b")
def ascore(r, m):
    g = r.g; k, _ = r.subject(m.start()); hi, lo = sorted((int(m.group(1)), int(m.group(2))), reverse=True); beh = m.group(3) in ("deficit", "hole"); f = {}
    for t in g.teams:
        x = g.other(t) if beh else t; f[t], sp = timed(r, m, lambda s: g.pts(x, s) == hi and g.pts(g.other(x), s) == lo)
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{hi}-{lo} {m.group(3)} {why}", sp)


@rule(rf"\b(?:made it|make it|tied (?:it|the game)|cut it to|got (?:it )?to|it was|tied|knotted it|to tie it|tie it)(?: at)? (\d+)(?:-(\d+))?\b(?! ?(?:%|points|shots|goals|saves|seconds?|minutes?))")
def itwas(r, m):
    g = r.g; a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
    v, sp = timed(r, m, lambda s: sorted(s[1:]) == sorted((a, b)))
    if re.search("tie|knot", m.group(0), re.I) and a != b: v = NO
    put(r, m, v, f"score {a}-{b}", sp)


@rule(rf"(?<!fourth )(?<!third )(?<!-)(?<!broke )\b(trailed|trailing|down|(?:fell|were|was) behind|led|leading|up|ahead|deficit (?:was|of))(?: ⟨T:\w+⟩)?(?: by)?(?: as (?:many|much) as| just| only)? {N0}(?: points?| goals?)?\b(?![-:%]| of|,\d| minutes| seconds| for| times| after)(?: down)?")
def leadby(r, m):
    g = r.g; k, _ = r.subject(m.start()); w = m.group(1).lower(); n = val(m.group(2)); sign = 1 if w in ("led", "leading", "up", "ahead") else -1
    if n == 0: put(r, m, NO, "nobody leads by 0"); return
    asmany = "as many" in m.group(0) or "as much" in m.group(0)
    if asmany:
        w_ = window(r, m.start(), m.end()); sp = w_ and w_[3]; f = {t: max(sign * g.lead(t, s) for s in (g.during(w_[0], w_[1]) if w_ and not w_[2] else g.steps)) == n for t in g.teams}
    else:
        f = {}
        for t in g.teams: f[t], sp = timed(r, m, lambda s: sign * g.lead(t, s) == n)
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{w} by {n} {why}", sp)
    if not asmany: r.margin.append((m.start(), k, sign * n))


@rule(rf"\b(?:biggest|largest) (deficit|lead) (?:was|of) (\d+)\b|\bnever down (?:by )?more than (\d+)\b|\bnever (?:trailed|led) by more than (\d+)\b|(\d+), (?:its|their) biggest (deficit|lead)")
def biggest(r, m):
    g = r.g; k, _ = r.subject(m.start()); n = int(next(x for x in m.groups() if x and x.isdigit())); sign = 1 if re.search(r"\blead\b|\bled by", m.group(0)) else -1
    f = {t: max(sign * g.lead(t, s) for s in g.steps) == n for t in g.teams}
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"biggest {n} {why}")


@rule(r"\bnever (trailed|led|had the lead|held a lead|been behind)\b(?! by| after| in the| again)")
def never(r, m):
    g = r.g; k, _ = r.subject(m.start()); sign = -1 if m.group(1) in ("trailed", "been behind") else 1
    f = {t: not any(sign * g.lead(t, s) > 0 for s in g.steps) for t in g.teams}
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"never {m.group(1)} {why}")


@rule(rf"\bled for (?:just |only |nearly |about |over |more than )?(\d+)(?: of (?:the |its |their )?(\d+))? minutes\b(?:(?! after that| after ).)?")
def ledfor(r, m):
    g = r.g; k, _ = r.subject(m.start()); n = int(m.group(1)); f = {t: n in led_minutes(g, t) for t in g.teams}
    tot = m.group(2); v, why = either(r, k, f.get) if k in f else (DUNNO, "no team")
    if tot and int(tot) != round(g.end / 60): v = NO; why = "game length"
    if re.search(r"\b(?:then|after that|from there|went on to)\b", r.s, re.I): v = NO; why = "whole-game minutes told as if they came after a moment"
    put(r, m, v, f"led for {n} min, was {g.seconds(lambda s: g.lead(k, s) > 0) / 60 if k else 0:.1f} {why}")


def led_minutes(g, t):
    x = g.seconds(lambda s: g.lead(t, s) > 0) / 60; return {round(x), round(x - .1), round(x + .1)}      # the feeds round the clock differently


@rule(r"\b(?:never gave (?:the lead|it) (?:back|up)|never trailed again|led the rest of the way|(?:put|took|take|taking)[^.;,]{0,40}?(?:ahead|the lead|lead|up) for good|ahead for good|the lead for good|never looked back)\b")
def forgood(r, m):
    g = r.g; k, _ = r.subject(m.start()); mm = re.search(TEAM, m.group(0)); k = mm.group(1) if mm else k or g.win; w = window(r, m.start(), m.end())
    last = max([s[0] for s, nx in zip(g.steps, g.steps[1:]) if g.lead(g.win, s) <= 0 and g.lead(g.win, nx) > 0 for s in (nx,)] or [0])     # when the winner went ahead to stay
    v = k == g.win
    if w: v = v and w[0] - 2 <= last <= w[1] + 2
    elif g.sport != "x": v = v if re.search(r"never trailed again|for good", m.group(0)) else DUNNO
    put(r, m, v, f"ahead for good at {last}", w and w[3])


@rule(r"\b(?:the )?game'?s? (?:was )?(?:still )?tied\b|\bbefore either team (?:had )?scored\b|\bscoreless\b")
def scoreless(r, m):
    put(r, m, DUNNO, "not read")


# ---- runs
@rule(rf"\b(?:an? |two |three )?(\d+)-0 (?:⟨T:\w+⟩ )?(?:run|burst|spurt|surge|stretch)s?\b", sports=("nba",))
def run0(r, m):
    g = r.g; k, _ = r.subject(m.start()); mm = re.search(TEAM, m.group(0)); k = mm.group(1) if mm else k; n = int(m.group(1)); w = window(r, m.start(), m.end()); lo, hi = (w[0], w[1]) if w else (0, g.end); f = {}
    if not w:
        q = [x[2] for x in streaks(g) if x[0] == k and x[1] == n]; r.when += [(m.start(), q[0])] if len(q) == 1 else []
    else: r.when.append((m.start(), hi if w[2] else lo))
    many = 2 if re.match("two", m.group(0), re.I) else 3 if re.match("three", m.group(0), re.I) else 1
    if many > 1: w = None; lo, hi = 0, g.end
    if w and w[2] and re.search(r"\bafter (?:an? )?$", r.s[:m.start()] + (re.match(r"an? ", m.group(0)) or [""])[0]): lo = 0
    runs = streaks(g)
    for t in g.teams: f[t] = sum(1 for x in runs if x[0] == t and x[1] == n and x[3] >= lo - 1 and x[2] <= hi + 1) >= many
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{n}-0 run {why}; runs {[(x[0], x[1], int(x[2]), int(x[3])) for x in runs if x[1] >= 7]}", w and w[3])


def streaks(g):
    """[(team, points in a row, start, end)]: unanswered scoring."""
    out = []
    for t, k, p, *_ in g.scoring():
        if out and out[-1][0] == k: out[-1][1] += p; out[-1][3] = t; out[-1][4] += 1
        else: out.append([k, p, t, t, 1])
    return out


@rule(rf"\b(?:scored|score|scoring|ran off|reeled off|allowed)(?: the)?(?: game's)?(?: (next|last|final|first))? {N}(?: (straight|unanswered|consecutive))?(?: (?:goals?|points?|times))?(?: (?:in a row|straight|unanswered))?\b(?! (?:of|minutes|seconds|on|power|yards|times? on)|[-:%.]\d| three| threes)")
def straight(r, m):
    g = r.g; which, n = (m.group(1) or "").lower(), val(m.group(2)); word = m.group(0).lower(); row = bool(re.search("straight|unanswered|consecutive|in a row", word))
    k, who = r.subject(m.start())
    if not (which or row): return False      # a plain "scored 26": another rule's
    if who is not None and re.search(WHO, r.s[:m.start()]): return False
    unit = 1 if g.sport == "nhl" or "times" in word else None
    size = lambda x: x[4] if unit and g.sport != "nba" else x[1]
    st = streaks(g); w = window(r, m.start(), m.end()); lo, hi = (w[0], w[1]) if w else (0, g.end + 1); f = {}
    for t in g.teams:
        if which in ("last", "final"): f[t] = st and st[-1][0] == t and size(st[-1]) == n
        elif which == "first": f[t] = st and st[0][0] == t and size(st[0]) == n
        else: f[t] = any(x[0] == t and (size(x) == n or (size(x) > n and which == "next" and False)) and x[3] >= lo and x[2] <= hi for x in st)
    hit = [x[2] for x in st if x[0] == k and size(x) == n]
    if len(hit) == 1: r.when.append((m.start(), hit[0]))
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{which} {n} straight {why}; was {[(x[0], size(x)) for x in st][-6:]}", w and w[3])


@rule(rf"\boutscored ⟨T:(\w+)⟩ (\d+)-(\d+)\b")
def outscored(r, m):
    g = r.g; k = g.other(m.group(1)) if m.group(1) in g.teams else None; a, b = int(m.group(2)), int(m.group(3)); w = window(r, m.start(), m.end())
    if not w: v = (g.score[k], g.score[g.other(k)]) == (a, b)
    else:
        i = round(w[0] // g.L); line = lambda t: (g.teams[t]["line"] + [0] * 6)[i]; v = (line(k), line(g.other(k))) == (a, b)
    put(r, m, v, f"outscored {a}-{b}", w and w[3])


@rule(rf"\b(?:scored|scoring|put up|had)(?: only| just)? {N}(?: points?| goals?| times)?(?= in the (first|second|third|fourth)\b|\s+after halftime)")
def period_points(r, m):
    g = r.g; k, who = r.subject(m.start()); n = val(m.group(1)); w = window(r, m.start(), m.end())
    if who is not None and r.s[:m.start()].rfind("⟨P") > r.s[:m.start()].rfind("⟨T"): return False
    if not w or not m.group(2): return False
    i = ORD[m.group(2).lower()] - 1; f = {t: (g.teams[t]["line"] + [0] * 6)[i] == n for t in g.teams}
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{n} in period {i + 1} {why}", w[3])


# ---- the model's numbers
PCT = r"(\d+(?:\.\d+)?)%"
@rule(rf"(>?)\b{PCT}")
def chance(r, m):
    g = r.g; a, b = m.start(), m.end(); near = r.s[max(0, a - 70):b + 45]; x = float(m.group(2)); k, _ = r.subject(a)
    aft = r.s[b:b + 70]; bef = r.s[max(0, a - 60):a]
    if re.search(r"offensive[- ]zone|zone time|of the time|of the game|the puck", near) and not re.search(r"chance|favorite|pick|before puck", near[45:]):
        z = {next((t for t, v in g.teams.items() if plain(str(n)).lower() in [plain(q).lower() for q in v["names"]]), None): p for n, p in (g.facts.get("offensive_zone_time_pct") or {}).items()}
        v, why = either(r, k, lambda t: (g.other(t) if re.search(r"% to $", r.s[:a]) else t) in z and abs(z[g.other(t) if re.search(r"% to $", r.s[:a]) else t] - x) < 1) if z else (DUNNO, "no zone time")
        mm = re.search(r"(?:had |held |spent )?(?:an estimated )?" + re.escape(m.group(0)) + r"(?: of)?(?: the)?(?: offensive[- ]zone time| zone time| time| game)?", r.s); put(r, mm or m, v, f"zone time {why}"); return
    if re.search(r"\b(?:shot|shooting|from (?:the field|three|deep)|field goal)", near) and g.sport == "nba" and not re.search("chance|replay|average", near):
        f = lambda t: abs(float(g.tstat(t, "fieldGoalPct") or -9) - x) < 1.01 or abs(float(g.tstat(t, "threePointFieldGoalPct") or -9) - x) < 1.01
        o = re.search(rf"to ⟨T:(\w+)⟩'?s? $", bef); v, why = either(r, o.group(1) if o else k, f); put(r, m, v, f"shooting percent {why}"); return
    if x in (0, 100): put(r, m, NO, "no win chance is 0% or 100% before the game is over"); return
    if not re.search(r"chance|favorite|pick|odds|to win|underdog|win|was at|peak|low|model|from|to", near): put(r, m, DUNNO, "percent of what"); return
    t2 = re.search(rf"(?:gave|had|have|gives|put) (?:the )?⟨T:(\w+)⟩(?:'s)?[^.;⟨]{{0,40}}$", r.s[:a]) or re.search(rf"⟨T:(\w+)⟩, (?:who|which) [^.;⟨]{{0,40}}$", r.s[:a]) or re.search(rf"⟨T:(\w+)⟩'s? [^.;⟨]{{0,60}}$", r.s[:a]); k = t2.group(1) if t2 else k
    aft1 = re.split(r"\d+%|[.;]", aft)[0]; bef1 = re.split(r"\d+%", bef)[-1]
    w = window(r, a, b); kinds = None
    if re.search(r"^ (?:\w+ ){0,5}?(?:before (?:tip|puck|kick|the game)|pregame|favorite|underdog|pick\b)", aft1): kinds = {"pregame"}
    elif re.search(r"replay|deserve|better chances|to win by our model", bef1 + aft1): kinds = {"deserve"}
    elif re.search(r"\bnever (?:\w+ ){0,4}(?:below|under)|bottomed|low(?:est)? point|\blowest\b|\bfell to\b(?! \d+% (?:pregame|before))|\blow was|\bat its lowest|at (?:the|its) low", bef1 + aft1): kinds = {"low"}
    elif re.search(r"peaked|best (?:win )?chance|\bnever (?:\w+ ){0,4}(?:above|better|higher)", bef1 + aft1): kinds = {"peak"}
    elif re.search(r"pregame|before (?:tip|puck|kick)", bef1): kinds = {"pregame"}
    have = [q for q in g.facts_pct if q[0] == k and kinds and q[2] in kinds]
    if kinds and kinds & {"low", "peak"} and not have: put(r, m, DUNNO, f"no {kinds} kept for {k}"); return
    if kinds == {"low"} and re.search(r"never|below|under", bef1 + aft1) and any(int(q[1]) == x for q in have): x = have[0][1]
    c = [q for q in g.facts_pct if q[0] == k and abs(q[1] - x) <= .61 and (q[2] in kinds if have else q[2] != "deserve")]
    p1 = re.search(r"(?:(?:with |had |have |has |gave |was |were |just |only |about |even |down to |fell to |dropped to |dropped below |never |fell |below |under |better |got |than |hit |peaked at |peak at |reached |reaching |bottomed out at |bottomed at |a |an |at |the |its |their |still |best |lowest |win |low |chance |chances |odds |point |of |to |in |our |model |by |from )+)$", r.s[:a]); a1 = p1.start() if p1 else a
    p2 = re.match(r"(?: (?:win|chance|chances|chance to win|to win|win chance|favorites?|underdogs?|pregame|pick|before|puck drop|tip|tipoff|tip-off|kickoff|the game|the|by our model|per our model|in our model|at its lowest|at its low point|then|low point|at|if the game were replayed|number|odds|a)\b)+", r.s[b:]); b1 = b + (p2.end() if p2 else 0)
    def out(v, why, sp=None): r.mark(a1, b1, v, why); r.pct += [(a, k, q[3], q[4]) for q in c if q[3]] if v is OK else []; (r.mark(sp[0], sp[1], v, "time words") if sp else None)
    if w and c and kinds != {"pregame"}:
        def hit(q):
            if q[3] is None: return None
            t = (g.span(q[3])[1] if q[3] <= g.n else g.n * g.L + g.otl) - (q[4] or 0) if q[3] else 0
            return w[0] - 3 <= t <= w[1] + 3
        h = [hit(q) for q in c]; out(OK if any(h) else DUNNO if None in h else NO, f"{x}% at that time; model has {[(q[2], q[3], q[4]) for q in c]}", w[3]); return
    if c: out(OK, "model number"); return
    pron = not re.search(TEAM, re.split(r"[;]", r.s[:a])[-1])      # "its win chance": whose?
    oth = [q for q in g.facts_pct if k and q[0] == g.other(k) and abs(q[1] - x) <= 1.0 and (not kinds or q[2] in kinds) and q[2] != "deserve"]
    out(DUNNO if oth and pron else NO if (oth or have) else DUNNO, f"{x}% for {k}: " + ("true of the other team" if oth else f"model says {have}" if have else "not among the numbers we kept"), w and w[3])


# ---- players
STATS = {"nba": {"points": "points", "point": "points", "rebounds": "rebounds", "boards": "rebounds", "assists": "assists", "blocks": "blocks", "steals": "steals", "turnovers": "turnovers", "offensive rebounds": "offensiveRebounds"},
         "nhl": {"goals": "goals", "goal": "goals", "assists": "assists", "assist": "assists", "saves": "saves", "shots": "shotsTotal", "points": "points", "hits": "hits"}, "nfl": {}}


def pstat(g, i, noun):
    k = STATS[g.sport].get(noun); 
    if noun == "offensive rebounds" and g.sport == "nba": k = "offensiveRebounds"
    v = g.stat(i, k) if k else None
    if g.sport == "nhl" and noun == "points" and v is None:
        a, b = g.stat(i, "goals"), g.stat(i, "assists"); v = int(a) + int(b) if a is not None and b is not None else None
    return None if v is None else int(T.num(v))


@rule(rf"(?<!of )(?<!on )(?<!all )(?<!last )(?<!next )(?<!first )(?<!straight )\b{N}(?: of (?:his|its|their) (\d+))? (offensive rebounds|points?|rebounds|boards|assists?|blocks|steals|turnovers|goals?|saves|shots|hits)\b(?! on goal| to | behind| run|-)", sports=("nba", "nhl"))
def line(r, m):
    g = r.g; n = val(m.group(1)); noun = m.group(3).lower(); pos = m.start(); k, who = r.subject(pos)
    seg = r.s[:pos]; lastp, lastt = seg.rfind("⟨P"), seg.rfind("⟨T"); tail = r.s[m.end():m.end() + 30]
    pf = re.match(r"\s*(?:from|by|for|behind) ⟨P:(\d+)⟩", tail); behind = None
    if pf: who = int(pf.group(1))
    elif lastp > lastt or (lastp >= 0 and re.search(r"(?:had|with|scored|finished|and|added|led|posted|,)\s*(?:the way )?(?:with )?(?:a (?:triple|double)-double with )?$", seg) and lastp > lastt): who = r.person(pos)
    elif who is None and lastt < 0 and r.ctx.get("who") is not None and re.match(r"\W*(?:he|his)\b", r.s, re.I): who = r.ctx["who"]
    else: who = None if lastt > lastp or lastp < 0 else who
    if m.group(2): put(r, m, DUNNO, "part of a total"); return
    if who is not None:
        got = pstat(g, who, noun); w = None
        if noun == "saves" and n in {x for x, _ in goalie(g, who)}: got = n
        if got is None: put(r, m, DUNNO, f"no {noun} for {g.names[who]}"); return
        if got != n:      # only part of the game?
            w = window(r, m.start(), m.end()); goals = g.sport == "nhl" and noun.startswith("goal")
            if w and goals: got = sum(1 for p in g.plays if p["pts"] and p["who"][:1] == [g.names[who]] and w[0] - 2 <= p["t"] <= w[1] + 2)
            elif w and noun.startswith("point") and g.sport == "nba": got = sum(p["pts"] for p in g.plays if p["pts"] and p["who"][:1] == [g.names[who]] and w[0] - 2 <= p["t"] <= w[1] + 2)
        put(r, m, got == n, f"{g.names[who]} {noun} {got}", w and w[3]); return
    tk = {"offensive rebounds": "offensiveRebounds", "rebounds": "totalRebounds", "boards": "totalRebounds", "assists": "assists", "turnovers": "totalTurnovers", "blocks": "blocks", "steals": "steals", "shots": "shotsTotal", "hits": "hits"}.get(noun)
    if tk and k and re.search(WHO, r.s[:pos]): put(r, m, DUNNO, f"{n} {noun}: whose?"); return
    if tk and k:
        alt = {t: {int(T.num(g.tstat(t, x))) for x in (tk, "turnovers" if noun == "turnovers" else tk) if g.tstat(t, x) is not None} for t in g.teams}
        v, why = either(r, k, lambda t: n in alt[t]); put(r, m, v, f"team {noun} {alt} {why}"); return
    if noun.startswith(("goal", "point")) and k and n in (g.score[k],) and not window(r, m.start(), m.end()): put(r, m, OK, "team total"); return
    put(r, m, DUNNO, f"{n} {noun}: whose?")


@rule(rf"\b(?:scored|had|led (?:⟨T:\w+⟩|them|the way)? ?with|finished with|with|added|for)(?: a (?:game|team|season)-high)? (\d+)(?= for| in(?! the)|[,.](?!\d)| to lead| and(?! led)| on|$)", sports=("nba",))
def scoredn(r, m):
    g = r.g; i = m.start(); lastp, lastt = r.s[:i].rfind("⟨P"), r.s[:i].rfind("⟨T")
    if lastp < 0 or (lastt > lastp and not re.match(r"led", m.group(0), re.I)): return False
    who = r.person(i); n = int(m.group(1)); put(r, m, pstat(g, who, "points") == n, f"{g.names[who]} points {pstat(g, who, 'points')}")


@rule(rf"⟨P:(\d+)⟩ (?:scored|had|scores) (?:a |the |two |his )?(once|twice|two|three|2|3|four)(?: goals| times)?\b(?! (?:point|reb|assist|of|late|free))", sports=("nhl",))
def twice(r, m):
    g = r.g; n = val(m.group(2)); w = window(r, m.start(), m.end()); got = [p["t"] for p in g.plays if p["pts"] and p["who"][:1] == [g.names[int(m.group(1))]] and p["p"] <= g.n + 1]
    k = sum(1 for t in got if not w or w[0] - 2 <= t <= w[1] + 2); put(r, m, k == n, f"{g.names[int(m.group(1))]} goals {k}", w and w[3])


def goalie(g, i):
    """{(saves, shots)} for a goalie: ESPN's, and the NHL's from our facts when close."""
    s, x = g.stat(i, "saves"), g.stat(i, "shotsAgainst"); out = set() if s is None else {(int(T.num(s)), int(T.num(x)))}
    for k in (g.facts.get("goalies") or {}).values():      # ours is the NHL's own count: when it is close to ESPN's, it is the one to match
        for q in k:
            if out and plain(q["name"]).split()[-1] == plain(g.names[i]).split()[-1] and abs(q["shots"] - max(out)[1]) <= 2: return {(q["saves"], q["shots"])}
    return out


@rule(rf"\b(?:allowed|saved|gave up|giving up) (?:about )?(\d+(?:\.\d+)?|two|three|four) (more|fewer) goals than (?:an average goalie would(?: have)?(?: on those shots)?|expected|average)", sports=("nhl",))
def gsax(r, m):
    g = r.g; who = r.person(m.start()); x = float(val(m.group(1)) if m.group(1).isalpha() else m.group(1)); sign = 1 if m.group(0).startswith("saved") else -1; k = r.subject(m.start())[0]
    q = [q["gsax"] for t in (g.facts.get("goalies") or {}).values() for q in t if who is not None and plain(q["name"]).split()[-1] == plain(g.names[who]).split()[-1]]
    if not q: put(r, m, DUNNO, "no goalie number kept"); return
    put(r, m, abs(sign * q[0] - x) <= (.006 if "." in m.group(1) else .5), f"goals saved {q[0]}")


@rule(rf"\b(?:stopped|saved|stopping|stops|allowed)(?: all)? (\d+)(?: (?:of|on|out of)(?: the)? (\d+))?(?: (?:shots|saves|of them))?(?: (?:he faced|on goal))?", sports=("nhl",))
def saves(r, m):
    g = r.g; who = r.person(m.start()); al = " all " in m.group(0) + " "; a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a if al else None
    if who is None or not re.search(WHO, r.s[:m.start()]): put(r, m, DUNNO, "which goalie"); return
    c = goalie(g, who)
    if not c: put(r, m, DUNNO, "not a goalie"); return
    v = any(x == a and (b is None or y == b) for x, y in c); near_miss(r, m, v, f"{g.names[who]} saves and shots {sorted(c)}", [(a, {x for x, _ in c})] + ([(b, {y for _, y in c})] if b else []))


@rule(rf"\bmade (\d+) saves(?: on (\d+) shots)?|'s? (\d+) saves", sports=("nhl",))
def saves2(r, m):
    g = r.g; who = r.person(m.start()); a = int(m.group(1) or m.group(3))
    if who is None: put(r, m, DUNNO, "which goalie"); return
    c = goalie(g, who); b = int(m.group(2)) if m.group(2) else None
    v = any(x == a and (b is None or y == b) for x, y in c) if c else DUNNO; near_miss(r, m, v, f"{g.names[who]} saves {sorted(c)}", c and [(a, {x for x, _ in c})])


@rule(rf"\b(?:playing |played |even )*without (?:both )?((?:⟨P:\d+⟩|⟨\?⟩|, | and | or )+)|((?:⟨P:\d+⟩|, | and )+) (?:(?:was|were) )?(?:both )?(?:listed )?out\b(?: for ⟨T:\w+⟩| before the game)?", sports=("nba", "nhl", "nfl"))
def without(r, m):
    g = r.g; ids = [int(i) for i in re.findall(WHO, m.group(0))]; put(r, m, all(not g.t["players"][g.names[i]]["played"] for i in ids) if ids and "⟨?⟩" not in m.group(0) else DUNNO, "did not play")


@rule(rf"\b(?:is|are|was|moved to|fell to|falls to|improved to|improve to|drop(?:ped)?(?: ⟨T:\w+⟩)? to|reach|to reach|now) (\d+-\d+(?:-\d+)?)\b(?! (?:against|lead|deficit|run|at|after|in|with|by|game|win|loss|overtime|shootout|score))|⟨T:\w+⟩ (?:is|are) (\d+-\d+)")
def recordis(r, m):
    if r.s[m.end():m.end() + 8] == " against": return False
    g = r.g; x = m.group(1) or m.group(2); mm = re.search(TEAM, m.group(0)); k = mm.group(1) if mm else r.subject(m.start())[0]
    ok = lambda t: T.LC.record(g.teams[t]["record"] or "") == T.LC.record(x)
    v, why = either(r, k, ok); put(r, m, v, f"record {g.teams.get(k, {}).get('record')} {why}")


@rule(rf"\b(?:scored|had|made|scoring) {N0} of (?:(?:its|their|his|the)(?: ⟨T:\w+⟩'?s?)? |⟨T:\w+⟩'?s? )(?:(?:game's )?(last|final|first)) {N0}(?: points?)?", sports=("nba",))
def shareof(r, m):
    g = r.g; k, _ = r.subject(m.start()); segp, segt = r.s[:m.start()].rfind("⟨P"), r.s[:m.start()].rfind("⟨T"); n, tot = val(m.group(1)), val(m.group(3)); both = bool(re.search(r"of the (?:game's )?(?:last|final|first)", m.group(0)))
    ev = [(p["pts"], p["team"], (p["who"] or [None])[0]) for p in g.plays if p["pts"]]; ev = ev if m.group(2) == "first" else ev[::-1]
    who = r.person(m.start()) if segp > segt else None; team = g.t["players"][g.names[who]]["team"] if who is not None else k; a = b = 0; v = NO
    for q in ev:
        if not both and q[1] != team: continue
        a += q[0]; b += q[0] if (q[2] == g.names[who] if who is not None else q[1] == k) else 0
        if a == tot: v = v or b == n
        if a > tot: break
    put(r, m, v, f"{n} of the {m.group(2)} {tot}")


# ---- hockey
def nhl_n(g, k, espn, fact):
    """The counts we accept: the NHL's own (in our facts) when it is within 2 of ESPN's, and ESPN's."""
    e = int(T.num(g.tstat(k, espn))); ours = next((v for n, v in (g.facts.get(fact) or {}).items() if plain(n).lower() in [plain(q).lower() for q in g.teams[k]["names"]]), None)
    return {int(ours)} if ours is not None and abs(int(ours) - e) <= 2 else {e}


def close(g, a, b):
    """The two feeds sometimes differ by a shot or two: that is a doubt, not an error."""
    return abs(a - b) <= 2


def near_miss(r, m, v, why, pairs):
    if v is NO and pairs and all(min(abs(x - y) for y in ys) <= 2 for x, ys in pairs): v, why = DUNNO, why + " (the feeds differ by a shot or two)"
    put(r, m, v, why)


def goals(g):
    return [p for p in g.plays if p["pts"] and p["p"] <= g.n + 1] if g.sport == "nhl" else []


@rule(rf"\b(?:out-?shot ⟨T:(\w+)⟩|(?:was|were) outshot|outshot them)(?:,)? (?:by )?(\d+)(?:-| to )(\d+)(?: on goal)?", sports=("nhl",))
def outshot(r, m):
    g = r.g; passive = "were outshot" in m.group(0) or "was outshot" in m.group(0); k = g.other(m.group(1)) if m.group(1) in g.teams else r.subject(m.start())[0]
    sh = lambda t: nhl_n(g, t, "shotsTotal", "shots_on_goal"); a, b = sorted((int(m.group(2)), int(m.group(3))), reverse=True); x, y = (b, a) if passive else (a, b); f = lambda t: x in sh(t) and y in sh(g.other(t))
    v, why = either(r, k, f); near_miss(r, m, v, f"shots {({t: sorted(sh(t)) for t in g.teams})} {why}", k and [(x, sh(k)), (y, sh(g.other(k)))])


@rule(rf"\boutshot (?:⟨T:(\w+)⟩|them)\b(?! \d)", sports=("nhl",))
def outshot0(r, m):
    g = r.g; k = g.other(m.group(1)) if m.group(1) in g.teams else r.subject(m.start())[0]; sh = lambda t: int(T.num(g.tstat(t, "shotsTotal")))
    v, why = either(r, k, lambda t: sh(t) > sh(g.other(t))); put(r, m, v, "outshot " + why)


@rule(rf"\b(?:had|took|fired|with) (\d+)(?: more)? shots(?: on goal)?(?: to (?:⟨T:\w+⟩'?s? )?(\d+))?", sports=("nhl",))
def shots(r, m):
    g = r.g; k, _ = r.subject(m.start()); sh = lambda t: nhl_n(g, t, "shotsTotal", "shots_on_goal"); n = int(m.group(1)); more = " more " in m.group(0); o = int(m.group(2)) if m.group(2) else None
    f = (lambda t: any(a - b == n for a in sh(t) for b in sh(g.other(t)))) if more else lambda t: n in sh(t) and (o is None or o in sh(g.other(t)))
    v, why = either(r, k, f); near_miss(r, m, v, f"shots {({t: sorted(sh(t)) for t in g.teams})} {why}", k and ([(n + min(sh(g.other(k))), sh(k))] if more else [(n, sh(k))] + ([(o, sh(g.other(k)))] if o is not None else [])))


@rule(rf"\bscored (?:{N}|(\d+) goals?) (?:goals? )?on (?:just |only )?(\d+) shots", sports=("nhl",))
def scoredon(r, m):
    g = r.g; k, _ = r.subject(m.start()); n = val(m.group(1) or m.group(2)); s = int(m.group(3)); v, why = either(r, k, lambda t: g.score[t] == n and s in nhl_n(g, t, "shotsTotal", "shots_on_goal")); near_miss(r, m, v, "goals on shots " + why, k and g.score[k] == n and [(s, nhl_n(g, k, "shotsTotal", "shots_on_goal"))])


@rule(rf"\b(?:won|winning) (?:the )?(?:battle )?(?:(\d+) faceoffs? to (\d+)|faceoffs (\d+)-(\d+)|(\d+)-(\d+) on faceoffs)", sports=("nhl",))
def faceoffs(r, m):
    g = r.g; a, b = [int(x) for x in m.groups() if x]; k, _ = r.subject(m.start()); fo = lambda t: int(T.num(g.tstat(t, "faceoffsWon")))
    ours = {plain(k_).lower(): v for k_, v in (g.facts.get("faceoffs_won") or {}).items()}; mine = lambda t: next((v for n, v in ours.items() if n in [plain(q).lower() for q in g.teams[t]["names"]]), None)
    v, why = either(r, k, lambda t: (mine(t), mine(g.other(t))) == (a, b) if mine(t) is not None else (fo(t), fo(g.other(t))) == (a, b)); put(r, m, v, f"faceoffs {({t: fo(t) for t in g.teams})} {why}")


@rule(rf"⟨P:(\d+)⟩(?:'s [^.;⟨]{{0,40}}goal)?(?: then| later| still)? (tied it|won it|ended it|got the winner|scored the winner|scored the (?:overtime|game|OT)[- ]winner|tied the game|ties it)(?: up)?(?: (?:for|at) (?:⟨T:\w+⟩|\d+-\d+))?(?: (?:(\d+):(\d\d)|(\d+) seconds) into overtime| in overtime| (\d+) seconds later| seconds later)?", sports=("nhl",))
def winner(r, m):
    g = r.g; name = g.names[int(m.group(1))]; G = goals(g); tie = "tie" in m.group(2); prev = (0, 0); hit = None; w = window(r, m.start(), m.end())
    for i, p in enumerate(G):
        me = p["who"][:1] == [name]
        if tie and me and p["h"] == p["a"]: hit = p
        prev = (p["h"], p["a"])
    if not tie:
        wk = g.win; lo = g.score[g.lose]; gw = next((p for p in G if (p["h"] if wk == g.home else p["a"]) == lo + 1), None); hit = gw if gw and gw["who"][:1] == [name] else None
    v = bool(hit); why = f"{name} {'tying' if tie else 'winning'} goal"
    if hit and "overtime" in m.group(0): v = hit["p"] > g.n
    if hit and (m.group(3) or m.group(5)):
        s = int(m.group(3)) * 60 + int(m.group(4)) if m.group(3) else int(m.group(5)); v = v and abs(hit["t"] - g.n * g.L - s) <= 1; why += f" {hit['t'] - g.n * g.L}s into overtime"
    if hit and m.group(6): v = DUNNO
    if hit and w and not re.search("overtime|later", m.group(0)): v = v and w[0] - 3 <= hit["t"] <= w[1] + 3
    put(r, m, v, why, w and w[3])


@rule(r"\b(?:won|win|wins|lost|loss|beat ⟨T:\w+⟩|victory|decided)(?: it| the game| the puck battle)?(?: \d+-\d+)? in (?:a |the )?(overtime|OT|shootout)\b|\bwon (?:the|a) shootout\b")
def inot(r, m):
    g = r.g; so = "shootout" in m.group(0).lower(); v = g.t["so"] if so else g.t["ot"] and not g.t["so"]; k = r.subject(m.start())[0]; w = m.group(0).lower()
    side = g.lose if w.startswith(("lost", "loss")) else g.win if w.startswith(("won", "win", "beat", "victory")) else None
    put(r, m, v and (side is None or k in (side, None)), "overtime or shootout, " + str(side))


@rule(rf"\b(?:won|(?:came back|went on|rallied|enough) to win|the win|beat ⟨T:\w+⟩|still won|won it|won the game|came back to win|held on|still lost|lost|pulled away|came back to win)\b(?!:| \d| (?:a|an|his|the) (?:fumble|ball|interception|challenge|lead|phase)| \w+ (?:face|draws)| the (?:face|expect|chance|shot|third|second|first|fourth)| faceoffs| by| 4\d| all| in a| chance| percent)")
def won(r, m):
    g = r.g; k, _ = r.subject(m.start()); w = m.group(0).lower(); side = g.lose if "lost" in w else g.win
    if k is None: return False
    v = k == side; why = f"{side} is that side"
    if "came back" in w: v = v and any(g.lead(g.win, s) < 0 for s in g.steps)
    put(r, m, v, why)


@rule(rf"\bshut ?out\b|\bshutout\b|\bnever scored\b", sports=("nhl", "nfl"))
def shutout(r, m):
    if r.s[m.end():].startswith(" again"): return False
    put(r, m, r.g.score[r.g.lose] == 0 and (m.group(0).lower() != "never scored" or r.subject(m.start())[0] == r.g.lose), "shutout")


@rule(rf"\b(?:into an empty net|empty-net(?:ter| goal)s?)\b", sports=("nhl",))
def empty(r, m): put(r, m, DUNNO if not any(p.get("empty") for p in goals(r.g)) else OK, "empty net")


@rule(rf"\b(\d+) goals? (?:came )?on the power play|\bon (\d+) of (?:its|their) (\d+) power plays\b|\bhad (\d+) power plays without a goal\b", sports=("nhl",))
def pp(r, m):
    g = r.g; k, _ = r.subject(m.start()); G = lambda t: int(T.num(g.tstat(t, "powerPlayGoals"))); O = lambda t: int(T.num(g.tstat(t, "powerPlayOpportunities"))); a = [int(x) for x in m.groups() if x]
    f = (lambda t: G(t) == a[0]) if m.group(1) else (lambda t: G(t) == a[0] and O(t) == a[1]) if m.group(2) else (lambda t: G(t) == 0 and O(t) == a[0])
    ours = {t: by_name(g, t, g.facts.get("power_plays_goals")) for t in g.teams}; mism = any(o and [int(x) for x in re.findall(r"\d+", str(o))][:2] != [O(t), G(t)] for t, o in ours.items())
    v, why = either(r, k, f); put(r, m, DUNNO if v is NO and mism else v, f"power play {({t: (G(t), O(t)) for t in g.teams})}, ours {ours} {why}")


# ---- football
def nfl_stat(g, i, *k):
    v = g.stat(i, *k); return None if v is None else v


@rule(rf"⟨P:(\d+)⟩(?:'s| also)? (?:threw|passed|completed|went|ran|rushed|caught|had|has|added)(?: for| only| just| at least)*(?: another)? (\d+) (?:(?:receiving |rushing |passing )?yards?|passes?|catches)", sports=("nfl",))
def yards(r, m):
    g = r.g; i = int(m.group(1)); n = int(m.group(2)); w = m.group(0)
    if re.search("passes|catches", w): v = nfl_stat(g, i, "receiving.receptions"); why = "catches"
    elif re.search("threw|passed|passing", w): v = nfl_stat(g, i, "passing.passingYards"); why = "passing yards"
    elif re.search("ran|rushed|rushing", w): v = nfl_stat(g, i, "rushing.rushingYards"); why = "rushing yards"
    elif re.search("receiving|caught", w): v = nfl_stat(g, i, "receiving.receivingYards"); why = "receiving yards"
    else: v = None; why = "which yards"
    put(r, m, DUNNO if v is None else int(T.num(v)) == n, f"{g.names[i]} {why} {v}")


@rule(rf"\b(threw|ran for|caught|scored)(?: for)? {N}(?: more)? (?:touchdowns?|TDs?|scores)(?: passes)?", sports=("nfl",))
def tds(r, m):
    g = r.g; k, i = who_or_team(r, m.start()); n = val(m.group(2)); w = m.group(1).lower()
    if i is None and k and w == "scored" and not window(r, m.start(), m.end()): t_ = sum(1 for _, q, p, *_ in g.scoring() if q == k and p == 6); put(r, m, t_ == n, f"{k} touchdowns {t_}"); return
    if i is None or window(r, m.start(), m.end()) or re.search(r"\bthen\b|before|after", r.s): put(r, m, DUNNO, "who"); return
    get = lambda k: int(T.num(nfl_stat(g, i, k) or 0)); v = get("passing.passingTouchdowns") if w == "threw" else get("rushing.rushingTouchdowns") if w == "ran for" else get("receiving.receivingTouchdowns") if w == "caught" else get("rushing.rushingTouchdowns") + get("receiving.receivingTouchdowns")
    put(r, m, v == n, f"{g.names[i]} touchdowns {v}")


# ---------- more ways of telling it ----------
def after_that(r, pos):
    """The moment "then" or "after that" points back to: the last timed claim before it, here or in the sentence before."""
    t = [t for a, t in r.when if a < pos]
    return t[-1] if t else r.ctx.get("t")


def tally(g, team=None, who=None, lo=-1, hi=1e9):
    """Scoring by a team or a player between two moments: [(time, points, play)]"""
    if g.sport == "nfl": return [(t, p, None) for t, k, p, *_ in g.scoring() if k == team and lo <= t <= hi and p > 1]
    return [(p["t"], p["pts"], p) for p in g.plays if p["pts"] and p["p"] <= g.n + (1 if g.sport == "nhl" else 9) and lo <= p["t"] <= hi and (p["who"][:1] == [g.names[who]] if who is not None else p["team"] == team)]


def who_or_team(r, pos):
    seg = r.s[:pos]; a, b = seg.rfind("⟨P"), seg.rfind("⟨T")
    if a > b: return None, r.person(pos)
    if a < 0 and b < 0 and re.match(r"(?:then )?(?:he|his)\b", r.s, re.I): return None, r.ctx.get("who")
    return r.subject(pos)[0], None


NG = r"(once|twice|two|three|four|five|six|seven|eight|nine|ten|\d+)"
@rule(rf"\b(?:scored|scoring|scores|got|had|opened with)(?: (?:only|just|the (?:game's )?(next|last|first|final)|all))? {NG}(?: (?:straight|unanswered|consecutive))?(?: (?:short-?handed|power[- ]play|empty[- ]net)(?= goals?\b))?(?: (?:of (?:its|their|the)(?: ⟨T:\w+⟩)? )?(?:goals?|times?))?(?: in a row)?(?: (?:after that|for ⟨T:\w+⟩|into an empty net))*(?! (?:points?|yards|touch|field|assist|shots|power|reb|of|late|threes|minutes|seconds|turn|more|giveaway|take|different|\d)|[-.%:]\d)", sports=("nhl",))
def nscored(r, m):
    g = r.g; txt = m.group(0).lower(); n = val(m.group(2)); which = (m.group(1) or "").lower(); k, who = who_or_team(r, m.start()); w = window(r, m.start(), m.end())
    if k is None and who is None: return False
    if m.group(2).isdigit() and "goal" not in txt and "scor" not in txt: return False
    lo, hi = (w[0], w[1]) if w else (-1, 1e9); after = "after that" in txt or re.search(r"\bthen (?:\w+ )?$", r.s[:m.start()], re.I) or (r.s[:m.start()].lower().startswith("then"))
    t0 = after_that(r, m.start()); row = re.search("straight|unanswered|consecutive|in a row", txt)
    def ok(k, who):
        if row or which in ("next", "last", "final", "first"):
            st = streaks(g); size = lambda x: x[4]
            if which in ("last", "final"): return st[-1][0] == k and st[-1][4] == n
            if which == "first": return st[0][0] == k and st[0][4] == n
            return any(x[0] == k and x[4] == n and (not after or t0 is None or x[2] >= t0 - 2) and x[3] >= lo and x[2] <= hi for x in st)
        q = tally(g, k, who, max(lo, t0 if after and t0 is not None else -1), hi)
        if "empty" in txt: q = [x for x in q if x[2].get("empty")]
        if re.search("short-?handed", txt): q = [x for x in q if "Short" in (x[2].get("strength") or "")]
        if re.search("power[- ]play", txt): q = [x for x in q if "Power" in (x[2].get("strength") or "")]
        if after and t0 is None: return None
        return len(q) == n
    near = re.match(r" in (?:(\d+) seconds|(\d+):(\d\d))\b", r.s[m.end():]); a = ok(k, who)
    if near:
        d = int(near.group(1)) if near.group(1) else int(near.group(2)) * 60 + int(near.group(3)); q = [x[0] for x in tally(g, k, who) if not (after and t0 is not None) or x[0] >= t0 - 1]; a = any(abs(q[i + n - 1] - q[i] - d) <= 1 for i in range(len(q) - n + 1)); r.mark(m.end(), m.end() + near.end(), a, f"{n} in {d}s")
    why = f"goals by {k or g.names[who]}: {[int(x[0]) for x in tally(g, k, who)]}"
    if a is False and k and ok(g.other(k), None): why += "; true of the other team"
    if a and w: r.when.append((m.start(), hi if w[2] else lo))
    put(r, m, a, why, w and w[3])
    if a and after:
        for q in re.finditer(r"\bthen\b", r.s[:m.start()], re.I): r.mark(q.start(), q.end(), OK, "in that order")


@rule(rf"⟨P:(\d+)⟩(?: also| led ⟨T:\w+⟩ with)? (?:had|scored|added|finished with|with) (?:an? |{NG} )(goals?|assists?|points)(?:(?: and|,) (?:an? |{NG} )(goals?|assists?))?", sports=("nhl",))
def goalassist(r, m):
    g = r.g; i = int(m.group(1)); a = val(m.group(2)) if m.group(2) else 1; v = pstat(g, i, m.group(3).lower()) == a
    if m.group(5): v = v and pstat(g, i, m.group(5).lower()) == (val(m.group(4)) if m.group(4) else 1)
    w = window(r, m.start(), m.end()); put(r, m, v if not w or not v else DUNNO, f"{g.names[i]} {pstat(g, i, 'goals')} goals, {pstat(g, i, 'assists')} assists")


@rule(rf"\b(?:stopped|saved|stopping|made)(?: all| every one of)? (\d+)(?: (?:of|on|out of)(?: the| its| his)? (\d+))?(?: ⟨T:\w+⟩)?(?: (?:shots|saves))?(?: (?:he faced|on goal|it faced))?(?! more)", sports=("nhl",))
def saves3(r, m):
    g = r.g; al = " all " in m.group(0); a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a if al else None
    if any(r.used[i] for i in range(m.start(), m.end())): return False
    who = r.person(m.start()); c = goalie(g, who) if who is not None else set()
    if not c: put(r, m, DUNNO, "which goalie"); return
    near_miss(r, m, any(x == a and (b is None or y == b) for x, y in c), f"{g.names[who]} {sorted(c)}", [(a, {x for x, _ in c})] + ([(b, {y for _, y in c})] if b else []))


def by_name(g, k, d):
    return next((v for n, v in (d or {}).items() if plain(n).lower() in [plain(q).lower() for q in g.teams[k]["names"]]), None)


@rule(rf"\b(?:won|led)? ?(?:the )?expected[- ]goals(?: battle| count)?,? (\d+\.\d+)(?: to |-)(\d+\.\d+)", sports=("nhl",))
def xgb(r, m):
    g = r.g; k, _ = r.subject(m.start()); a, b = float(m.group(1)), float(m.group(2)); f = lambda t: any(by_name(g, t, x) is not None and abs(by_name(g, t, x) - a) < .011 and abs(by_name(g, g.other(t), x) - b) < .011 for x in (g.facts.get("xg_all"), g.facts.get("xg_5v5")))
    v, why = either(r, k, f) if g.facts.get("xg_all") else (DUNNO, "no xG kept"); put(r, m, v, f"expected goals {g.facts.get('xg_all')} {why}")


@rule(r"\b(?:had |with |got )?(\d+\.\d+) expected goals(?: \(xG\))? to (?:⟨T:\w+⟩'?s? )?(\d+\.\d+)", sports=("nhl",), first=True)
def xgc(r, m): xgb(r, m)


@rule(r"\b(?:had |got |created |having |with )?(?:the |more and )?(?:slightly |much |far )?better (5-on-5 )?(?:shot |scoring )?chances(?: at 5-on-5)?|\bahead on chances at 5-on-5", sports=("nhl",))
def better(r, m):
    g = r.g; k, _ = r.subject(m.start()); f5 = "5-on-5" in m.group(0); x = g.facts.get("xg_5v5") if f5 else g.facts.get("xg_all")
    if not x or k is None: put(r, m, DUNNO, "no xG kept"); return
    d = (by_name(g, k, x) or 0) - (by_name(g, g.other(k), x) or 0); dw = by_name(g, k, g.facts.get("deserve_to_win_pct"))
    put(r, m, d > 0, f"expected goals {x}, deserved to win {dw}")


@rule(r"\bhad (?:more|fewer) (?:unblocked shot attempts|shots(?: on goal)?)(?:,? (\d+)(?:-| to )(\d+))?", sports=("nhl",))
def moreshots(r, m):
    g = r.g; k, _ = r.subject(m.start()); un = "unblocked" in m.group(0); sign = 1 if "more" in m.group(0) else -1
    n = (lambda t: {by_name(g, t, g.facts.get("unblocked_shots")) or -99}) if un else (lambda t: nhl_n(g, t, "shotsTotal", "shots_on_goal")); a = [int(x) for x in m.groups() if x]
    if un and not g.facts.get("unblocked_shots"): put(r, m, DUNNO, "no unblocked shots kept"); return
    v, why = either(r, k, lambda t: sign * (max(n(t)) - max(n(g.other(t)))) > 0 and (not a or (a[0] in n(t) and a[1] in n(g.other(t))))); put(r, m, v, f"shots {({t: n(t) for t in g.teams})} {why}")


@rule(rf"⟨T:(\w+)⟩(?: \w+)? (?:tied it|tied the game|tied things)(?: up)?(?! (?:at )?\d)(?: both times)?", sports=("nhl", "nba", "nfl"))
def tiedit(r, m):
    g = r.g; w = window(r, m.start(), m.end()); lo, hi = (w[0], w[1]) if w else (-1, 1e9); q = [t for t, k, p, a, b in g.scoring() if k == m.group(1) and b[1] == b[2] and lo <= t <= hi]
    if q: r.when.append((m.start(), q[-1]))
    put(r, m, len(q) >= (2 if "both" in m.group(0) else 1), f"tied at {q}", w and w[3])


@rule(rf"\b(?:won|win|wins)(?: it| the game)?(?: \d+-\d+)?(?: in overtime)? (?:on|when|behind) ⟨P:(\d+)⟩'s? (?:(overtime|first-period|second-period|third-period|power-play|late) )*(?:goal|winner)(?: in (?:overtime|the third|the second|the first))?|⟨P:(\d+)⟩'s? (?:(overtime|third-period|second-period|power-play) )?(?:goal|winner) (?:won it|was the winner|was the difference)", sports=("nhl",))
def wonon(r, m):
    g = r.g; i = int(m.group(1) or m.group(3)); G = goals(g); lo = g.score[g.lose]; gw = next((p for p in G if (p["h"] if g.win == g.home else p["a"]) == lo + 1), None); t = m.group(0)
    v = bool(gw) and gw["who"][:1] == [g.names[i]]
    if v and "overtime" in t: v = gw["p"] > g.n
    for w, p in (("first", 1), ("second", 2), ("third", 3)):
        if v and w in t: v = gw["p"] == p
    if v and "power-play" in t: v = "Power" in (gw.get("strength") or "")
    put(r, m, v, f"winner by {gw and gw['who'][:1]}")


@rule(rf"⟨P:(\d+)⟩(?:'s| scored) (?:an? |the )?(?:(\w+)-period |late |early )?(?:(power[- ]play|empty[- ]net|shorthanded|overtime) )?(goals?|empty-netter|winner|overtime winner)\b(?! (?:won|and|total))", sports=("nhl",))
def hisgoal(r, m):
    g = r.g; i = int(m.group(1)); w = window(r, m.start(), m.end()); lo, hi = (w[0], w[1]) if w else (-1, 1e9); q = tally(g, None, i, lo, hi); t = m.group(0).lower()
    if "power" in t: q = [x for x in q if "Power" in (x[2].get("strength") or "")]
    if "empty" in t: q = [x for x in q if x[2].get("empty")]
    if "shorthanded" in t: q = [x for x in q if "Short" in (x[2].get("strength") or "")]
    if "overtime" in t: q = [x for x in q if x[2]["p"] > g.n]
    if q: r.when.append((m.start(), q[0][0]))
    put(r, m, bool(q), f"{g.names[i]} goals {[int(x[0]) for x in tally(g, None, i)]}", w and w[3])


@rule(rf"⟨P:(\d+)⟩ scored(?: (\d+):(\d\d) into overtime| (\d+) seconds into overtime| in overtime)", sports=("nhl",))
def otgoal(r, m):
    g = r.g; q = [x for x in tally(g, None, int(m.group(1))) if x[2]["p"] > g.n]; s = int(m.group(2)) * 60 + int(m.group(3)) if m.group(2) else int(m.group(4)) if m.group(4) else None
    put(r, m, bool(q) and (s is None or abs(q[0][0] - g.n * g.L - s) <= 1), f"overtime goal {q and q[0][0] - g.n * g.L}")


# ---- basketball
@rule(rf"⟨P:(\d+)⟩ (?:led (?:the )?(?:⟨T:\w+⟩|them|the way|everyone|all scorers)(?: with)?|finished with|poured in|dropped|had|scored|added) (?:a game-high |a team-high )?(\d+)(?: points)?(?=[ ,.]|$)(?! (?:reb|ass|of|sec|min|thr|blo|ste|turn))", sports=("nba",))
def ptsof(r, m):
    g = r.g; i = int(m.group(1)); n = int(m.group(2)); w = window(r, m.start(), m.end()); got = pstat(g, i, "points"); t = m.group(0)
    if w and got != n:
        q = sum(x[1] for x in tally(g, None, i, w[0], w[1])); put(r, m, q == n, f"{g.names[i]} {q} points then", w[3]); return
    v = got == n; team = g.t["players"][g.names[i]]["team"]; pts = lambda j: pstat(g, j, "points") or 0
    if v and re.search("led|team-high", t): v = n >= max(pts(j) for j, nm in enumerate(g.names) if g.t["players"][nm]["team"] == team)
    if v and re.search("game-high|all scorers", t): v = n >= max(pts(j) for j in range(len(g.names)))
    put(r, m, v, f"{g.names[i]} points {got}")


@rule(rf"\bscored {N0} of (?:his|⟨P:\d+⟩'s?) {N0}(?: points)?", sports=("nba",))
def ofhis(r, m):
    g = r.g; i = r.person(m.end()); w = window(r, m.start(), m.end())
    if i is None or not w: put(r, m, DUNNO, "when"); return
    q = sum(x[1] for x in tally(g, None, i, w[0], w[1])); put(r, m, q == val(m.group(1)) and pstat(g, i, "points") == val(m.group(2)), f"{g.names[i]} {q} then, {pstat(g, i, 'points')} in all", w[3])


@rule(rf"\b(?:grabbed|had|with|and|on) (\d+) (offensive rebounds|rebounds|assists|turnovers|steals|blocks) to (?:(?:the )?⟨T:\w+⟩'?s? )?(\d+)", sports=("nba",))
def teamto(r, m):
    g = r.g; k, who = r.subject(m.start()); noun = m.group(2); a, b = int(m.group(1)), int(m.group(3)); K = {"offensive rebounds": ["offensiveRebounds"], "rebounds": ["totalRebounds"], "assists": ["assists"], "turnovers": ["totalTurnovers", "turnovers"], "steals": ["steals"], "blocks": ["blocks"]}[noun]
    f = lambda t: any(g.tstat(t, x) is not None and int(T.num(g.tstat(t, x))) == a and int(T.num(g.tstat(g.other(t), x))) == b for x in K)
    v, why = either(r, k, f); put(r, m, v, f"team {noun} {({t: [g.tstat(t, x) for x in K] for t in g.teams})} {why}")


@rule(rf"\b(?:hit|made|makes|had|with) {N0} (threes|3-pointers|three-pointers|free throws)\b", sports=("nba",))
def threes(r, m):
    g = r.g; k, who = who_or_team(r, m.start()); n = val(m.group(1)); w = window(r, m.start(), m.end()); ft = "free" in m.group(2); lo, hi = (w[0], w[1]) if w else (-1, 1e9)
    q = [x for x in tally(g, k, who, lo, hi) if (x[1] == 1 if ft else x[1] == 3)]; put(r, m, len(q) == n, f"{len(q)} made", w and w[3])


@rule(rf"\bcame back from (?:down )?{N0} (?:goals? down|down|points down|points|back)\b|\b(?:overcame|erased) an? {N0}[- ]point (?:deficit|hole)", sports=("nba", "nhl", "nfl"))
def comeback(r, m):
    g = r.g; n = val(m.group(1) or m.group(2)); k, _ = r.subject(m.start()); f = {}
    for t in g.teams: f[t] = any(-g.lead(t, s) == n for s in g.steps); sp = None
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"down {n} {why}", sp)


@rule(rf"\b(?:trailed|led)\b(?=,? (?:in|early|late|at|most|entering|after)\b)(?! by)", sports=("nba", "nhl", "nfl"))
def trailedthen(r, m):
    g = r.g; k, _ = r.subject(m.start()); sign = -1 if m.group(0) == "trailed" else 1; w = window(r, m.start(), m.end())
    if re.search(r"never $", r.s[:m.start()]) or not w: return False
    f = {}
    for t in g.teams: f[t], sp = timed(r, m, lambda s: sign * g.lead(t, s) > 0)
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{m.group(0)} {why}", sp)


@rule(r"\bnever (trailed|led|had the lead)(?= after| in the)", sports=("nba", "nhl", "nfl"))
def neverin(r, m):
    g = r.g; k, _ = r.subject(m.start()); w = window(r, m.start(), m.end()); sign = 1 if m.group(1) != "trailed" else -1
    if not w or not k: put(r, m, DUNNO, "when"); return
    lo, hi = (w[1], g.end + 1) if re.match(r" after", r.s[m.end():]) else (w[0], w[1]); f = {t: not any(sign * g.lead(t, s) > 0 for s in g.during(lo, hi)[(1 if False else 0):]) for t in g.teams}
    v, why = either(r, k, f.get); put(r, m, v, f"never {m.group(1)} then {why}", w[3])


# ---- football
def nflsum(g, k, key): return int(sum(T.num(p["stats"].get(key) or 0) for p in g.t["players"].values() if p["team"] == k))


@rule(rf"⟨P:(\d+)⟩ (threw|completed|went|caught|ran|rushed)(?: for)?(?: just| only)? (\d+)(?: of | for )?(?:his )?(\d+)?(?: passes| times| yards| receptions)?(?: for (\d+) yards)?(?:(?:,| and| with) {NG} (touchdowns?|interceptions?|picks?|TDs?))?", sports=("nfl",))
def qbline(r, m):
    g = r.g; i = int(m.group(1)); st = g.t["players"][g.names[i]]["stats"]; w = m.group(2); num = lambda k: int(T.num(st[k])) if k in st else None; a = int(m.group(3)); b = int(m.group(4)) if m.group(4) else None; y = int(m.group(5)) if m.group(5) else None; t = m.group(0); ok = []
    if any(r.used[x] for x in range(m.start(), m.end()) if r.s[x].isdigit() and not in_tag(r.s, x)): return False
    if w in ("completed", "went") or (w == "threw" and b): c = str(st.get("passing.completions/passingAttempts") or "").replace("-", "/").split("/"); ok.append(len(c) == 2 and int(c[0]) == a and (b is None or int(c[1]) == b))
    elif w == "threw": ok.append("yard" in t and num("passing.passingYards") == a)
    elif w == "caught": ok.append(num("receiving.receptions") == a)
    else: ok.append((num("rushing.rushingAttempts") if "times" in t else num("rushing.rushingYards")) == a)
    if y is not None: ok.append(num({"caught": "receiving.receivingYards", "ran": "rushing.rushingYards", "rushed": "rushing.rushingYards"}.get(w, "passing.passingYards")) == y)
    if m.group(6):
        n = val(m.group(6)); q = m.group(7).lower(); base = {"caught": "receiving.receiving", "ran": "rushing.rushing", "rushed": "rushing.rushing"}.get(w, "passing.passing")
        ok.append((num("passing.interceptions") if q.startswith(("int", "pick")) else num(base + "Touchdowns")) == n)
    put(r, m, all(ok), f"{g.names[i]} {({k: v for k, v in st.items() if k.split('.')[0] in ('passing', 'rushing', 'receiving')})}")


@rule(rf"⟨P:(\d+)⟩ (threw|ran for|caught|rushed for|scored)(?: for)? (?:an? |{NG} )?(?:more )?(touchdowns?|interceptions?|picks|scores|TDs?)(?: passes| pass| catches| runs)?", sports=("nfl",))
def tdsof(r, m):
    g = r.g; i = int(m.group(1)); n = val(m.group(3)) if m.group(3) else 1; w = m.group(2); st = g.t["players"][g.names[i]]["stats"]; num = lambda k: int(T.num(st.get(k) or 0)); win = window(r, m.start(), m.end())
    got = num("passing.interceptions") if m.group(4).startswith(("int", "pick")) else num("passing.passingTouchdowns") if w == "threw" else num("rushing.rushingTouchdowns") if w in ("ran for", "rushed for") else num("receiving.receivingTouchdowns") if w == "caught" else num("rushing.rushingTouchdowns") + num("receiving.receivingTouchdowns")
    if not win and got > n and re.search(r"\bthen\b|before|after", r.s): put(r, m, DUNNO, "when"); return
    if win and got != n:
        q = [p for p in g.plays if p["pts"] and win[0] <= p["t"] <= win[1] and g.names[i].split()[-1] in " ".join(p.get("names") or [])]; put(r, m, DUNNO if len(q) != n else OK, f"{len(q)} scores then", win[3]); return
    put(r, m, got == n if m.group(3) else got >= 1, f"{g.names[i]} {got}")


@rule(rf"\bnever reached the end zone\b|\b(?:without|did not score) a touchdown\b", sports=("nfl",))
def noendzone(r, m):
    g = r.g; k, _ = r.subject(m.start()); f = lambda t: not any(q == t and p >= 6 for _, q, p, *_ in g.scoring()); v, why = either(r, k, f) if k else (DUNNO, "who"); put(r, m, v, "touchdowns " + why)


@rule(rf"\b(?:kicked|made|scored|settled for)(?: only| just)? {NG} field goals\b", sports=("nfl",))
def fgs(r, m):
    g = r.g; k, who = who_or_team(r, m.start()); k = k or (g.t["players"][g.names[who]]["team"] if who is not None else None); n = sum(1 for _, q, p, *_ in g.scoring() if q == k and p == 3); w = window(r, m.start(), m.end())
    put(r, m, (n == val(m.group(1))) if not w else DUNNO, f"{k} field goals {n}")


@rule(rf"\b(?:sacked (?:⟨[PT]:\w+⟩ )?{NG}(?: times)?|had {NG} sacks)\b", sports=("nfl",))
def sacks(r, m):
    g = r.g; k, _ = r.subject(m.start()); n = val(m.group(1) or m.group(2)); c = lambda t: sum(1 for p in g.plays if p.get("sack") and p["team"] == g.other(t)); passive = m.start() == 0 or bool(re.search(r"\b(?:was|were|got) $", r.s[:m.start()]))
    v, why = either(r, k, lambda t: c(g.other(t) if passive else t) == n); put(r, m, v, f"sacks {({t: c(t) for t in g.teams})} {why}")


@rule(rf"\bintercepted {NG} passes\b|\bpicked off {NG}(?: passes| times)?\b|\bpicked (?:him|⟨P:\d+⟩) off (twice|\w+ times)\b", sports=("nfl",))
def ints(r, m):
    g = r.g; x = (m.group(1) or m.group(2) or m.group(3)).split()[0]
    if x not in WORDS and not x.isdigit(): return False
    k, who = who_or_team(r, m.start())
    if who is not None: v = g.stat(who, "interceptions.interceptions"); put(r, m, DUNNO if v is None else int(T.num(v)) == val(x), f"{g.names[who]} interceptions {v}"); return
    c = lambda t: nflsum(g, g.other(t), "passing.interceptions"); v, why = either(r, k, lambda t: c(t) == val(x)); put(r, m, v, f"interceptions {({t: c(t) for t in g.teams})} {why}")


@rule(rf"\bbiggest swing(?: of the game| in win chance)? was (?:an? |the )?([^.;]+)", sports=("nfl",))
def swing(r, m):
    """Our model's own biggest swing: the play named has to be the one with the largest move on the graphic."""
    g = r.g; q = g.facts.get("turning") or []
    if not q: put(r, m, DUNNO, "no swings kept"); return
    top = max(q, key=lambda x: abs(x[3])); d = plain(top[1]).lower(); words = show(m.group(1), g).lower(); nums = re.findall(r"\b(\d+)-yard", words); names = [w for w in re.findall(r"\b[A-Z][\w'-]+", show(m.group(1), g)) if len(w) > 3]
    if (nums and all(n in d for n in nums)) and names and any(plain(n).lower().split("'")[0] in d for n in names): r.mark(m.start(), m.end(), OK, f"biggest swing {top[:2]}")
    else: r.mark(m.start(), m.end(), DUNNO, f"model's biggest swing: {top[:2]}")


QP = r"(first|second|third|fourth|1st|2nd|3rd|4th)"


def shot_at(r, m, i, dist, sp_text, three=None):
    """A made basket by a player, by distance and clock."""
    g = r.g; w = window(r, m.start(), m.end()); lo, hi = (w[0], w[1]) if w else (-1, 1e9); q = [x for x in tally(g, None, i, lo - 2, hi + 2) if x[1] >= 2]
    if dist: q = [x for x in q if x[2].get("dist") is None or x[2]["dist"] == dist]
    if three: q = [x for x in q if x[1] == 3]
    if q: r.when.append((m.start(), q[0][0]))
    put(r, m, bool(q), f"{g.names[i]}'s baskets {[(int(x[0]), x[2].get('dist'), x[1]) for x in tally(g, None, i) if x[1] >= 2][-8:]}", w and w[3])


@rule(rf"⟨P:(\d+)⟩(?:'s| hit an?| made an?) (?:step[- ]back |pull[- ]up |running |late )*(?:(\d+)[- ]foot(?:er)?s? ?)?(?:step[- ]back |pull[- ]up |running )*(threes?\b(?! turnover| Tampa| free| point)|3-pointer|three-pointer|jumper|basket|two\b(?! free| late| threes| turn| point)|layup|shot|step-back)?(?: at the buzzer)?", sports=("nba",))
def shot(r, m):
    if not m.group(2) and not m.group(3): return False
    if m.group(3) == "threes": return False
    shot_at(r, m, int(m.group(1)), int(m.group(2)) if m.group(2) else None, None, "hree" in (m.group(3) or "") or "3-p" in (m.group(3) or ""))


@rule(rf"⟨P:(\d+)⟩(?:'s? | made | hit | then made | added )(?:all )?{N0}(?: of his)? (?:late |early )?(free throws|threes)(?: at the line)?", sports=("nba",))
def ftof(r, m):
    g = r.g; i = int(m.group(1)); n = val(m.group(2)); w = window(r, m.start(), m.end()); lo, hi = (w[0] - 2, w[1] + 2) if w else (-1, 1e9); q = [x for x in tally(g, None, i, lo, hi) if (x[1] == 1) == ("free" in m.group(3)) and x[1] in (1, 3)]
    v = len(q) == n; put(r, m, v if w or v else DUNNO, f"{g.names[i]} {len(q)}", w and w[3])


@rule(rf"\b(?:an? |the |its |their |two )?(\d+)-0(?: and (\d+)-0)? (?:⟨T:(\w+)⟩ )?(?:{QP}-quarter |late |early )?(runs?|start)\b|⟨T:(\w+)⟩'?s? (?:two )?(?:{QP}-quarter )(\d+)-0 runs?", sports=("nba",))
def run1(r, m):
    g = r.g
    if any(r.used[i] for i in range(m.start(), m.end()) if r.s[i].isdigit() and not in_tag(r.s, i)): return False
    ns = [int(x) for x in (m.group(1), m.group(2), m.group(8)) if x]; k = m.group(3) or m.group(6) or r.subject(m.start())[0]; q = m.group(4) or m.group(7); two = 2 if re.search(r"\btwo ", m.group(0), re.I) else 1
    if k is None:
        t = re.findall(TEAM, r.s[m.end():]); k = t[0] if t else g.win
    w = window(r, m.start(), m.end()); lo, hi = g.span(ORD[q.lower()]) if q else (w[0], w[1]) if w else (0, g.end); st = streaks(g)
    if m.group(5) == "start": f = lambda t: st[0][0] == t and st[0][1] == ns[0]
    else: f = lambda t: all(sum(1 for x in st if x[0] == t and x[1] == n and x[3] >= lo - 1 and x[2] <= hi + 1) >= two for n in ns)
    v, why = either(r, k, f); put(r, m, v, f"runs {[(x[0], x[1], int(x[2]), int(x[3])) for x in st if x[1] >= 8]} {why}", None if q else w and w[3])


@rule(rf"\b(?:in |beat |beating |to win |won |winning |a |an |the |its |from there to win )*(?:⟨T:\w+⟩ )?(\d+)-(\d+)(?= win\b| win over| in overtime| after| behind|[,.]|$| and)(?: win\b(?: over ⟨T:\w+⟩)?)?")
def finalplain(r, m):
    """"beat Portland 129-95", "in a 104-96 win": the final score."""
    g = r.g
    if any(r.used[i] for i in range(m.start(1), m.end(2))) or not re.search(r"\b(?:beat|beating|win|won|winning)\b", m.group(0)): return False
    k, _ = r.subject(m.start()); mm = re.search(rf"beat(?:ing)? {TEAM}|win over {TEAM}", m.group(0)); v = finals(g, int(m.group(1)), int(m.group(2))) and int(m.group(1)) > int(m.group(2))
    if mm: v = v and (mm.group(1) or mm.group(2)) == g.lose
    put(r, m, v, f"final {g.score}")


@rule(rf"\bbeat(?:ing)? {TEAM}|\bwin over {TEAM}|\bin the win\b|\bfor the win\b")
def beat(r, m):
    t = m.group(1) or m.group(2); put(r, m, True if t == r.g.lose else False if t else DUNNO, "who won")


@rule(rf"\b(?:an? )?{N0}-point (?:win|victory|loss)\b|\bwinning by {N0}\b")
def winby(r, m): put(r, m, abs(r.g.score[r.g.home] - r.g.score[r.g.away]) == val(m.group(1) or m.group(2)), "margin")


@rule(rf"\b(?:down|trailing|trailed|fell behind|falling behind|up) (?:by )?{N0}(?: points)? (?=with|in the|at )|\b(?:trailing|down) (\d+)-(\d+)(?= with| in)")
def downlead(r, m):
    """A sentence that opens with it: the team named next is the one meant."""
    g = r.g
    if any(r.used[i] for i in range(m.start(), m.end()) if r.s[i].isdigit()): return False
    t = re.findall(TEAM, r.s[m.end():]); k = r.subject(m.start())[0] if re.search(TEAM, r.s[:m.start()]) else (t[0] if t else r.ctx.get("team")); sign = 1 if m.group(0).startswith("up") else -1; f = {}
    for x in g.teams: f[x], sp = timed(r, m, (lambda s: sign * g.lead(x, s) == val(m.group(1))) if m.group(1) else (lambda s: sorted(s[1:]) == sorted((int(m.group(2)), int(m.group(3)))) and g.lead(x, s) * sign > 0))
    v, why = either(r, k, f.get) if k in f else (DUNNO, "no team"); put(r, m, v, f"{m.group(0)} {why}", sp); r.margin.append((m.start(), k, sign * (val(m.group(1)) if m.group(1) else int(m.group(2)) - int(m.group(3)))))


@rule(rf"\b(no|\d+) lead changes?(?: and (no|\d+) ties?)?(?: after \d+:\d+ left in the fourth| in the last (\d+) minutes)?", sports=("nba",))
def leadchanges(r, m):
    g = r.g; n = lambda x: 0 if x.lower() == "no" else int(x); st = [s for s in g.steps]; lead = 0; ch = []; ties = []
    for s in st[1:]:
        d = s[1] - s[2]
        if d == 0: ties.append(s[0])
        elif lead and (d > 0) != (lead > 0): ch.append(s[0])
        lead = d or lead
    lo = g.n * g.L - int(m.group(3)) * 60 if m.group(3) else -1; lo = g.n * g.L - 300 if "after 5:00" in m.group(0) else lo; a = sum(t > lo for t in ch); v = a == n(m.group(1)) and (not m.group(2) or len(ties) == n(m.group(2)))
    put(r, m, v, f"{a} lead changes, {len(ties)} ties")


@rule(rf"\bgot no closer than (\d+)\b|\bnever got within (\d+)\b|\b(?:cut|got) (?:it )?(?:to )?within (\d+)\b|\bnever cut into (?:it|the lead)\b", sports=("nba",))
def closer(r, m):
    g = r.g; k = g.lose; w = window(r, m.start(), m.end()); lo = w[0] if w else r.when[-1][1] if r.when else r.ctx.get("t")
    if lo is None: put(r, m, DUNNO, "from when"); return
    d = [g.lead(g.win, s) for s in g.during(lo, g.end + 1)]; n = next((int(x) for x in m.groups() if x), None)
    v = min(d) >= d[0] if n is None else min(d) == n if "closer" in m.group(0) else min(d) >= n if "never" in m.group(0) else min(d) == n
    put(r, m, v, f"closest {min(d)} from {lo}", w and w[3])


@rule(rf"\bbiggest deficit(?: was|:)? {N0}(?: points)?(?:,)?|\btheir biggest deficit\b|\berased an? {N0}-point (?:{QP}-(?:quarter|period) )?deficit|\brallied from {N0} (?:points )?down|\bfrom {N0} (?:points )?down", sports=("nba", "nhl", "nfl"))
def bigdef(r, m):
    g = r.g; ns = [x for x in m.groups() if x and x.lower() not in ORD]; k = r.subject(m.start())[0] or g.win; b = lambda t: -min(g.lead(t, s) for s in g.steps); w = window(r, m.start(), m.end())
    if not ns:
        x = re.search(rf"\bdown {N0}\b", r.s); v = bool(x) and any(b(t) == val(x.group(1)) for t in g.teams); put(r, m, v, f"biggest {({t: b(t) for t in g.teams})}"); return
    n = val(ns[0]); f = lambda t: b(t) == n if "biggest" in m.group(0).lower() else any(-g.lead(t, s) == n for s in g.steps); v, why = either(r, k, f)
    if v and w: v = any(-g.lead(k, s) == n for s in g.during(w[0], w[1]))
    put(r, m, v, f"biggest {({t: b(t) for t in g.teams})} {why}", w and w[3])


@rule(rf"⟨P:(\d+)⟩ (?:had |scored |added )?(\d+)(?= for the| for ⟨T|,|\.|$| with| in the| and| as )", sports=("nba",))
def barepts(r, m):
    if any(r.used[i] for i in range(m.start(2), m.end(2))): return False
    g = r.g; i = int(m.group(1)); put(r, m, pstat(g, i, "points") == int(m.group(2)), f"{g.names[i]} points {pstat(g, i, 'points')}")


@rule(rf"⟨T:(\w+)⟩'?s? (\d+)-point {QP}[- ]quarter|\bscored (\d+) in the {QP}\b", sports=("nba",))
def qpts(r, m):
    if any(r.used[i] for i in range(m.start(), m.end()) if r.s[i].isdigit() and not in_tag(r.s, i)): return False
    g = r.g; k = m.group(1) or r.subject(m.start())[0]; n = int(m.group(2) or m.group(4)); i = ORD[(m.group(3) or m.group(5)).lower()] - 1; v, why = either(r, k, lambda t: g.teams[t]["line"][i] == n); put(r, m, v, f"quarter points {why}")


@rule(rf"\b(?:was|were|played|won|playing) (?:without|missing) |\bwithout ((?:⟨P:\d+⟩|, | and | or )+)|((?:⟨P:\d+⟩|, | and )+) (?:was|were) (?:both )?(?:out|listed out)(?: for ⟨T:\w+⟩)?|\bmissing ((?:⟨P:\d+⟩|, | and )+)|, (?:who was|both listed) out(?: before the game)?")
def without2(r, m):
    if any(r.used[i] for i in range(m.start(), m.end())): return False
    g = r.g; ids = [int(i) for i in re.findall(WHO, m.group(0))] or [int(i) for i in re.findall(WHO, r.s[:m.end()] if "out" in m.group(0) else r.s[m.start():])][-2:]
    put(r, m, all(not g.t["players"][g.names[i]]["played"] for i in ids) if ids else DUNNO, "did not play")


@rule(rf"\b(?:turned|turning|stretched|pushed|grew|cut) an? (?:(\d+)-(\d+)|{N0}-point) (lead|deficit) (?:into|to)\b", first=True)
def turned(r, m):
    """"A 14-0 run turned a 125-91 lead into a rout": that was the score when the run began, not when it ended."""
    g = r.g; n = re.search(r"(\d+)-0", r.s[:m.start()])
    if not m.group(1) or not n: put(r, m, DUNNO, "from what"); return
    a, b = sorted((int(m.group(1)), int(m.group(2)))); st = [x for x in streaks(g) if x[1] == int(n.group(1))]
    ok = any(sorted(next((s[1:] for s in reversed(g.steps) if s[0] < x[2]), (0, 0))) == [a, b] for x in st); put(r, m, ok, "score when the run began")


# "scored", "led with": the verb of a line already read
@rule(r"\b(?:scored|scoring|hit|led|finished with|grabbed|had)\b(?= *(?:the way )?(?:with )?(?:a triple-double with |a double-double with )?)")
def verb(r, m):
    j = m.end()
    while j < len(r.s) and (r.s[j] == " " or r.s[j:j + 5] in ("with ",) ): j += 5 if r.s[j:j + 5] == "with " else 1
    if j < len(r.s) and r.used[j] and any(a in r.s[j:j + 3] for a in "0123456789") and not r.used[m.start()]:
        g = r.g
        if m.group(0) == "led":
            i = r.person(m.start()); n = re.match(r"\d+", r.s[j:]); team_ = g.t["players"][g.names[i]]["team"] if i is not None else None
            if i is None or not n or int(n.group(0)) < max(pstat(g, x, "points") or 0 for x, nm in enumerate(g.names) if g.t["players"][nm]["team"] == team_): return False
        prev = [v for v, _, t in r.found if t and r.s.find(t) <= j < r.s.find(t) + len(t)]
        put(r, m, prev[0] if prev else DUNNO, "goes with the number after it")
    else: return False


@rule(rf"\btriple-double\b|\bdouble-double\b", sports=("nba",))
def dbl(r, m):
    g = r.g; i = r.person(m.start())
    if i is None: put(r, m, DUNNO, "who"); return
    n = sum((pstat(g, i, x) or 0) >= 10 for x in ("points", "rebounds", "assists", "blocks", "steals")); put(r, m, n >= 3 if "triple" in m.group(0) else n == 2, f"{g.names[i]} {n} in double figures")


# "then": in the right order?
@rule(r"\bthen\b(?= (?:lost|won|pulled away|still|the ⟨T|⟨T|scored|it scored|led|outscored|outshot|outscored|went|ripped|ran|closed|opened|added))")
def then(r, m):
    g = r.g; tail = r.s[m.end():]; before = after_that(r, m.start())
    if re.match(r" (?:lost|won)\b(?! \d)", tail): put(r, m, OK, "the result comes last"); return
    if re.match(r" (?:⟨T:\w+⟩ )?outshot", tail): put(r, m, DUNNO, "whole-game shots told as if they came after a moment"); return
    after = [t for a, t in r.when if a > m.start()]
    put(r, m, DUNNO if before is None or not after else after[0] >= before - 2, f"order {before} then {after[:1]}")


# ---------- what must not be left standing ----------
NOW = r"(?:(?!first|second|third|fourth|early|late|peak|low|fell|fall|drop|\d|⟨P)[^.])*"      # a pointer to the graphic may not carry a claim of its own
SAFE = re.compile(rf"(?:Game of the Night|Every swing is in the chart|(?:The|Today's) Fine Print|See |Open (?:it|the graphic){NOW}|The graphic (?:shows|tracks){NOW}|5-on-5|NBA Cup final)", re.I)
RISK = re.compile(r"\d|⟨\?⟩|\b(?:" + "|".join(w for w in WORDS if w not in ("one", "once")) + r"|half|double|triple|most|least|best|worst|biggest|largest|highest|lowest|longest|fewest|more|fewer|less|better|worse|only|never|always|every|all|both|none|no|without|"
                  r"first|last|next|then|after|before|until|again|since|later|early|late|tied|ties|tie|led|leads?|trail\w*|ahead|behind|down|up|won|wins?|lost|loss|beat|scor\w+|goals?|straight|row|streak|run|runs|comeback|rall\w+|answered|"
                  r"winner|winning|overtime|shootout|empty|power|shorthanded|shut\w*|stopp\w+|sav\w+|miss\w+|block\w*|stole|steals?|stolen|turnovers?|rebound\w*|assist\w*|threes?|dunk|layup|free throws?|"
                  r"touchdowns?|field goals?|intercept\w*|pick\w*|sack\w*|fumbl\w*|punt\w*|kick\w*|catch\w*|caught|threw|throw|ran|yards?|drive|penalt\w*|down|stops?|"
                  r"favorite|underdog|chance|record|season|career|ever|top|rank\w*|out|injur\w*|return\w*|debut|outshot|outscored|shot|shots|percent|minutes?|seconds?|period|quarter|halftime|edge|dominat\w+|collapsed?|hold|swing|turned (?:it over|the ball|an? ))\b", re.I)


def read(s, g, ctx):
    r = Reader(s, g, ctx)
    for m in SAFE.finditer(s):
        for i in range(m.start(), m.end()): r.used[i] = True
    for rx, f, sports in RULES:
        if g.sport not in sports: continue
        for m in rx.finditer(s):
            if any(r.used[i] for i in range(m.start(), m.end()) if s[i].isdigit() and not in_tag(s, i)): continue
            f(r, m)
    left = "".join(" " if u else c for c, u in zip(s, r.used)); bare = re.sub(r"⟨[TP]:\w+⟩", " ", left)
    rest = sorted({m.group(0).lower() for m in RISK.finditer(bare)})
    people = len(re.findall(WHO, s)) and not r.found; cross(r)
    return r, rest, people


def cross(r):
    """What the pieces say together: a player with the wrong team, a team against itself, a deficit paired with a chance from another moment."""
    g, s = r.g, r.s; of = lambda i: g.t["players"][g.names[int(i)]]["team"]; bad = lambda why: r.found.append((NO, why, ""))
    for m in re.finditer(rf"{TEAM}(?:'s?| goalie| goaltender| guard| forward| center| rookie| star| captain| quarterback)+ (?:goalie |goaltender |guard |forward |center |rookie |star |captain |quarterback )?{WHO}", s):
        if of(m.group(2)) != m.group(1): bad(f"{g.names[int(m.group(2))]} plays for {of(m.group(2))}")
    for m in re.finditer(rf"{WHO}(?:(?!⟨|;|\. ).)*? for (?:the )?{TEAM}", s):
        if of(m.group(1)) != m.group(2): bad(f"{g.names[int(m.group(1))]} plays for {of(m.group(1))}")
    for m in re.finditer(rf"\b(?:outshot|outscored|beat|beating|defeated|against|win over|victory over|\d to|\d over|(?:chances|shots|goals?|rebounds|time) (?:to|than)) (?:the )?{TEAM}", s):
        k = r.subject(m.start())[0]
        if k == m.group(1): bad(f"{k} against itself")
    for m in re.finditer(rf"{TEAM} (?:never cut|got within|got no closer|cut it to|never got)", s):
        if m.group(1) != g.lose: bad("the winner can't be the one catching up")
    for m in re.finditer(rf"\b(?:won|win|lost|loss|victory)(?: again)? in {TEAM}", s):
        if m.group(1) != g.home: bad(f"the game was at {g.home}")
    for a, k, p, left in r.pct:
        t = (g.span(p)[1] if p <= g.n else g.n * g.L + g.otl) - (left or 0)
        for b, k2, n in r.margin:
            lo, hi = sorted((a, b)); own = window(r, b, b + 1)
            if k2 is None or re.search(r"\bthen\b|\bbefore\b|\bafter\b|\blater\b|\bstill\b|;", s[lo:hi]) or (own and own[2] and not own[0] - 5 <= t <= own[1] + 5): continue
            now = {g.lead(k2, x) for x in g.at(t)}
            if n not in now: r.found.append((DUNNO, f"the {k} chance was at {t:.0f}s, when {k2} was {sorted(now)}, not {n}", ""))


def in_tag(s, i):
    a = s.rfind("⟨", 0, i); return a >= 0 and s.find("⟩", a) > i


def show(s, g):
    return re.sub(WHO, lambda m: g.names[int(m.group(1))], re.sub(TEAM, lambda m: g.teams[m.group(1)]["names"][-1], s))


def check(text, truth, facts=None):
    g = truth if isinstance(truth, Game) else Game(truth, facts); out, ctx = [], {}
    body = "\n".join(ln for ln in text.split("\n") if ln.strip() and not ln.strip().startswith("#") and "Fine Print ⬇" not in ln)
    for orig in sentences(body):
        s = tag(orig, g)
        r, rest, people = read(s, g, ctx); t = r.when[-1][1] if r.when else ctx.get("t")
        bad = [w for v, w, _ in r.found if v is NO]; huh = [w for v, w, _ in r.found if v is DUNNO]
        if bad: st, why = "wrong", bad + [f"also unread: {', '.join(rest)}"] * bool(rest)
        elif huh or rest or people: st, why = "unsure", huh + [f"unread: {', '.join(rest)}"] * bool(rest) + ["a player with nothing confirmed"] * bool(people)
        else: st, why = "ok", [w for _, w, _ in r.found]
        out.append(Sentence(orig, st, why))
        m = re.search(rf"{TEAM}|{WHO}", s); ctx["t"] = t
        if m: ctx = {"team": m.group(1), "who": None} if m.group(1) else {"who": int(m.group(2)), "team": g.t["players"][g.names[int(m.group(2))]]["team"]}; ctx["t"] = t
    return out


sys.modules.setdefault("claim_check", sys.modules[__name__])      # when run as a script
import nfl_claims  # noqa: E402,F401  the football wording, read first
