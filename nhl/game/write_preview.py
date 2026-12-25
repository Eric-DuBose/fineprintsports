"""Write the copy for one single-game NHL preview with Claude (prototype; posts nothing).

    python3 nhl/game/write_preview.py out/preview/<date>_<A>_at_<H>/facts.json     (needs ANTHROPIC_API_KEY)

System prompt = the Storyteller's brief (nhl/game/previews/BRIEF.md) + the house humanizer and caption rules.
The approved Boston at Tampa Bay set (nhl/game/previews/2026-12-10_BOS_at_TBL.copy.json) is the tone and length example.
Checks: lengths, AI tells, jargon, and every number in the copy must appear in the facts (or be a points total the
standings imply). One retry with the problems listed; then the copy is written with "needs_review" set, and the slate
still renders. An existing copy.json is never overwritten (hand edits win).
"""
import json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "social"))
from story_rules import HUMAN_RULES, STORY_RULES, jargon, tells, dedash  # noqa: E402

MODEL = "claude-sonnet-5-6"
EXAMPLE = HERE / "previews/2026-12-10_BOS_at_TBL.copy.json"
TEXT = ["headline", "storyline", "stakes", "headline_card", "storyline_card", "card2_title", "card2_line", "card3_title",
        "card3_line", "card4_title", "card4_line", "card5_title", "card5_line", "ig_caption"]
LIMITS = {"headline": 70, "storyline": 260, "stakes": 140, "headline_card": 52, "storyline_card": 200, "ig_caption": 400,
          **{f"card{i}_title": 52 for i in range(2, 6)}, **{f"card{i}_line": 180 for i in range(2, 6)}}
CARDS = ["hook", "h2h", "special", "play", "goalies"]
SCHEMA = {"type": "object", "additionalProperties": False, "required": TEXT + ["order"],
          "properties": {**{k: {"type": "string"} for k in TEXT},
                         "order": {"type": "array", "items": {"type": "string", "enum": CARDS}}}}

SYSTEM = ("You write the copy for The Fine Print's single-game NHL preview: five phone cards and one full image, "
          "posted as an Instagram carousel. Return JSON only.\n\n" + (HERE / "previews/BRIEF.md").read_text()
          + "\n\nKeys: headline (full image), storyline (the full image's Fine Print line), stakes (standings, from "
          "listing.stakes and points only), headline_card + storyline_card (card 1, the hook), card2 = special teams, "
          "card3 = 5-on-5 play driving, card4 = goalies, card5 = head to head (each _title is the card's story as a "
          "sentence, _line backs it), order (hook first), ig_caption.\n\n" + HUMAN_RULES + "\n" + STORY_RULES)


def numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def problems(d, facts_text, F):
    out = [f"{k} is {len(d.get(k, ''))} characters; limit {n}" for k, n in LIMITS.items() if len(d.get(k, "")) > n]
    known = set()
    for n in numbers(facts_text):   # as written, rounded to whole and one decimal
        x = float(n); known |= {n, str(round(x)), f"{x:.1f}", str(abs(round(x)))}
    for t in F["teams"].values():
        known |= {str(t["pts"] + n) for n in (1, 2)} | {str(abs(t["pts"] - u["pts"])) for u in F["teams"].values()}
        for k in ("gf", "ga"):   # last-10 totals: per-game rate x 10
            known.add(str(round(10 * t["metrics"][k]["last10"])))
    known |= {str(round(100 * F["sim"]["model_home_win"])), str(round(100 - 100 * F["sim"]["model_home_win"])), "10", "5"}
    for k in TEXT:
        v = d.get(k, "")
        out += [f"{k}: {w}" for w in tells(v)] + [f"{k}: jargon '{w}'" for w in jargon(v)]
        miss = [n for n in numbers(v) if n not in known and n.rstrip("0").rstrip(".") not in known]
        if miss: out.append(f"{k}: numbers not in the facts {miss}")
        if re.search(r"\bdeserv", v, re.I): out.append(f"{k}: says deserve")
    if not d.get("order") or d["order"][0] != "hook" or sorted(d["order"]) != sorted(CARDS):
        out.append("order must list all five cards, hook first")
    return out


def main(path):
    path = pathlib.Path(path); out = path.parent / "copy.json"
    if out.exists():
        print(f"{out} exists: keeping it"); return 0
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: no copy written"); return 1
    import anthropic
    F = json.loads(path.read_text())
    facts_text = json.dumps(F)
    ex = EXAMPLE.read_text() if EXAMPLE.exists() else ""
    user = ("Approved copy for a different game (tone, length and how the five headlines read as one front page):\n"
            + ex + "\n\nWrite the copy for this game. Facts (every number you use must be here):\n" + facts_text)
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best, bad = None, []
    for _ in range(2):
        try:
            resp = client.messages.create(model=MODEL, max_tokens=8000, system=SYSTEM, messages=messages,
                                          output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}})
        except anthropic.APIError as e:
            print(f"Claude error: {e}"); break
        if resp.stop_reason in ("refusal", "max_tokens", "schema_enforcement_failed"):
            print(f"Claude stopped: {resp.stop_reason}"); break
        text = next(b.text for b in resp.content if b.type == "text")
        best = {k: (dedash(v) if isinstance(v, str) else v) for k, v in json.loads(text).items()}
        bad = problems(best, facts_text, F)
        if not bad: break
        print("retrying:", "; ".join(bad))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad)}]
    if not best:
        return 1
    L = F.get("listing", {})
    home = F["teams"][F["home"]]["name"]
    day = __import__("datetime").date.fromisoformat(F["date"])
    best.update(day=day.strftime("%a %b ") + str(day.day), through_day=(day - __import__("datetime").timedelta(days=1)).day,
                when=f"Tonight · {L.get('time', '')} PM ET · {home} · {L.get('tv', '')}".replace(" ·  · ", " · "),
                written_by=MODEL)
    if bad: best["needs_review"] = bad
    out.write_text(json.dumps(best, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out}" + (f" (needs review: {'; '.join(bad)})" if bad else ""))
    return 0


def check(copy_path):
    """--check <copy.json>: the same checks on hand-written or Storyteller copy (facts.json beside it)."""
    c = pathlib.Path(copy_path); F = json.loads((c.parent / "facts.json").read_text())
    bad = problems(json.loads(c.read_text()), json.dumps(F), F)
    print("\n".join(bad) or "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(check(sys.argv[2]) if sys.argv[1] == "--check" else main(sys.argv[1]))
