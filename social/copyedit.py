"""Copy Editor gate: a second model reads every caption, with the data and the graphic, before anything posts.

Runs inside social/post.py after the mechanical checks (no_mentions, copycheck), for every sport and post type.
The Copy Editor role is .claude/agents/copy-editor.md; its job description is the system prompt here, plus the
caption rules in story_rules.py.

edit(text, kind, facts=None, alt="", png=None, headline=None, plain=None) -> (final_text or None, report)

A caption is split into   head  (headline / "Game of the Night" / final score: short lines, no sentence)
                          story (the prose lines: the part a model wrote and the part that goes wrong)
                          foot  (the "Today's Fine Print" sign-off and the hashtag line)
The editor may only touch the story. Its verdict:
  PASS  story is fine: posted as written.
  FIX   story rewritten. The rewrite must pass the mechanical checks, keep every number traceable to the caption,
        the facts or the alt text, and stay under 280 on X; if it doesn't, we fall back (below).
        One retry: the editor gets the reasons its rewrite failed and writes another.
  FAIL  story can't be saved: fall back.
  HOLD  the headline or score doesn't match the graphic: post nothing (returns None).
Fallback (last resort, Eric wants a real hook on every post): the plain data story line the caption writer built
(`plain`, no model in it), else the headline and hashtags alone. If the caption has no head line, `headline`
(from the caption file) is used; with neither, the post is held.
No ANTHROPIC_API_KEY, or any API error: the caption can't be checked, so the same fallback applies.

Model: claude-sonnet-5-6 (one call per post, roughly 1 to 2 cents with the image). Routine runs stay on cheap models;
see "Models" in social/README.md.

Try it:  python social/copyedit.py "caption text" [--png path] [--facts file.json]
"""
import base64, io, json, os, pathlib, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from copycheck import problems, _is_tags, _is_footer, _lines  # noqa: E402
from story_rules import STORY_RULES, jargon  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = "claude-sonnet-5-6"
LIMIT = 280

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "FIX", "FAIL", "HOLD"]},
        "problems": {"type": "array", "items": {"type": "string"}},
        "story": {"type": "string"},
        "graphic_errors": {"type": "array", "items": {"type": "string"}},
        "page_flaws": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "problems", "story", "graphic_errors", "page_flaws"],
    "additionalProperties": False,
}


def role():
    """The Copy Editor's job description from .claude/agents/copy-editor.md (frontmatter stripped)."""
    f = ROOT / ".claude/agents/copy-editor.md"
    t = f.read_text() if f.exists() else ""
    return re.sub(r"^---.*?---\s*", "", t, flags=re.S).strip()


SYSTEM = role() + "\n\n" + STORY_RULES + """

## This job: the caption gate before a post goes public
You get a social post caption for one graphic, the data behind it and (usually) the graphic itself.
The caption has a HEAD (headline / score), a STORY (one or two sentences) and a FOOT (sign-off and hashtags).
You judge and may rewrite only the STORY. Code adds the head and foot back.

Read it as a casual fan scrolling X would. Then return:
- PASS if the story is clear in one read, correct against the data and the graphic, and follows every rule above.
- FIX if anything is confusing, jargon-heavy, wrong, clumsy, a quip, or off-brand, and you can fix it. Put the full
  corrected story in "story": one or two short plain sentences, at most 200 characters, using only numbers that appear
  in the caption, the facts or the alt text, written the same way (you may round a decimal to a whole number).
  Prefer the simple story: who's on top, who's hot, what's at stake; or for a recap, what happened and why to open it.
- FAIL only if no true story at all can be written from the caption, facts, alt text and graphic (almost never).
  Prefer FIX: every post should go out with a hook, so when the story is bad, write a better one.
- HOLD only if the HEAD itself is wrong: the score, teams or date don't match the graphic or the data.
How to edit:
- Edit lightly. If the writer's hook is true, clear and checkable, keep it and fix only what is wrong. Never swap a
  specific story (a streak, a comeback, a big night) for a generic one (restating the standings or the table) unless
  the hook itself is wrong or can't be checked. Every post needs its own hook.
- A FIX must be clearly better for a casual fan, not just different. Small style preferences are a PASS.
- Facts (including last night's results, streaks and the day's log when given), the alt text and the graphic are all
  checkable sources. A name, score or streak in none of them can't be checked: cut it or HOLD if it's the headline.
- Don't explain our models ("replaying every shot", "based on the shots alone") and don't quote model numbers a fan
  can't read (expected goals like 3.58 to 3.42, expected points). Shots, scores, streaks, records and a win chance
  as a whole percent are fine.
"story" is published exactly as you return it, word for word. Put only the finished caption line in it: one version,
one paragraph, no notes to anyone, no labels, no "rewrite below", no copy of the old story above the new one. Anything
you want to say about the edit goes in "problems".
List each problem you found in "problems" (empty for PASS). For PASS, return the story unchanged.

## The graphic itself
"graphic_errors" HOLDS the whole post, so it is only for something printed on the image that a reader would call a
mistake: a statement that the graphic itself or the facts prove false, a number that contradicts another number on the
same graphic, or text that overlaps or is cut off so it can't be read. Name the words on the graphic and what proves them
wrong. Leave it empty for anything else: style, spacing, wording, rounding, two stats that count different things, or
something you can't verify. The facts may be from before the game, so a streak or record on a recap that includes this
game is not an error. A missed post costs us too: if you are not sure, put it in "problems" instead.

Most posts carry phone cards, and each one is attached with a label. When there is also an image labeled WEBSITE PAGE, it is
not in the post; it goes on our website. Read it too:
- A wrong statement or number goes in "graphic_errors" whichever image it is on, because the cards and the page share the same data.
  So does a number on a card that contradicts the page.
- Text that overlaps or is cut off goes in "graphic_errors" when it is on an image in the post, and in "page_flaws" when it is
  only on the WEBSITE PAGE. "page_flaws" never holds the post; it tells us to fix the page. Leave it empty when no such image is attached."""


# ---------- splitting ----------
def _is_head(ln):
    words = ln.split()
    return (len(words) <= 12 and not ln.rstrip().endswith((".", "!", "?")) and ". " not in ln
            and not _is_tags(ln) and not _is_footer(ln))


def split(text):
    """(head lines, story lines, foot lines). Head = leading short non-sentence lines."""
    lines = _lines(text)
    head, story, foot = [], [], []
    for i, ln in enumerate(lines):
        if _is_tags(ln) or _is_footer(ln):
            foot.append(ln)
        elif not story and _is_head(ln):
            head.append(ln)
        else:
            story.append(ln)
    return head, story, foot


def assemble(original, head, story, foot):
    """Rebuild the caption, keeping the original's exact sign-off/tag block."""
    lines = _lines(original)
    first_foot = next((i for i, ln in enumerate(lines) if _is_tags(ln) or _is_footer(ln)), None)
    tail = ""
    if first_foot is not None:
        anchor = lines[first_foot]
        tail = original[original.index(anchor):].strip() if anchor in original else "\n\n".join(foot)
    body = "\n\n".join(x for x in ["\n\n".join(head), "\n\n".join(story)] if x)
    return "\n\n".join(x for x in [body, tail] if x)


def fallback(original, headline=None, plain=None):
    """Last resort. First the plain data story line the caption writer built (no model in it, jargon-free),
    then the bare headline + tags. None if there's no headline at all (post is held)."""
    head, _, foot = split(original)
    if not head and headline:
        head = [headline]
    if not head:
        return None
    if plain:
        t = assemble(original, head, [plain], foot)
        if not problems(t) and len(t) + t.count("⬇") <= LIMIT:
            return t
    return assemble(original, head, [], foot)


def compact(facts, limit=400):
    """The short entries of a facts dict (what a caption could cite), for storing beside the caption."""
    out = {}
    for k, v in (facts or {}).items():
        try:
            j = json.dumps(v, default=str)
            if len(j) <= limit:
                out[k] = json.loads(j)
        except (TypeError, ValueError):
            pass
    return out


# ---------- number guard ----------
NUM = re.compile(r"\d+(?:[.,]\d+)?")


def _nums(s):
    s = re.sub(r"\b(?:76|49)ers\b", "", s or "")  # team names, not numbers
    return [n.replace(",", "") for n in NUM.findall(s)]


def allowed_numbers(*sources):
    ok = set()
    for src in sources:
        for n in _nums(src if isinstance(src, str) else json.dumps(src, default=str)):
            try:
                x = float(n)
            except ValueError:
                continue
            ok |= {n, str(round(x)), f"{x:g}"}
            if 0 < x < 1:  # a 0-1 probability can be written as a percent
                ok |= {str(round(x * 100)), f"{x * 100:.1f}".rstrip("0").rstrip(".")}
    return ok


def untraceable(story, allowed):
    return [n for n in _nums(story) if n not in allowed and f"{float(n):g}" not in allowed]


# ---------- model ----------
def _image_block(png, wide=1200):
    try:
        from PIL import Image
        im = Image.open(png).convert("RGB")
        if im.width > wide:
            im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
        return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                            "data": base64.standard_b64encode(buf.getvalue()).decode()}}
    except Exception as e:  # noqa: BLE001  the graphic is a help, not a requirement
        print(f"[copy-editor] graphic not attached ({type(e).__name__})")
        return None


def images(png, page=None):
    """What the editor sees: every image in the post, labeled, then the website page if the post doesn't carry it (Eric, Dec 28 2026:
    it used to see only the page, never the phone cards that went out). Phone cards are 1080 wide and made to be read small, so 800 is enough."""
    cards = list(png) if isinstance(png, (list, tuple)) else [png] if png else []
    out, n = [], 0
    for i, p in enumerate(cards, 1):
        b = _image_block(p, 800 if len(cards) > 1 or page else 1200)
        if b: n += 1; out += [{"type": "text", "text": f"IMAGE {i} OF {len(cards)} IN THE POST:"}, b]
    b = _image_block(page) if page else None
    return out + ([{"type": "text", "text": "WEBSITE PAGE (not in the post):"}, b] if b else []), n


def ask(kind, head, story, foot, facts, alt, png, retry=None, page=None):
    """One Copy Editor call. Returns the parsed verdict dict, or raises. png: the image, or the list of images, in the post.
    retry = (rejected story, reasons): a second pass that must write a story that clears the code checks."""
    import anthropic
    content, img = images(png, page)
    content.append({"type": "text", "text": (
        f"Post type: {kind}\n\nHEAD:\n" + ("\n".join(head) or "(none)") + "\n\nSTORY:\n" + "\n".join(story) +
        "\n\nFOOT:\n" + "\n".join(foot) + "\n\nFacts (from our tables; numbers here are safe to use):\n" +
        json.dumps(facts or {}, ensure_ascii=False, default=str) + "\n\nAlt text of the graphic:\n" + (alt or "(none)") +
        (f"\n\nThe post's {img} image(s) are attached above." if img else "\n\nNo graphic attached.") +
        (f"\n\nYour earlier rewrite was rejected by the code checks:\n{retry[0]}\nReasons: {'; '.join(retry[1])}\n"
         "Return FIX with a new story that fixes these." if retry else ""))})
    r = anthropic.Anthropic().beta.messages.create(
        model=MODEL, max_tokens=4000, system=SYSTEM, messages=[{"role": "user", "content": content}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if r.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={r.stop_reason}")
    return json.loads(next(b.text for b in r.content if b.type == "text"))


def check_story(text, head, foot, new_story, facts, alt):
    """Code checks on a rewritten story. Returns (caption, reasons it can't post)."""
    new = assemble(text, head, new_story, foot)
    guard = problems(new) + [f"jargon: {j}" for j in jargon(" ".join(new_story))]
    guard += [f"number {n} not in the caption, facts or alt text" for n in
              untraceable(" ".join(new_story), allowed_numbers(text, facts or {}, alt or ""))]
    if len(new_story) > max(1, len(split(text)[1])):   # an extra paragraph is a note or a second version (Dec 22 2026)
        guard.append("the story must be one paragraph: return only the finished caption line, one version, no notes")
    if re.search(r"[#@]\w", " ".join(new_story)):
        guard.append("hashtag or @ in the story")
    if len(new) + new.count("⬇") > LIMIT:
        guard.append(f"over {LIMIT} characters")
    return new, guard


def edit(text, kind="post", facts=None, alt="", png=None, headline=None, plain=None, _ask=None, page=None):
    """Run the gate. Returns (text to post or None to hold, report dict).
    Order: editor PASS -> as written; FIX -> rewrite (checked by code; one retry with the reasons if it fails);
    then the plain data story line (`plain`); then headline + tags; HOLD -> nothing."""
    head, story, foot = split(text)
    rep = {"model": MODEL, "before": text}

    def done(final, verdict, why=()):
        rep.update(verdict=verdict, after=final, problems=list(why))
        return final, rep

    if not story:  # nothing a model wrote: headline + tags only
        return done(text, "PASS", ["no story line to check"])
    if not os.environ.get("ANTHROPIC_API_KEY") and _ask is None:
        return done(fallback(text, headline, plain), "UNCHECKED", ["ANTHROPIC_API_KEY not set: plain caption"])
    call = _ask or ask
    why, retry = [], None
    for attempt in range(2):
        try:
            v = call(kind, head, story, foot, facts, alt, png, retry, **({"page": page} if page else {}))
        except Exception as e:  # noqa: BLE001
            why.append(f"Copy Editor unavailable ({type(e).__name__}: {str(e)[:120]})")
            return done(fallback(text, headline, plain), "UNCHECKED", why)
        why += [str(p) for p in v.get("problems", []) if str(p) not in why]
        verdict = v.get("verdict")
        wrong = [str(g) for g in v.get("graphic_errors") or [] if str(g).strip()] if png else []
        flaws = [str(g) for g in v.get("page_flaws") or [] if str(g).strip()] if page else []
        if flaws: rep["page_flaws"] = flaws
        if wrong:
            rep["graphic_errors"] = wrong
            return done(None, "HOLD", [f"graphic: {g}" for g in wrong] + why)
        if verdict == "HOLD":
            return done(None, "HOLD", why)
        if verdict == "PASS":
            _, guard = check_story(text, head, foot, story, facts, alt)
            if not guard and attempt == 0:
                return done(text, "PASS", why)
            if attempt == 1:
                break  # a PASS on the retry means the editor gave up fixing its own rewrite
            why += [f"passed by the editor but failed the code checks: {g}" for g in guard]
            retry = (" ".join(story), guard)
            continue
        if verdict == "FAIL":
            if attempt == 1:
                break
            retry = (" ".join(story), ["FAIL is a last resort: write a new, true hook from the facts, alt text and graphic"])
            continue
        new_story = [s.strip() for s in re.split(r"\n\s*\n|\n", v.get("story", "")) if s.strip()]
        if not new_story:
            break
        new, guard = check_story(text, head, foot, new_story, facts, alt)
        if not guard:
            return done(new, "FIX", why)
        why += [f"rewrite rejected: {g}" for g in guard]
        retry = (" ".join(new_story), guard)
    return done(fallback(text, headline, plain), "FAIL", why)


def show(rep):
    b, a = rep["before"], rep["after"]
    s = f"[copy-editor] {rep['verdict']}" + (f": {'; '.join(rep['problems'])}" if rep["problems"] else "")
    if a != b:
        s += f"\n--- before\n{b}\n--- after\n{a if a is not None else '(held: nothing posts)'}"
    return s


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("--png"); ap.add_argument("--facts"); ap.add_argument("--kind", default="post")
    a = ap.parse_args()
    out, rep = edit(a.text, a.kind, json.load(open(a.facts)) if a.facts else None, png=a.png)
    print(show(rep))
