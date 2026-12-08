"""One-sentence hook for a post, written by Claude from facts our own tables computed.

hook(plain, facts, what, max_chars) -> str. Uses ANTHROPIC_API_KEY when set; with no key, or on ANY error,
returns `plain` (the data-driven fallback line), so a missing secret never blocks a post.
Default model is haiku (NBA/NHL); NFL callers pass model=TOP_MODEL (opus).
Output is scrubbed: no @mentions, no hashtags (those are added by the caller from official team tags).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


TOP_MODEL = "claude-opus-5-5"


def scrub(s):
    s = re.sub(r"(^|\s)[@#]\w+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def hook(plain, facts, what, max_chars=170, model="claude-haiku-5-5"):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return plain
    try:
        import anthropic
        r = anthropic.Anthropic().messages.create(
            model=model, max_tokens=2000,
            system=("You write the one-sentence hook above a sports graphic post for The Fine Print (stats-focused, conversational, "
                    "never clickbait). Use ONLY the facts given; do not invent numbers. Never say a team deserved or did not deserve "
                    "a result. No hashtags, no @mentions, no emoji. Reply with the sentence only."),
            messages=[{"role": "user", "content": f"Post: {what}\nFacts: {json.dumps(facts)}\nPlain version: {plain}\n"
                                                  f"Write one sentence, at most {max_chars} characters."}])
        if r.stop_reason != "end_turn":  # max_tokens etc: the text may be cut off mid-sentence
            print(f"[hook] fallback copy (stop_reason={r.stop_reason})")
            return plain
        s = scrub(next(b.text for b in r.content if b.type == "text")).strip('"')
        if not (20 <= len(s) <= max_chars):
            return plain
        from copycheck import problems
        if problems(s):  # same gate the post goes through: never return a fragment
            print(f"[hook] fallback copy (failed copy check: {problems(s)[0]})")
            return plain
        return s
    except Exception as e:  # noqa: BLE001
        print(f"[hook] fallback copy ({type(e).__name__})")
        return plain
