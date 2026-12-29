"""Past-game test for the claim check: runs it over every recap posted Dec 7 to 28, 2026, as it stood on Bluesky, and then tries to fool it.

    python scripts/claim_past_games.py            the counts
    python scripts/claim_past_games.py --show     also every sentence it cuts and every planted error it lets through

data/claims/<sport>.json.gz  each game's plays, box score and records as plain facts (scripts/claim_audit_pull.py)
data/claims/posted.json.gz   the caption and alt text of each post
Planted errors: in every sentence the check confirms, one number, team, player or turn of phrase is changed at a time. Some changes are still true
("trailed 3-1" when 4-1 also came later), so a few getting through is expected; most of those do.
Free, posts nothing. Run it for any change to the check, a layout, a model or a caption writer (Eric's rule, Dec 29 2026).
"""
import collections, functools, glob, gzip, json, pathlib, random, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import claim_check as C, fact_lock as F  # noqa: E402

DATA = ROOT / "data/claims"
CAPS = {"nhl": "graphics/nhl/recaps/*/{}.json", "nba": "graphics/nba/20*/{}.json", "nfl": "graphics/nfl/20*/{}.json"}
FLIPS = [("led", "trailed"), ("trailed", "led"), ("won", "lost"), ("lost", "won"), ("first", "third"), ("third", "first"), ("second", "third"), ("fourth", "second"), ("early", "late"), ("late", "early"),
         ("tied", "trailed"), ("up", "down"), ("down", "up"), ("last", "next"), ("never trailed", "never led")]
SMALL = "two three four five six seven eight".split()


@functools.lru_cache
def games():
    """[(sport, game id, posted caption, alts, truth, facts)]"""
    truth = {}
    for s in ("nhl", "nba", "nfl"): truth.update(json.loads(gzip.decompress((DATA / f"{s}.json.gz").read_bytes())))
    out = []
    for k, v in json.loads(gzip.decompress((DATA / "posted.json.gz").read_bytes())).items():
        s, g = k.split("-", 1)
        if k not in truth: continue
        c = glob.glob(str(ROOT / CAPS[s].format(g))); cap = json.loads(pathlib.Path(c[0]).read_text()) if c else {}
        out.append((s, g, v["text"], v["alts"], truth[k], cap.get("facts") or {}))
    return out


def planted(s, g, rnd):
    for m in re.finditer(r"(?<![\w#])\d+", s):
        clock = m.start() and s[m.start() - 1] == ":"
        for d in (rnd.choice([-3, -2, 2, 3]), rnd.choice([1, -1])):
            v = int(m[0]) + d
            if v >= 0 and not (clock and v > 59): yield "number", s[:m.start()] + str(v).zfill(2 if clock else 1) + s[m.end():]
    for m in re.finditer(r"\b(" + "|".join(SMALL) + r")\b", s): yield "number", s[:m.start()] + SMALL[(SMALL.index(m[0]) + 1) % 7] + s[m.end():]
    for a, b in FLIPS:
        for m in re.finditer(rf"\b{a}\b", s): yield "phrase", s[:m.start()] + b + s[m.end():]
    for x, y in ((g.home, g.away), (g.away, g.home)):
        X, Y = g.teams[x]["names"], g.teams[y]["names"]
        for i, n in enumerate(X):
            m = re.search(rf"\b{re.escape(n)}\b", s)
            if m: yield "team", s[:m.start()] + Y[min(i, len(Y) - 1)] + s[m.end():]; break
    for n in g.names:
        if g.t["players"][n]["played"] and n in s: yield "player", s.replace(n, rnd.choice([q for q in g.names if q != n and g.t["players"][q]["played"] and q not in s]))


def run(show=False):
    """{(sport, what): count}"""
    c, rnd = collections.Counter(), random.Random(4)
    for sport, gid, text, _, truth, facts in games():
        g = C.Game(truth, facts); res = C.check(text, g); new, cut = F.caption(text, truth, facts); c[sport, "captions"] += 1; c[sport, "captions changed"] += bool(cut)
        c[sport, "still unconfirmed after the lock"] += any(r.status != "ok" for r in C.check(new, g)); c[sport, "too long after the lock"] += len(new) + new.count("⬇") > 280
        c[sport, "score line only"] += not [b for b in new.split("\n\n") if not F.FOOT.match(b) and not F.HEAD.fullmatch(b)]
        old = {r.text for r in res}
        for r in res:
            c[sport, "sentences " + r.status] += 1
            if show and r.status != "ok": print(sport, gid, r.status, "|", r.text, "|", "; ".join(r.why)[:200])
            if r.status != "ok" or F.HEAD.fullmatch(r.text): continue
            for kind, m in planted(r.text, g, rnd):
                if m == r.text: continue
                through = all(q.status == "ok" for q in C.check(text.replace(r.text, m), g) if q.text not in old); c[sport, f"planted {kind}"] += 1; c[sport, f"planted {kind} let through"] += through
                if show and through: print(sport, gid, "LET THROUGH |", m, "| was |", r.text)
    return c


if __name__ == "__main__":
    c = run("--show" in sys.argv)
    for k in sorted(c): print(f"{k[0]}  {k[1]:<36}{c[k]}")
    a, b = sum(v for (s, k), v in c.items() if re.fullmatch(r"planted \w+", k)), sum(v for (s, k), v in c.items() if k.endswith("let through")); print(f"planted errors caught: {a - b} of {a} ({100 * (a - b) / a:.1f}%)")
