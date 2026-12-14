"""Write the copy for one NHL game preview thread on X (and Bluesky) with Claude.

    python3 nhl/game/write_thread.py <folder with facts.json>          (needs ANTHROPIC_API_KEY)
    python3 nhl/game/write_thread.py --check <folder>                  (same checks on an existing copy.json)

Eric's format (Dec 12 2026, final): four posts, one phone card each: 1 pick  2 little  3 ladder  4 special.
Up to 5 games a night get one (Lightning and Wild always). The other four cards (xg, funnel, finish, goalies) are still
written and rendered for the full image and for later use, but do not post.
Copy rules: Storyteller brief (nhl/game/previews/BRIEF.md) + house humanizer and caption rules (social/story_rules.py).
Every number must be in the facts. Hashtags (official team slogans) are added to post 1 here, never by the model.
One retry with the problems listed; copy that still fails is written with "needs_review" and does not post.
An existing copy.json is never overwritten (hand edits win).
"""
import datetime as dt, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "social")); sys.path.insert(0, str(ROOT))
from story_rules import HUMAN_RULES, STORY_RULES, jargon, tells, dedash  # noqa: E402

MODEL = "claude-sonnet-5-5"
EXAMPLE = HERE / "previews/2026-12-12_PIT_at_TBL.thread.copy.json"
ORDER = ["pick", "little", "ladder", "special", "xg", "funnel", "finish", "goalies"]
LITTLE = ["lead_pct", "trail_pct", "first_goal_pct", "win_scoring_first", "win_allowing_first", "comeback_wins", "blown_leads",
          "led_after_2", "trailed_after_2", "p1_diff", "p3_diff", "first5_diff", "past_reg", "one_goal", "after_loss",
          "shg_for", "shg_against", "pen_diff", "extra_attacker_for", "en_against", "home", "road"]
TEXT = {  # key: character limit (cards are phone-first: short headlines, one or two lines of deck)
    "headline": 80, "storyline": 230, "stakes": 140, "headline_card": 60, "pick_line": 150,
    "xg_title": 52, "xg_line": 190, "ladder_title": 52, "ladder_line": 150, "little_title": 60, "little_line": 120,
    "finish_title": 52, "finish_line": 150, "funnel_title": 52, "funnel_line": 190, "special_title": 52,
    "special_line": 160, "goalies_title": 52, "goalies_line": 160}
POST = {"type": "object", "additionalProperties": False, "required": ["text", "text_bsky", "alt"],
        "properties": {"text": {"type": "string"}, "text_bsky": {"type": "string"}, "alt": {"type": "string"}}}
SCHEMA = {"type": "object", "additionalProperties": False,
          "required": list(TEXT) + ["context", "little_keys", "posts"],
          "properties": {**{k: {"type": "string"} for k in TEXT},
                         "context": {"type": "array", "items": {"type": "string"}},
                         "little_keys": {"type": "array", "items": {"type": "string", "enum": LITTLE}},
                         "posts": {"type": "array", "items": POST}}}

SYSTEM = ("You write The Fine Print's NHL game preview thread for X. Return JSON only.\n\n"
          + (HERE / "previews/BRIEF.md").read_text() + """

The thread is four posts, one card each, in this order: pick, little, ladder, special. Every card's title and line
is still written (xg, funnel, finish and goalies feed the full image and later use).
- pick: headline_card is the hook. It is the most surprising true fact in the facts, stated plainly with a number,
  the way a sharp beat writer would lead. pick_line backs it in one or two sentences (recent results, next meeting).
  The card already shows the modeled winner, the win chance and the projected final score, so do not repeat them there.
- little: little_keys = exactly 8 of the "little" stats, the ones that tell this game's story (extreme ranks, big gaps).
- ladder: league ranks for 5-on-5 shot share, xG share, goal share, high-quality shot share, power play, penalty kill and
  team goals saved above expected (metrics key gsax: positive means the goalies saved more than expected).
- special: each power play against the kill it meets, with where both sit in the league.
- xg: goals against expected goals, for and against, both teams. xg_title is that card's story.
- funnel: at 5-on-5, shot attempts a game, the share that are high-quality, high-quality shots a game, goals a game.
- finish: goals minus expected goals by month. goals: the expected starters (facts.goalies), saved vs. expected, save %.
- headline, storyline, context, stakes are for the full image. context: 2 or 3 short sentences of what's riding on the
  game (recent form from teams.*.recent, standings stakes from listing.stakes, the next meeting if the facts show one).
- posts: exactly 4, one per posted card in the order above. text (X, max 235 characters, no hashtags, no @), text_bsky (Bluesky, max 245,
  may be the same), alt (screen-reader text for the card's main numbers, max 450). Post 1 says who plays, where and
  the start time (listing.time, ET), then tells the story of the game.
  Eric, Dec 12: the captions never say who we think wins. No pick, favorite, prediction or projected score in any
  post's text (the pick card shows it; that is enough). Tell the story without telling us who wins.
  The same goes for every title and line on the cards: the story in plain words, not the method.
  Eric, Dec 12: tell the story of the game (form, streaks, what's at stake, the matchup that decides it). Say little
  about the pick and nothing about how it is made: never "model", "simulated", "sims", "10,000", "win probability",
  "expected goals", "xG", "percent chance". On the cards it is "our pick", never "my". Plain hockey words a casual fan uses
  (chances, good looks, finishing, power play, kills, saves); no stat jargon. Each post's text speaks to its card and
  adds something new; together they read as one story.
Win chance: always the whole percent of sim.model_home_win (home) or 1 minus it (away). Projected final score: sim.pick_final
(the most common score where the pick wins and the total is near the game's projected total; it is not the overall most likely score, so never call it that). Never say "deserve". Home team is listed second ("X at Y").

""" + HUMAN_RULES + "\n" + STORY_RULES)


def tags(F):
    from captions import TEAM_TAGS
    out = []
    for t in (F["away"], F["home"]):
        n = F["teams"][t]["name"]
        tag = TEAM_TAGS.get(n) or TEAM_TAGS.get(n.split()[-1])
        if tag: out.append(tag)
    return " ".join(out)


def numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def known_numbers(F):
    known = set()
    for n in numbers(json.dumps(F)):   # as written, rounded to whole and one decimal
        x = float(n); known |= {n, str(round(x)), f"{x:.1f}", str(abs(round(x))), f"{abs(x):.1f}"}
    for t in F["teams"].values():
        known |= {str(t["pts"] + n) for n in (1, 2)} | {str(abs(t["pts"] - u["pts"])) for u in F["teams"].values()}
        for k in ("gf", "ga", "xf", "xa"):   # last-10 totals: per-game rate x 10
            known.add(str(round(10 * t["metrics"][k]["last10"])))
        known.add(str(sum(r["gf"] for r in t.get("recent", [])[:3])))
        M = t["metrics"]
        for g, x in (("gf", "xf"), ("ga", "xa")):   # the gap column on the xg card
            for w in ("season", "last10"):
                v = M[g][w] - M[x][w]; known |= {f"{v:.2f}", f"{abs(v):.2f}", f"{abs(v):.1f}", str(round(abs(v) * 10))}
        known |= {str(i) for i in range(1, 6)}
    for g in F.get("goalies", {}).values():   # save % written as .897
        if g and g.get("sv"): known.add(f"{1000 * g['sv']:.0f}")
    ph = F["sim"]["model_home_win"]
    known |= {str(round(100 * ph)), str(round(100 - 100 * ph)), "10", "5", "100", "10000", "000"}
    known |= numbers(F.get("listing", {}).get("time", ""))
    return known


def problems(d, F):
    out = [f"{k} is {len(d.get(k, ''))} characters; limit {n}" for k, n in TEXT.items() if len(d.get(k, "")) > n]
    known = known_numbers(F)
    texts = {k: d.get(k, "") for k in TEXT}
    texts.update({f"context{i}": c for i, c in enumerate(d.get("context", []))})
    for i, p in enumerate(d.get("posts", []), 1):
        texts.update({f"post{i}": p["text"], f"post{i}_bsky": p["text_bsky"], f"post{i}_alt": p["alt"]})
        if len(p.get("alt", "")) > 450: out.append(f"post{i} alt is {len(p.get('alt', ''))} characters; limit 450")
        if len(p["text"]) > 235: out.append(f"post{i} text is {len(p['text'])} characters; limit 235")
        if len(p["text_bsky"]) > 245: out.append(f"post{i} text_bsky is {len(p['text_bsky'])} characters; limit 245")
        if "@" in p["text"] or "@" in p["text_bsky"]: out.append(f"post{i}: no @ mentions")
        if "#" in p["text"]: out.append(f"post{i}: no hashtags (they are added automatically)")
    for k, v in texts.items():
        # jargon is for captions; the cards themselves are about expected goals and say so, with a footnote
        out += [f"{k}: {w}" for w in tells(v)] + ([f"{k}: jargon '{w}'" for w in jargon(v)] if k.startswith("post") and "_alt" not in k else [])
        miss = [n for n in numbers(v) if n not in known and n.rstrip("0").rstrip(".") not in known]
        if miss: out.append(f"{k}: numbers not in the facts {miss}")
        if re.search(r"\bdeserv", v, re.I): out.append(f"{k}: says deserve")
    if len(set(d.get("little_keys", []))) != 8: out.append("little_keys must be 8 different stats")
    if len(d.get("posts", [])) != 4: out.append("posts must have 4 entries (one per card)")
    pw = str(round(100 * max(F["sim"]["model_home_win"], 1 - F["sim"]["model_home_win"])))
    for i, p in enumerate(d.get("posts", []), 1):   # Eric, Dec 12: captions never say who we think wins
        for x in (p["text"], p["text_bsky"]):
            hit = re.findall(r"\b(?:picks?|picked|favou?rites?|favored|predict\w*|projected|projection|odds|underdogs?|will win|should win|expect(?:s|ed)? to win)\b", x, re.I)
            if hit: out.append(f"post{i}: names a pick {sorted(set(hit))}")
    for k in TEXT:   # cards too (Eric, Dec 12): no process talk in the card titles and lines
        hit = re.findall(r"\b(?:model\w*|simulat\w*|sims?\b|10,?000|probabilit\w*|xG|my pick)", d.get(k, ""), re.I)
        if hit: out.append(f"{k}: process talk {sorted(set(hit))}")
    for i, p in enumerate(d.get("posts", []), 1):   # Eric, Dec 12: the story, not how the sausage is made
        for x in (p["text"], p["text_bsky"]):
            hit = re.findall(r"\b(?:model\w*|simulat\w*|sims?\b|10,?000|probabilit\w*|expected goals|xG|my pick)", x, re.I)
            if hit: out.append(f"post{i}: process talk {sorted(set(hit))}")
    return out


def thread_order(d):
    return [[k] for k in ORDER[:4]]


def to_copy(d, F):
    """Model JSON -> the renderer's copy.json keys (visual/phone/nhl_preview_xg.py)."""
    L = F.get("listing", {})
    day = dt.date.fromisoformat(F["date"])
    t = L.get("time", "")
    hour = int(t.split(":")[0]) if t[:1].isdigit() else 7
    home = F["teams"][F["home"]]["name"]
    c = {"day": day.strftime("%a %b ") + str(day.day), "through_day": (day - dt.timedelta(days=1)).day,
         "when": " · ".join(x for x in ("Today" if 0 < hour < 5 or hour == 12 else "Tonight", f"{t} PM ET" if t else "", home, L.get("tv", "")) if x),
         "headline": d["headline"], "storyline": d["storyline"], "stakes": d["stakes"],
         "context": "".join(f"<p>{x}</p>" for x in d["context"]),
         "headline_card": d["headline_card"], "v2_pick_line": d["pick_line"], "storyline_card": d["pick_line"],
         "xg_title": d["xg_title"], "xg_line": d["xg_line"], "little_keys": d["little_keys"],
         "x_thread": thread_order(d),
         "posts": d["posts"], "hashtags": tags(F), "written_by": MODEL}
    for k in ("ladder", "little", "finish", "funnel", "special", "goalies"):
        c[f"v2_{k}_title"], c[f"v2_{k}_line"] = d[f"{k}_title"], d[f"{k}_line"]
    for i in range(2, 6):
        c.setdefault(f"card{i}_title", ""); c.setdefault(f"card{i}_line", "")
    return c


def write(folder):
    folder = pathlib.Path(folder); out = folder / "copy.json"
    if out.exists():
        print(f"{out} exists: keeping it"); return 0
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: no copy written"); return 1
    import anthropic
    F = json.loads((folder / "facts.json").read_text())
    ex = EXAMPLE.read_text() if EXAMPLE.exists() else ""
    user = ("Copy Eric approved for a different game (tone, length, how the headlines read together):\n" + ex
            + "\n\nWrite the thread for this game. Facts (every number you use must be here):\n" + json.dumps(F))
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best, bad = None, []
    for _ in range(2):
        try:
            resp = client.messages.create(model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
                                          output_config={"format": {"type": "json_schema", "schema": SCHEMA}})
        except anthropic.APIError as e:
            print(f"Claude error: {e}"); break
        if resp.stop_reason in ("refusal", "max_tokens"):
            print(f"Claude stopped: {resp.stop_reason}"); break
        text = next(b.text for b in resp.content if b.type == "text")
        raw = json.loads(text)
        best = {k: (dedash(v) if isinstance(v, str) else v) for k, v in raw.items()}
        best["context"] = [dedash(x) for x in best["context"]]
        best["posts"] = [{k: dedash(v) for k, v in p.items()} for p in best["posts"]]
        bad = problems(best, F)
        if not bad: break
        print("retrying:", "; ".join(bad))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad)}]
    if not best:
        return 1
    c = to_copy(best, F)
    if bad: c["needs_review"] = bad
    (folder / "draft.json").write_text(json.dumps(best, indent=1, ensure_ascii=False) + "\n")
    out.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out}" + (f" (needs review: {'; '.join(bad)})" if bad else ""))
    return 0


def check(folder):
    folder = pathlib.Path(folder)
    F = json.loads((folder / "facts.json").read_text())
    d = json.loads((folder / "draft.json").read_text())
    bad = problems(d, F)
    print("\n".join(bad) or "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[2]) if sys.argv[1] == "--check" else write(sys.argv[1]))
