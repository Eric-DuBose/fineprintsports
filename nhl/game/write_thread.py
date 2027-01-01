"""Write the copy for one NHL game preview post (X and Bluesky) with Claude.

    python3 nhl/game/write_thread.py <folder with facts.json>          (needs ANTHROPIC_API_KEY)
    python3 nhl/game/write_thread.py --check <folder>                  (same checks on an existing draft.json)

Eric's format (Dec 22 2026): one post with four phone cards: the pick, little things, where they rank, the goalies.
Copy rules: Storyteller brief (nhl/game/previews/BRIEF.md) + house humanizer and caption rules (social/story_rules.py).
Every number must be in the facts. Hashtags (official team slogans) are added here and alt text comes from the facts
(visual/phone/nhl_preview_cards.py), never from the model.
One retry with the problems listed; copy that still fails is written with "needs_review" and does not post.
An existing copy.json is never overwritten (hand edits win).
Backup: with PLAIN_OK=1 (preview_thread.py sets it when puck drop is near), a failed Claude call or copy that fails its
checks is replaced by copy built straight from the facts (plain_copy.py), held to the same checks.
"""
import datetime as dt, json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "social")); sys.path.insert(0, str(ROOT))
from claims import other_goalies  # noqa: E402
from story_rules import HUMAN_RULES, STORY_RULES, jargon, tells, dedash  # noqa: E402

MODEL = "claude-sonnet-5-6"
EXAMPLE = HERE / "previews/2026-12-12_PIT_at_TBL.thread.copy.json"
LITTLE = ["lead_pct", "trail_pct", "first_goal_pct", "win_scoring_first", "win_allowing_first", "comeback_wins", "blown_leads",
          "led_after_2", "trailed_after_2", "p1_diff", "p3_diff", "first5_diff", "past_reg", "one_goal", "after_loss",
          "shg_for", "shg_against", "pen_diff", "extra_attacker_for", "en_against", "home", "road"]
TEXT = {  # key: character limit (cards are phone-first: short headlines, one or two lines of deck)
    "headline_card": 60, "pick_line": 150, "little_title": 60, "little_line": 120, "ladder_title": 52, "ladder_line": 150,
    "goalies_title": 52}
POST = {"type": "object", "additionalProperties": False, "required": ["text", "text_bsky"],
        "properties": {"text": {"type": "string"}, "text_bsky": {"type": "string"}}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": list(TEXT) + ["little_keys", "post"],
          "properties": {**{k: {"type": "string"} for k in TEXT},
                         "little_keys": {"type": "array", "items": {"type": "string", "enum": LITTLE}}, "post": POST}}

SYSTEM = ("You write The Fine Print's NHL game preview for X and Bluesky. Return JSON only.\n\n"
          + (HERE / "previews/BRIEF.md").read_text() + """

The preview is one post carrying four cards, in this order: pick, little, ladder, goalies.
- pick: headline_card is the hook. It is the most surprising true fact in the facts, stated plainly with a number,
  the way a sharp beat writer would lead. pick_line backs it in one or two sentences (recent results, next meeting).
  The card already shows the modeled winner, the win chance and the three most likely final scores, so do not repeat them there.
- little: little_keys = exactly 8 of the "little" stats, the ones that tell this game's story (extreme ranks, big gaps).
  "tied" counts the other teams with the same number. When it isn't 0, say "tied for the most in the NHL" (or "tied for 3rd"),
  never that the team leads the league or has the most. This goes for every text, the post included.
- ladder: league ranks for 5-on-5 shot share, chance share, best-chance share and goal share, power play, penalty kill and
  team goals saved against an average goalie (metrics key gsax: positive means the goalies saved more than average).
- goalies: goalies_title compares the two goalies in facts.goalies, by last name, on goals saved against an average
  goalie, save percentage or the last 10. The card says whether they are confirmed, so never write that either one starts.
  When either goalie in facts.goalies is null there is no goalies card: make goalies_title "The goalies tonight".
  Never name a goalie who is not in facts.goalies, in any text.
- recent lists only the last five games. For any streak use won_in_a_row or winless_in, which count the whole run.
- post: the caption for all four cards. text (X, max 235 characters, no hashtags, no @), text_bsky (Bluesky, max 245, may be
  the same). Say who plays, where and the start time (listing.time, ET), then tell the one story of the game.
  Eric, Dec 12: the caption never says who we think wins. No pick, favorite, prediction or projected score
  (the pick card shows it; that is enough). Tell the story without telling us who wins.
  The same goes for every title and line on the cards: the story in plain words, not the method.
  Eric, Dec 12: tell the story of the game (form, streaks, what's at stake, the matchup that decides it). Say little
  about the pick and nothing about how it is made: never "model", "simulated", "sims", "10,000", "win probability",
  "expected goals", "xG", "percent chance". On the cards it is "our pick", never "my". Plain hockey words a casual fan uses
  (chances, good looks, finishing, power play, kills, saves); no stat jargon.
Win chance: always the whole percent of sim.model_home_win (home) or 1 minus it (away). The card's three
most likely finals are sim.top_finals; there is no score pick, so never write a predicted or projected score.
Never say "deserve". Home team is listed second ("X at Y").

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


def question_room(F):
    """Caption limits that leave space for an approved Game of the Night question under the caption (social/gotn_thread.py)."""
    import gotn_thread
    q = gotn_thread.question("nhl", F["date"], ROOT, game=f"{F['away']}@{F['home']}")
    if not q:
        return []
    spare = len(q) + 1 + len(" ".join(x for x in (tags(F), "#NHL") if x)) + 1
    return [("text", min(235, 280 - spare)), ("text_bsky", min(245, 300 - spare))]


def room_problems(d, F):
    return [f"post {k} is {len(d['post'][k])} characters; limit {n}" for k, n in question_room(F) if len(d["post"][k]) > n]


def false_lead(text, F):
    """Sentences that give one team a league lead it shares (Jan 1 2027: "Florida leads the NHL with 13 comeback wins"; two others had 13)."""
    shared = {n for t in F.get("teams", {}).values() for v in t.get("little", {}).values() if v.get("rank") == 1 and v.get("tied") for n in [str(v["disp"]).lstrip("+")]}
    return [s for s in re.split(r"(?<=[.!?;])\s+", text) if shared & set(re.findall(r"\d+(?:-\d+)*", s))
            and re.search(r"\b(?:most|fewest|best|leads?|leading|top)\b", s, re.I) and not re.search(r"\btied?\b|\bties\b|\bshares?\b|\bamong\b", s, re.I)]


def problems(d, F):
    out = [f"{k} is {len(d.get(k, ''))} characters; limit {n}" for k, n in TEXT.items() if len(d.get(k, "")) > n]
    known = known_numbers(F)
    texts = {k: d.get(k, "") for k in TEXT}
    p = d.get("post") or {"text": "", "text_bsky": ""}
    texts.update(post=p["text"], post_bsky=p["text_bsky"])
    for k, n in (("text", 235), ("text_bsky", 245)):
        if not p[k]: out.append(f"post {k} is empty")
        if len(p[k]) > n: out.append(f"post {k} is {len(p[k])} characters; limit {n}")
        if "@" in p[k]: out.append(f"post {k}: no @ mentions")
        if "#" in p[k]: out.append(f"post {k}: no hashtags (they are added automatically)")
    for k, v in texts.items():
        # jargon is for captions; the cards themselves are about expected goals and say so, with a footnote
        out += [f"{k}: {w}" for w in tells(v)] + ([f"{k}: jargon '{w}'" for w in jargon(v)] if k.startswith("post") else [])
        miss = [n for n in numbers(v) if n not in known and n.rstrip("0").rstrip(".") not in known]
        if miss: out.append(f"{k}: numbers not in the facts {miss}")
        out += [f"{k}: says a team leads the league when it is tied: {s}" for s in false_lead(v, F)]
        if re.search(r"\bdeserv", v, re.I): out.append(f"{k}: says deserve")
    out += other_goalies(texts.values(), F)
    if len(set(d.get("little_keys", []))) != 8: out.append("little_keys must be 8 different stats")
    for x in (p["text"], p["text_bsky"]):   # Eric, Dec 12: captions never say who we think wins
        hit = re.findall(r"\b(?:picks?|picked|favou?rites?|favored|predict\w*|projected|projection|odds|underdogs?|will win|should win|expect(?:s|ed)? to win)\b", x, re.I)
        if hit: out.append(f"post: names a pick {sorted(set(hit))}")
    for k, v in texts.items():   # Eric, Dec 12: the story, not how the sausage is made (captions and card text)
        hit = re.findall(r"\b(?:model\w*|simulat\w*|sims?\b|10,?000|probabilit\w*|xG|expected goals|my pick)", v, re.I)
        if hit: out.append(f"{k}: process talk {sorted(set(hit))}")
    return out


def to_copy(d, F):
    """Model JSON -> the copy.json keys the cards read (visual/phone/nhl_preview_cards.py)."""
    L = F.get("listing", {})
    day = dt.date.fromisoformat(F["date"])
    t = L.get("time", "")
    hour = int(t.split(":")[0]) if t[:1].isdigit() else 7
    return {"day": day.strftime("%a %b ") + str(day.day),
            "when": " · ".join(x for x in ("Today" if 0 < hour < 5 or hour == 12 else "Tonight", f"{t} PM ET" if t else "",
                                           F["teams"][F["home"]]["name"], L.get("tv", "")) if x),
            "headline_card": d["headline_card"], "v2_pick_line": d["pick_line"], "little_keys": d["little_keys"],
            "v2_little_title": d["little_title"], "v2_little_line": d["little_line"], "v2_ladder_title": d["ladder_title"],
            "v2_ladder_line": d["ladder_line"], "v2_goalies_title": d["goalies_title"],
            "post": d["post"], "hashtags": tags(F), "written_by": MODEL}


def plain(folder, F):
    """The no-model backup. 0 when it wrote copy.json, 1 when it isn't time for it yet or it fails the checks."""
    if os.environ.get("PLAIN_OK") != "1":
        return 1
    import plain_copy
    d = plain_copy.draft(F)
    bad = problems(d, F)
    if bad:
        print("plain copy failed its checks:", "; ".join(bad)); return 1
    (folder / "draft.json").write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    (folder / "copy.json").write_text(json.dumps({**to_copy(d, F), "written_by": "plain_copy"}, indent=1, ensure_ascii=False) + "\n")
    print("::warning title=NHL preview used backup copy::Claude did not write it; the caption was built from the facts")
    return 0


def write(folder):
    folder = pathlib.Path(folder); out = folder / "copy.json"
    if out.exists():
        print(f"{out} exists: keeping it"); return 0
    F = json.loads((folder / "facts.json").read_text())
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: no copy from Claude"); return plain(folder, F)
    import anthropic
    ex = EXAMPLE.read_text() if EXAMPLE.exists() else ""
    user = ("Copy Eric approved for a different game (tone, length, how the headlines read together):\n" + ex
            + "\n\nWrite the preview for this game. Facts (every number you use must be here):\n"
            + json.dumps({k: v for k, v in F.items() if k not in ("model_starters", "roster_goalies")}))   # those two are for the checks
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best, bad = None, []
    for _ in range(2):
        try:
            resp = client.messages.create(model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
                                          output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}})
        except anthropic.APIError as e:
            print(f"Claude error: {e}"); break
        if resp.stop_reason in ("refusal", "max_tokens", "schema_enforcement_failed"):
            print(f"Claude stopped: {resp.stop_reason}"); break
        text = next(b.text for b in resp.content if b.type == "text")
        raw = json.loads(text)
        best = {k: (dedash(v) if isinstance(v, str) else v) for k, v in raw.items()}
        best["post"] = {k: dedash(v) for k, v in best["post"].items()}
        bad = problems(best, F)
        tight = room_problems(best, F)   # asks for a shorter caption; never holds the preview
        if not (bad or tight): break
        print("retrying:", "; ".join(bad + tight))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad + tight)}]
    if (bad or not best) and plain(folder, F) == 0:
        return 0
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
