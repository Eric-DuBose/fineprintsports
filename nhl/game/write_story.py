"""Write the copy for one NHL recap with Claude (used by the automatic game-end pipeline, nhl/game/live.py).

Usage: python nhl/game/write_story.py GAME_ID [--gotn]     (needs ANTHROPIC_API_KEY)

Reads the facts the recap prints (recap.py GAME_ID --facts) and writes nhl/game/stories/GAME_ID.json with
fine_print, calls, vt, post and alt. Every field is length-checked; a field that still fails after one retry is
dropped, so the recap falls back to its automatic copy. A story already on file is never overwritten (hand edits win).
Exit code 0 = story written (maybe partial), 1 = no story (the recap still renders with automatic copy).
"""
import json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
LIMITS = {"fine_print": 260, "vt": 220, "post": 150, "alt": 420, "call_big": 7, "call_text": 62}
EXAMPLE = "2026020470"

SYSTEM = """You write the copy for The Fine Print's NHL game recap graphic (X and Bluesky: @FinePrintSports).
House style:
- Stats-focused but conversational. Neutral: never take a side, never "we", no fan voice, no puns, nothing corny.
- Never say a team "deserved" to win or lose, or that the "right" team won. "Deserve to Win" is only the meter's name.
- Plain words, real numbers over adjectives. xG means expected goals; spell it out the first time in fine_print.
- Every fact must come from the data given. Never guess a stat, name, time or record. If unsure, leave it out.
- Must not sound like an AI wrote it: no "a tale of", "in a game that", "showcased", "when it mattered most",
  em-dash flourishes, or rhetorical questions.
Fields:
- fine_print: 1 to 2 sentences, at most 260 characters. The hook under the score: the one thing the box score hides.
- calls: exactly 4 callouts, each [big, text]. big is a number at most 7 characters (e.g. "93%", "38-18", "2.54");
  text at most 62 characters says what it is. No two callouts about the same stat.
- vt: 1 to 2 sentences, at most 220 characters, starting "Replaying every shot at league-average goaltending, "
  and giving the Deserve to Win percentage for one team, then what the finishing or goaltending did.
- post: the social post hook, at most 150 characters. Lead with the most surprising true fact, then a reason to open
  the image. Not clickbait. Do not repeat the final score (it is added above the hook). No hashtags or @handles.
- alt: alt text for the image, at most 420 characters: what the graphic shows and the key numbers. The graphic has the
  final score, win chance after every goal, Deserve to Win with a grid of simulated scores, a rink map of goals and
  chances, a table of team chances, every shot in order, three stars and goaltenders."""

sys.path.insert(0, str(HERE.parent.parent / "social"))
from story_rules import STORY_RULES  # noqa: E402
SYSTEM += ("\n\nThe post field is the social caption's story line. It must follow these rules "
           "(the Copy Editor checks every post against them):\n" + STORY_RULES)

SCHEMA = {
    "type": "object",
    "properties": {
        "fine_print": {"type": "string"}, "vt": {"type": "string"}, "post": {"type": "string"}, "alt": {"type": "string"},
        "calls": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
    },
    "required": ["fine_print", "calls", "vt", "post", "alt"],
    "additionalProperties": False,
}


def problems(d):
    out = [f"{f} is {len(d.get(f, ''))} characters; the limit is {LIMITS[f]}" for f in ("fine_print", "vt", "post", "alt")
           if len(d.get(f, "")) > LIMITS[f]]
    c = d.get("calls", [])
    if len(c) != 4 or any(len(x) != 2 for x in c):
        out.append("calls must be exactly 4 [big, text] pairs")
    else:
        out += [f"call {i + 1} big '{b}' is over {LIMITS['call_big']} characters" for i, (b, t) in enumerate(c) if len(b) > LIMITS["call_big"]]
        out += [f"call {i + 1} text is {len(t)} characters; limit {LIMITS['call_text']}" for i, (b, t) in enumerate(c) if len(t) > LIMITS["call_text"]]
    if not d.get("vt", "").startswith("Replaying every shot at league-average goaltending, "):
        out.append("vt must start with 'Replaying every shot at league-average goaltending, '")
    for w in ("deserved", "deserve to win", "right team"):
        for f in ("fine_print", "post", "vt"):
            if w in d.get(f, "").lower():
                out.append(f"{f} must not say '{w}'")
    return out


def main(gid, gotn):
    out = HERE / f"stories/{gid}.json"
    if out.exists():
        print(f"{out.relative_to(HERE.parent.parent)} already exists: keeping it"); return 0
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: skipping Claude copy"); return 1
    import anthropic
    r = subprocess.run([sys.executable, str(HERE / "recap.py"), str(gid), "--facts"] + (["--gotn"] if gotn else []),
                       capture_output=True, text=True)
    if r.returncode:
        print("facts failed:", r.stderr[-800:]); return 1
    facts = r.stdout.strip().splitlines()[-1]
    ex = (HERE / f"stories/{EXAMPLE}.json")
    example = json.dumps({k: v for k, v in json.loads(ex.read_text()).items() if k in ("fine_print", "calls", "vt")}, ensure_ascii=False) if ex.exists() else ""
    user = (("Approved copy from an earlier recap, for tone and length (a different game):\n" + example + "\n\n") if example else "") + \
           f"Write the copy for game {gid}" + (" (tonight's Game of the Night)" if gotn else "") + \
           ".\nFacts (computed by our models; percentages are 0-100):\n" + facts
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best = None
    for attempt in range(2):
        try:
            resp = client.beta.messages.create(  # same call as nfl/write_story.py
                model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
                output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        except anthropic.APIError as e:
            print(f"Claude error: {e}"); break
        if resp.stop_reason in ("refusal", "max_tokens"):
            print(f"Claude stopped: {resp.stop_reason}"); break
        text = next(b.text for b in resp.content if b.type == "text")
        best = json.loads(text)
        bad = problems(best)
        if not bad:
            break
        print("retrying:", "; ".join(bad))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad)}]
    if not best:
        return 1
    bad = problems(best)
    story = {k: v for k, v in best.items() if v and not any(b.startswith(k) or b.startswith(k.rstrip("s")) for b in bad)}
    story["written_by"] = MODEL
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(story, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out.name}" + (f" (dropped: {'; '.join(bad)})" if bad else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], "--gotn" in sys.argv))
