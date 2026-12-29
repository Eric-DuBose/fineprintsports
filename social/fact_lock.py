"""Facts locked by code: no written sentence goes out unless the game itself confirms it. Plain code, no paid calls. (Eric, Dec 29 2026)

    python social/fact_lock.py nba 401910210          cleans that game's story file before the graphic is drawn
    lock(text, truth, facts)                          (text with every unconfirmed sentence cut, [what was cut])

Each sentence is worked out again from ESPN's record of the game (game_truth.py) by claim_check.py. What it can't confirm is cut, never let
through and never a reason to hold the post: when nothing is left, a plain sentence built from the plays and the box score takes its place, and
that one is checked the same way. If the game can't be read at all, only the final score line is kept.
Runs twice: on the story before the graphic is drawn (here), and on the last words before they are sent (social/post.py).
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import claim_check as C, game_truth as T, league_check as LC  # noqa: E402

LEANS = re.compile(r"^(?:Then|That|This|These|Those|It|Its|They|Their|He|She|His|Her|Both|But|And|Still|Later|After that|From there|The comeback|The run|The lead)\b")
STORIES = {"nba": "nba/stories/{}.json", "nhl": "nhl/game/stories/{}.json", "nfl": "nfl/stories/{}.json"}
FACTS = {"nba": "nba/raw/facts/{}.json", "nfl": "nfl/raw/facts/{}.json"}
FOOT = re.compile(r"^(?:#|(?:The|Today's) Fine Print\b)")


def truth(sport, gid, day=None, home=None):
    """ESPN's record of one finished game, or None when it can't be read or isn't final."""
    try:
        eid = gid
        if sport != "nba":
            want = LC.code(sport, home); eid = next((g["id"] for g in LC.board(sport, day) if g["home"] == want), None)
            if not eid: return None
        t = T.load(sport, eid); return t if t.get("final") else None
    except Exception as e:  # noqa: BLE001
        print(f"[fact lock] {sport} {gid}: could not read the game ({type(e).__name__}: {e})"); return None


HEAD = re.compile(r"(?:Game of the Night:? ?|NBA Cup final)?(?:[^.\n]*?[A-Za-z] \d+, [^.\n]*?[A-Za-z] \d+(?: \((?:OT|SO|\dOT)\))?)?")      # the score line: the league check has already compared it


def lock(text, truth, facts=None):
    """Cut every sentence the game does not confirm. Line breaks, the score line and the hashtags stay as they are."""
    cut = []
    if truth is None:      # nothing to check against: the score line and the tags only (the league check has read the score on its own)
        out = []
        for ln in text.split("\n"):
            if not ln.strip() or FOOT.match(ln.strip()) or HEAD.fullmatch(ln.strip()): out.append(ln)
            else: cut.append((ln.strip(), "the game's record could not be read"))
        return tidy("\n".join(out)), cut
    g = C.Game(truth, facts)
    for _ in range(12):
        lines, res, i, gone = text.split("\n"), [x for x in C.check(text, g)], 0, False
        out = []
        for ln in lines:
            if not ln.strip() or ln.strip().startswith("#") or "Fine Print ⬇" in ln: out.append(ln); continue
            keep, dropped = [], False
            for s in C.sentences(ln):
                st = res[i]; i += 1
                if HEAD.fullmatch(ln.strip()): keep.append(s); continue
                if st.status != "ok" or (dropped and LEANS.match(s)):
                    cut.append((s, "; ".join(st.why) if st.status != "ok" else "leaned on the sentence cut before it")); dropped = gone = True
                else: keep.append(s); dropped = False
            out.append(" ".join(keep))
        text = "\n".join(out)
        if not gone: break      # a cut can leave the next sentence pointing at nothing, so what is left is read again
    return tidy(text), cut


def tidy(t): return re.sub(r"\n{3,}", "\n\n", t).strip()


def nick(g, k):
    n = g.teams[k]["names"][-1]; return n if n.startswith("The ") else "The " + n


def plain_sentences(truth, facts=None):
    """Sentences made by code from the plays and the box score, best first, each one confirmed by the same check."""
    g = C.Game(truth, facts); W, L = nick(g, g.win), nick(g, g.lose); low = lambda s: s[0].lower() + s[1:]; out = []
    down = max([-g.lead(g.win, s) for s in g.steps]); most = max(g.lead(g.win, s) for s in g.steps); mins = round(g.seconds(lambda s: g.lead(g.win, s) > 0) / 60); full = round(g.end / 60)
    big = {"nba": 10, "nhl": 2, "nfl": 10}[g.sport]; unit = {"nba": "point", "nhl": "goal", "nfl": "point"}[g.sport]
    if down >= big: out.append(f"{W} came back from {down} down to win.")
    elif down <= 0: out.append(f"{W} never trailed" + (f" and led for {mins} of {full} minutes." if g.sport == "nba" and mins < full else "."))
    if g.sport == "nba":
        if mins >= 30 and down > 0: out.append(f"{W} led for {mins} of {full} minutes.")
        if most >= 20: out.append(f"{W} led by as many as {most}.")
        for k in (g.win, g.lose):
            q = sorted(((C.pstat(g, i, "points") or 0, n) for i, n in enumerate(g.names) if g.t["players"][n]["team"] == k), reverse=True)[:1]
            out += [f"{n} scored {p} points for {low(nick(g, k))}." for p, n in q if p >= 20]
    if g.sport == "nhl":
        sh = {k: max(C.nhl_n(g, k, "shotsTotal", "shots_on_goal")) for k in g.teams}
        for i, n in enumerate(g.names):
            c = sum(1 for p in C.goals(g) if p["who"][:1] == [n])
            if c == 2: out.append(f"{n} scored twice for {low(nick(g, g.t['players'][n]['team']))}.")
            if c >= 3: out.append(f"{n} scored {['three', 'four', 'five', 'six'][min(c, 6) - 3]} goals for {low(nick(g, g.t['players'][n]['team']))}.")
        k = max(sh, key=sh.get)
        if sh[k] - sh[g.other(k)] >= 3: out.append(f"{nick(g, k)} outshot {low(nick(g, g.other(k)))} {sh[k]}-{sh[g.other(k)]}.")
        for i, n in enumerate(g.names):
            c = C.goalie(g, i)
            if c and g.t["players"][n]["team"] == g.win and max(c)[1] >= 15: out.append(f"{n} stopped {max(c)[0]} of {max(c)[1]} shots for {low(W)}.")
    if g.sport == "nfl":
        for i, n in enumerate(g.names):
            if g.t["players"][n]["team"] != g.win: continue
            for key, least, verb in (("passing.passingYards", 200, "threw for"), ("rushing.rushingYards", 80, "ran for"), ("receiving.receivingYards", 90, "had")):
                v = g.stat(i, key); v = int(T.num(v)) if v else 0
                if v >= least: out.append(f"{n} {verb} {v} {'receiving ' if verb == 'had' else ''}yards.")
    return [s for s in dict.fromkeys(out) if all(x.status == "ok" for x in C.check(s, g))]


def fill(truth, facts=None, room=150, n=2):
    """Up to n plain sentences that fit in `room` characters."""
    out = []
    for s in plain_sentences(truth, facts):
        if len(out) < n and len(" ".join(out + [s])) <= room: out.append(s)
    return " ".join(out)


def caption(text, truth, facts=None):
    """(the caption with only confirmed sentences, what was cut). When little or nothing is left, code-built sentences fill in."""
    new, cut = lock(text, truth, facts)
    if not cut or truth is None: return new, cut
    ready = plain_sentences(truth, facts); blocks = new.split("\n\n")
    is_story = lambda b: not FOOT.match(b) and not HEAD.fullmatch(b)
    have = " ".join(b for b in blocks if is_story(b))
    if len(have) >= 110 or not ready: return new, cut
    rest = [b for b in blocks if not is_story(b)]; room = min(170, 276 - len("\n\n".join(rest)) - new.count("⬇")); keep = have if len(have) >= 40 else ""; add = []
    lead = re.compile(r"\bled\b|trail|\bdown\b|came back")
    for s in ready:
        said = " ".join([keep] + add)
        if len(add) >= (1 if keep else 2) or len(said) + len(s) + 1 > room: continue
        if set(re.findall(r"\b\d+\b", s)) & set(re.findall(r"\b\d+\b", said)) or (lead.search(s) and lead.search(said)): continue      # says the same thing twice
        add.append(s)
    at = next((i for i, b in enumerate(rest) if FOOT.match(b)), len(rest)); out = "\n\n".join(rest[:at] + [" ".join([x for x in [keep] + add if x])] + rest[at:]) if keep or add else new
    return (out if all(r.status == "ok" for r in C.check(out, truth, facts)) else new), cut


# ---------- the story file, before the graphic is drawn ----------
def story(sport, d, truth, facts):
    """The story with every field cleaned. A field with nothing left is removed: the graphic then uses its automatic copy (the NBA deck is filled)."""
    d, cut = dict(d), []
    for f in ("post", "deck", "kicker", "fine_print", "vt", "turning_caption"):
        v = d.get(f)
        if not v: continue
        lead = (re.match(r"(<b>[^<]*</b>\s*)", v) or [""])[0]; new, c = lock(v[len(lead):], truth, facts); cut += [(f, *x) for x in c]
        if f == "deck" and c and truth and not new: new = fill(truth, facts, 200)
        if f == "post" and c and truth and not new: new = fill(truth, facts, 150)
        if new: d[f] = lead + new
        else: d.pop(f)
    if d.get("calls"):
        ok = [x for x in d["calls"] if truth and all(r.status == "ok" for r in C.check(f"{x[0]} {x[1]}", truth, facts))]
        if len(ok) < len(d["calls"]): cut += [("calls", " ".join(x), "not confirmed") for x in d["calls"] if x not in ok]; d.pop("calls")      # the page wants exactly four: the automatic ones
    return d, cut


def main(sport, gid, day=None, home=None, facts_file=None):
    f = ROOT / STORIES[sport].format(gid)
    if not f.exists(): print(f"[fact lock] {gid}: no story to check"); return
    d = json.loads(f.read_text())
    if not str(d.get("written_by", "")).startswith("claude"): print(f"[fact lock] {gid}: written by hand, left as it is; the caption is still checked before it posts"); return
    ff = pathlib.Path(facts_file) if facts_file else ROOT / FACTS[sport].format(gid); facts = json.loads(ff.read_text()) if ff.exists() else {}
    new, cut = story(sport, d, truth(sport, gid, day, home), facts); new["fact_lock"] = [list(c) for c in cut]
    f.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n")
    for c in cut: print(f"[fact lock] {gid} cut from {c[0]}: {c[1]}  ({c[2][:200]})")
    print(f"[fact lock] {gid}: {len(cut)} cut")


if __name__ == "__main__":
    main(*sys.argv[1:])
