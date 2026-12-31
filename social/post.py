"""Post one day's graphic to X and Bluesky. Runs inside GitHub Actions (see .github/workflows/post.yml).

Usage: python social/post.py --kind standings|tonight --date YYYY-MM-DD --mode dry|live
       python social/post.py --kind nfl --date YYYY-MM-DD [--game GAME_ID] --mode dry|live
       python social/post.py --kind nhl-game --date YYYY-MM-DD --game GAME_ID --mode dry|live   (nhl/game/live.py)
       python social/post.py --kind nhl-preview --date YYYY-MM-DD --game GAME_ID --mode dry|live   (nhl/game/preview_thread.py, a thread)
         (nfl: every drafted recap for that game day, or just one game; see nfl/run.py)

Reads:
  graphics/standings/nhl_321_D.png   or  graphics/tonight/tonight_D.png
  graphics/captions/D.json           (post text + alt text, written by captions.py)
  graphics/posted/D-KIND.json        (if present, this graphic already went out: skip)
Environment (all optional; a platform without its secrets is skipped):
  X_CLIENT_ID, X_CLIENT_SECRET, X_REFRESH_TOKEN   X (OAuth 2.0, confidential client)
  BSKY_HANDLE, BSKY_APP_PASSWORD                  Bluesky
  NEW_REFRESH_FILE   where to write X's rotated refresh token so the workflow can save it
  CAN_SAVE_TOKEN     "1" when the workflow can save that token (GH_PAT is set)

dry mode: checks the image and caption, signs in to each platform that has secrets
          (proves the keys work) and prints exactly what would be posted. Posts nothing.
live mode: posts, then writes graphics/posted/D-KIND.json so it never posts twice.
"""
import argparse, base64, datetime as dt, io, json, os, pathlib, re, subprocess, sys
import requests
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
from fresh import x_too_old   # noqa: E402
import gotn_thread   # noqa: E402
X_API = "https://api.x.com/2"
BSKY = "https://bsky.social/xrpc"
BSKY_MAX = 950_000  # Bluesky rejects images over ~976 KB


def log(*a):
    print(*a, flush=True)


def no_mentions(text):
    """Eric's rule, no exceptions: hashtags only, never @-mention anyone (X bans automated mentions)."""
    import re
    clean = re.sub(r"(?<![\w@])@\w[\w.]*", "", text)
    clean = re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+\n", "\n", clean)).strip()
    if clean != text.strip():
        log("[guard] removed @mention(s) from the post text")
    return clean


def add_league_tags(text, tags):
    """Leaguewide posts carry the league tag plus every team that matters to the story, as many as fit (Eric, Dec 27 2026).
    tags: the caption's "league_tags", league first, then teams most important first, without the #. Runs after the Copy Editor, so its
    rewrite can't be pushed over X's limit; a tag that doesn't fit is left off and nothing already in the caption is removed."""
    lines = text.rstrip().split("\n")
    if not (lines[-1].strip() and all(w.startswith("#") for w in lines[-1].split())): lines += ["", ""]
    size = lambda t: len(re.sub(r"https://\S+", "x" * 23, t)) + t.count("⬇")
    for t in tags:
        have = {w.lower() for w in re.findall(r"#\w+", "\n".join(lines))}
        new = lines[:-1] + [f"{lines[-1]} #{t}".strip()]
        if f"#{t}".lower() not in have and size("\n".join(new)) <= 280: lines = new
    return "\n".join(lines).rstrip()


def guard_copy(text, label=""):
    """Copy quality gate (social/copycheck.py). Cut-off, mid-sentence, jargon or over-length text never posts:
    a bad hook line is dropped (plain headline + tags go out); if the text is still bad, stop the post."""
    from copycheck import problems, fix
    bad = problems(text)
    if not bad:
        return text
    log(f"[copy-check] {label} BLOCKED as written: {'; '.join(bad)}")
    new, left = fix(text)
    if left or new == text:
        sys.exit(f"[copy-check] {label}: caption not fit to post ({'; '.join(left or bad)}). Nothing posted.")
    log(f"[copy-check] {label}: dropped the bad line, posting the plain caption instead:\n{new}")
    return new


HEADLINES = {"standings": lambda d: f"NHL standings through {(d - dt.timedelta(days=1)):%b} {(d - dt.timedelta(days=1)).day}",
             "tonight": lambda d: f"NHL tonight, {d:%A} {d:%b} {d.day}"}


def copy_edit(text, label, cap, png, kind, text_bsky=None, date=None, keep_on_fail=False):
    """The Copy Editor gate (social/copyedit.py), then the mechanical gate. png: the image, or the list of images, in the post. Returns (x_text, bsky_text, report).
    Exits (nothing posted) when the editor holds the post or no safe caption is left."""
    import copycheck, copyedit, held
    original = text
    headline = cap.get("headline") or (HEADLINES[kind](dt.date.fromisoformat(date)) if kind in HEADLINES and date else None)
    if cap.get("copy_approved"):  # Eric approved these exact words in chat: mechanical checks only
        log(f"[copy-editor] {label}: skipped, words approved by {cap['copy_approved']}")
        rep = {"verdict": "APPROVED", "before": text, "after": text, "problems": []}
    else:
        stop = held.blocked(label, png)
        if stop:   # already held for this exact image: no second paid look, and nothing posts until it changes or is released
            sys.exit(f"[copy-editor] {label}: still HELD for the graphic ({'; '.join(stop['problems'])}). Release: {held.path(label).relative_to(held.ROOT)}")
        new, rep = copyedit.edit(text, kind, cap.get("facts"), cap.get("alt", ""), None if held.released(label, png) else png,
                                 headline, cap.get("plain"))
        log(copyedit.show(rep))
        if keep_on_fail and rep.get("verdict") in ("FAIL", "UNCHECKED") and not copycheck.problems(text):   # editor down or couldn't improve it: the checked original stands
            log(f"[copy-editor] {label}: no better version; posting the checked original")
            new = text
        if new is None:
            if rep.get("graphic_errors"):
                held.hold(label, png, rep["graphic_errors"])
            sys.exit(f"[copy-editor] {label}: HELD ({'; '.join(rep['problems'])}). Nothing posted.")
        if text_bsky:  # Bluesky carries the same story with its own head/foot
            h, story, _ = copyedit.split(new)
            hb, _, fb = copyedit.split(text_bsky)
            text_bsky = copyedit.assemble(text_bsky, hb, story, fb) if story else copyedit.fallback(text_bsky, headline) or text_bsky
            # (when the X text kept no story, Bluesky drops its story too)
        text = new
    text = guard_copy(text, label)
    text_bsky = guard_copy(text_bsky, label + " (bluesky)") if text_bsky else None
    if kind in HEADLINES and text.strip() != original.strip():   # NHL standings and Tonight: tags follow the rewritten words
        if str(ROOT) not in sys.path:
            sys.path.append(str(ROOT))
        from captions import retag
        text, text_bsky = retag(text), retag(text_bsky) if text_bsky else None
        rep["after"] = text
    return text, text_bsky, {k: rep.get(k) for k in ("verdict", "problems", "before", "after", "model")}


def reviewed(label, rep, cap=None):
    """copy_edit returned, so the Copy Editor's read (or Eric's approval of the words) and the mechanical checks are on record."""
    import signoff
    v = (rep or {}).get("verdict")
    signoff.review(label, "copy editor", {"UNCHECKED": "not available, the checked original stands", "FAIL": "no better version, the checked original stands",
                                          "APPROVED": f"words approved by {(cap or {}).get('copy_approved') or 'Eric'}"}.get(v, str(v or "read").lower()))
    signoff.review(label, "copy check", "pass")


# ---------- X ----------
_X_ACCESS = None   # one refresh per run: X refresh tokens are single use, so a thread must reuse the access token


def save_token(*args):
    """Run social/save_x_token.sh. True when it worked."""
    r = subprocess.run(["bash", str(ROOT / "social/save_x_token.sh"), *args], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "GH_TOKEN": os.environ.get("X_SAVE_GH_TOKEN", "")})
    log((r.stdout + r.stderr).strip())
    return r.returncode == 0


def signin_unsafe():
    """Why this run must not touch the X sign-in, or None. Using it kills the old code, and only Eric can make a new one, so a
    test, a pull request or a branch never gets that far, and the save has to work BEFORE the old code is given up (Dec 22 2026)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return None
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request" or os.environ.get("GITHUB_REF") != "refs/heads/main":
        return "only runs on the main branch may sign in to X"
    if not os.environ.get("NEW_REFRESH_FILE") or not os.environ.get("X_SAVE_GH_TOKEN"):
        return "this job can't save the new code"
    if not save_token("--check"):
        return "a test save to GitHub failed, so the new code could be lost"
    return None


def x_token():
    """Trade the stored refresh token for an access token. X rotates refresh tokens on every use,
    so the new one is written to NEW_REFRESH_FILE for the workflow to save as the repo secret.
    The access token is kept for the rest of the run (a thread posts several times on one sign-in)."""
    global _X_ACCESS
    if _X_ACCESS:
        return _X_ACCESS, None
    cid, sec, rt = (os.environ.get(k) for k in ("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN"))
    fresh = os.environ.get("X_REFRESH_TOKEN_FRESH")   # newest copy (social/save_x_token.sh); the other one is the fallback
    rt = rt or fresh
    missing = [k for k, v in zip(("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN"), (cid, sec, rt)) if not v]
    if missing:
        return None, "missing secret(s): " + ", ".join(missing)
    if os.environ.get("CAN_SAVE_TOKEN") != "1":
        return None, "GH_PAT secret not set, so a rotated X token could not be saved; not touching X"
    why = signin_unsafe()
    if why:
        return None, f"X sign-in not used: {why}"
    for t in dict.fromkeys(v for v in (fresh, rt) if v):
        r = requests.post(f"{X_API}/oauth2/token", auth=(cid, sec),
                          data={"grant_type": "refresh_token", "refresh_token": t}, timeout=30)
        if r.status_code == 200:
            break
        log(f"[X] sign-in token refused ({r.status_code})")
    if r.status_code != 200:
        if os.environ.get("RUNNER_TEMP"):   # the workflow starts one new run, which reads the newest token
            pathlib.Path(os.environ["RUNNER_TEMP"], "x_signin_failed").touch()
        return None, f"token refresh failed {r.status_code}: {r.text[:300]}"
    tok = r.json()
    new_rt = tok.get("refresh_token")
    if new_rt and os.environ.get("NEW_REFRESH_FILE"):
        pathlib.Path(os.environ["NEW_REFRESH_FILE"]).write_text(new_rt)
    if new_rt:
        os.environ["X_REFRESH_TOKEN"] = new_rt
        os.environ.pop("X_REFRESH_TOKEN_FRESH", None)
        if os.environ.get("GITHUB_ACTIONS"):   # saved before anything is posted; the workflow's own save step is the second try
            save_token(os.environ["NEW_REFRESH_FILE"])
    _X_ACCESS = tok["access_token"]
    return _X_ACCESS, None


def x_upload_chunked(h, data, mime):
    """X's three-step upload (initialize / append / finalize). Returns the media id or raises."""
    import time
    i = requests.post(f"{X_API}/media/upload/initialize", headers=h, timeout=60,
                      json={"media_type": mime, "total_bytes": len(data), "media_category": "tweet_image"})
    i.raise_for_status()
    mid = i.json()["data"]["id"]
    a = requests.post(f"{X_API}/media/upload/{mid}/append", headers=h, timeout=120,
                      files={"media": ("chunk", data, "application/octet-stream")}, data={"segment_index": "0"})
    a.raise_for_status()
    f = requests.post(f"{X_API}/media/upload/{mid}/finalize", headers=h, timeout=60)
    f.raise_for_status()
    info = f.json().get("data", {}).get("processing_info")
    while info and info.get("state") in ("pending", "in_progress"):
        time.sleep(info.get("check_after_secs", 2))
        s = requests.get(f"{X_API}/media/upload", headers=h, timeout=30, params={"command": "STATUS", "media_id": mid})
        s.raise_for_status()
        info = s.json().get("data", {}).get("processing_info")
    if info and info.get("state") == "failed":
        raise RuntimeError(f"X media processing failed: {info}")
    return mid


def x_upload(h, png):
    """Upload the image. X's upload endpoint has thrown intermittent 500s, so: two tries as multipart,
    then two as the base64 JSON body (both formats are in X's docs). Never post without the image."""
    import time
    raw = png.read_bytes()
    tries = [("multipart", lambda: requests.post(f"{X_API}/media/upload", headers=h, timeout=120,
                                                 files={"media": (png.name, raw, "image/png")},
                                                 data={"media_category": "tweet_image"}))] * 2 + \
            [("json", lambda: requests.post(f"{X_API}/media/upload", headers=h, timeout=120,
                                            json={"media": base64.b64encode(raw).decode(),
                                                  "media_category": "tweet_image", "media_type": "image/png"}))] * 2
    try:
        mid = x_upload_chunked(h, raw, "image/png")
        log(f"[X] image uploaded (chunked): id {mid}")
        return mid
    except Exception as e:
        log(f"[X] chunked upload failed: {e} {getattr(getattr(e, 'response', None), 'text', '')[:150]}")
    last = None
    for i, (kind, call) in enumerate(tries):
        last = call()
        if last.ok:
            d = last.json()["data"]
            log(f"[X] image uploaded ({kind}, try {i + 1}): id {d['id']}, {d.get('image', {})}")
            return d["id"]
        log(f"[X] upload {kind} try {i + 1} failed {last.status_code}: {last.text[:150]}")
        time.sleep(5 * (i + 1))
    last.raise_for_status()


def x_post(png, text, alt, live, extra=None, reply_to=None):
    import signoff; signoff.require(live)
    if not live:   # a dry run never touches the sign-in
        log(f"[X] DRY RUN, would post {png.name} with:\n{text}\n[alt] {alt[:200]}...")
        return None
    at, err = x_token()
    if err:
        log(f"[X] skipped: {err}")
        raise RuntimeError(f"X sign-in failed: {err}")  # never a silent green run: the retry job picks it up
    h = {"Authorization": f"Bearer {at}"}
    log("[X] signed in (token refreshed)")  # no users/me lookup: X bills it per call
    mids = []
    for im, al in [(png, alt)] + list(extra or []):   # every image must upload before anything is posted
        mid = x_upload(h, im)
        meta = requests.post(f"{X_API}/media/metadata", headers=h, timeout=30,
                             json={"id": mid, "metadata": {"alt_text": {"text": al[:1000]}}})
        if not meta.ok:  # alt text is nice to have; never block the post on it
            log(f"[X] alt text not set ({meta.status_code}): {meta.text[:200]}")
        mids.append(mid)
    body = {"text": text, "media": {"media_ids": mids}}
    if reply_to:   # thread: each post replies to the one before it
        body["reply"] = {"in_reply_to_tweet_id": str(reply_to)}
    tw = requests.post(f"{X_API}/tweets", headers=h, timeout=30, json=body)
    tw.raise_for_status()
    tid = tw.json()["data"]["id"]
    url = f"https://x.com/i/status/{tid}"
    log(f"[X] posted {url}")
    return url


# ---------- Bluesky ----------
def bsky_image(png):
    """PNG -> JPEG under Bluesky's size cap; returns (bytes, width, height)."""
    im = Image.open(png).convert("RGB")
    w, h = im.size
    for scale in (1.0, 0.8, 0.65, 0.5):
        img = im if scale == 1 else im.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        for q in (92, 85, 78, 70):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
            if buf.tell() <= BSKY_MAX:
                return buf.getvalue(), img.size[0], img.size[1]
    raise RuntimeError("could not get the image under Bluesky's size limit")


X_TEXT, BSKY_TEXT = 280, 300   # characters each platform allows


def x_size(text):
    """Length as X counts it: any link is 23, and most emoji are 2."""
    return len(re.sub(r"https://\S+", "x" * 23, text)) + text.count("⬇")


def bsky_size(text):
    """Length as Bluesky counts it: the whole link as written, an emoji and its joiners as one."""
    return len(re.sub("\u200d.|[\ufe0f\u0300-\u036f\U0001F3FB-\U0001F3FF]", "", text))


def bsky_fit(text):
    """(text, {link as shown: full address}). A caption that fits X can run over on Bluesky, which counts the whole link (the Week 17
    article promo, Dec 30 2026: refused at 326). Over the limit, links are shown short and still open the full address; then hashtags
    come off the end, never the last one."""
    links = {}
    if bsky_size(text) > BSKY_TEXT:
        for url in dict.fromkeys(re.findall(r"https://\S+", text)):
            shown = url[len("https://"):]
            if len(shown) > 40: shown = shown[:37] + "..."
            while shown in links: shown = shown[:-4] + "..."   # two long links that start alike
            text = text.replace(url, shown); links[shown] = url
    while bsky_size(text) > BSKY_TEXT and re.search(r"#\w+[ \t]+#\w+\s*$", text):
        text = re.sub(r"[ \t]+#\w+\s*$", "", text)
    return text, links


def too_long(text, text_bsky=None):
    """Why this can't go out as written, checked for both platforms before either one posts. None when it fits."""
    x, b = x_size(text), bsky_size(bsky_fit(text_bsky or text)[0])
    if x > X_TEXT: return f"caption is {x} characters; X allows {X_TEXT}"
    if b > BSKY_TEXT: return f"caption is {b} characters on Bluesky, which allows {BSKY_TEXT}"


def bsky_facets(text, links=None):
    """Make #hashtags clickable (Bluesky needs byte offsets). links: addresses shown short by bsky_fit."""
    b = text.encode()
    out = []
    for shown, url in (links or {}).items():
        i = b.find(shown.encode())
        if i >= 0: out.append({"index": {"byteStart": i, "byteEnd": i + len(shown.encode())},
                               "features": [{"$type": "app.bsky.richtext.facet#link", "uri": url}]})
    for m in re.finditer(rb"https://\S+", b):   # links (Substack promos) clickable too
        out.append({"index": {"byteStart": m.start(), "byteEnd": m.end()},
                    "features": [{"$type": "app.bsky.richtext.facet#link", "uri": m.group(0).decode()}]})
    for m in re.finditer(rb"(?<![\w/])#(\w+)", b):
        out.append({"index": {"byteStart": m.start(), "byteEnd": m.end()},
                    "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1).decode()}]})
    return out


BSKY_LAST = {}   # uri and cid of the last Bluesky post, for threads


def bsky_send(call, tries=3):
    """Bluesky answers 502 now and then (a Dec 27 2026 recap went out 11 minutes late over one). Only for steps that publish nothing:
    signing in and uploading an image. The post itself is never sent twice."""
    import time
    for i in range(tries):
        r = call()
        if r.status_code < 500 or i == tries - 1: return r
        log(f"[Bluesky] server error {r.status_code}, trying again"); time.sleep(5 * (i + 1))


def bsky_post(png, text, alt, live, extra=None, reply=None):
    import signoff; signoff.require(live)
    text, links = bsky_fit(text)
    handle, pw = os.environ.get("BSKY_HANDLE"), os.environ.get("BSKY_APP_PASSWORD")
    if not (handle and pw):
        raise RuntimeError("Bluesky secrets missing: set BSKY_HANDLE and BSKY_APP_PASSWORD in the repo's Actions secrets")
    s = bsky_send(lambda: requests.post(f"{BSKY}/com.atproto.server.createSession",
                                        json={"identifier": handle, "password": pw}, timeout=30))
    if not s.ok:
        raise RuntimeError(f"Bluesky sign-in failed {s.status_code}: {s.text[:300]}. Check BSKY_HANDLE / BSKY_APP_PASSWORD")
    s = s.json()
    h = {"Authorization": f"Bearer {s['accessJwt']}"}
    data, w, hgt = bsky_image(png)
    log(f"[Bluesky] signed in as @{s['handle']}; image {len(data)//1024} KB, {w}x{hgt}")
    if not live:
        log(f"[Bluesky] DRY RUN, would post with:\n{text}")
        return None
    images = []
    for im, al in [(png, alt)] + list(extra or []):
        d_, w_, h_ = (data, w, hgt) if im == png else bsky_image(im)
        blob = bsky_send(lambda: requests.post(f"{BSKY}/com.atproto.repo.uploadBlob", data=d_, timeout=60,
                                               headers={**h, "Content-Type": "image/jpeg"}))
        blob.raise_for_status()
        images.append({"alt": al, "image": blob.json()["blob"], "aspectRatio": {"width": w_, "height": h_}})
    rec = {"$type": "app.bsky.feed.post", "text": text, "facets": bsky_facets(text, links),
           "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
           "embed": {"$type": "app.bsky.embed.images", "images": images}}
    if reply:   # {"root": {"uri", "cid"}, "parent": {"uri", "cid"}}
        rec["reply"] = reply
    r = requests.post(f"{BSKY}/com.atproto.repo.createRecord", headers=h, timeout=30,
                      json={"repo": s["did"], "collection": "app.bsky.feed.post", "record": rec})
    r.raise_for_status()
    BSKY_LAST.clear(); BSKY_LAST.update(uri=r.json()["uri"], cid=r.json()["cid"])
    url = f"https://bsky.app/profile/{s['handle']}/post/{r.json()['uri'].rsplit('/', 1)[-1]}"
    log(f"[Bluesky] posted {url}")
    return url


# ---------- phone cards ----------
# How the phone cards go out: "reply" = the first card alone in the post, the other cards and the full graphic in a reply to it;
# "album" = all in one post, phone cards first; "cards" = phone cards only; "off" = the full graphic posts alone, as before.
PHONE_MODE = "cards"   # Eric, Dec 22 2026: phone cards only; the full page goes to the website
REPLY_TEXT = {"standings": "The other conference, and the full page with every division.", "tonight": "The rest of tonight, and the full page.",
              "nba-standings": "The other conference, and the full page.", "nba-tonight": "The rest of tonight, and the full page.",
              "nfl-standings": "The other conference, and the full page with every division.", "nfl-schedule": "The rest of the week, and the full pages.",
              "nhl-recap": "The full page from this game.", "nfl-recap": "The full page from this game.", "nba-recap": "The full page from this game."}


def phone_cards(kind, date):
    """[(png, alt)] built by visual/phone/live.py in this job. Empty when it wrote nothing: the full graphic then posts alone, as before."""
    f = ROOT / f"out/phone/{date}-{kind}.json"
    cards = [(ROOT / c["png"], c["alt"]) for c in json.load(open(f))] if f.exists() else []
    return cards if cards and all(p.exists() for p, _ in cards) else []


def recap_cards(cap, folder):
    """[(png, alt)] a recap's caption file lists (the sport's recap cards module). Empty when none were built or one is missing: the full
    page then posts alone, as before."""
    cards = [(folder / c["png"], c["alt"]) for c in (cap or {}).get("cards") or []]
    if all(p.exists() for p, _ in cards): return cards
    log("phone cards: a file is missing, posting the full page"); return []


def with_phone(kind, date, png, alt, extra=None, cards=None):
    """(lead image, its alt, more images in the same post, images for the reply)."""
    cards = phone_cards(kind, date) if cards is None else cards; full = [(png, alt)] + list(extra or [])
    if not cards or PHONE_MODE == "off": return png, alt, extra, []
    log(f"phone cards: {len(cards)}, mode {PHONE_MODE}")
    (lead, lead_alt), rest = cards[0], cards[1:]
    if PHONE_MODE == "cards": return lead, lead_alt, rest[:3], []
    if PHONE_MODE == "album": return lead, lead_alt, (rest[:3 - len(full)] + full)[:3], []
    return lead, lead_alt, [], (rest[:4 - len(full)] + full)[:4]


def described(alt, images, facts):
    """What the Copy Editor reads beside the images: the description of each image it is shown. Until Dec 31 2026 it got the full page's
    description beside the phone cards, and reported columns "missing" from the graphic nearly every day. The full page's stays in the
    facts, so its numbers can still be cited."""
    shown = list(dict.fromkeys(a for _, a in images if a))
    if shown == [alt] or not shown: return {"alt": alt}
    return {"alt": "\n".join(f"{w} image: {a}" for w, a in zip(("First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth"), shown)),
            "facts": {**(facts or {}), "full page on the website, not attached": alt}}


def phone_reply(done, kind, images):
    """The reply under a phone card, on each platform whose main post is out. Returns what failed, so the run turns red; the main
    post is already recorded and is never sent twice."""
    text = guard_copy(REPLY_TEXT[kind], f"{kind} reply"); (png, alt), extra = images[0], images[1:]; bad = []
    ref = done.get("bsky_ref")
    for name, main, send in (("x", done.get("x"), lambda: x_post(png, text, alt, True, extra=extra, reply_to=done["x"].rsplit("/", 1)[-1])),
                             ("bluesky", ref, lambda: bsky_post(png, text, alt, True, extra=extra, reply={"root": ref, "parent": ref}))):
        if not main or done.get(f"{name}_reply"): continue
        try: done[f"{name}_reply"] = send()
        except Exception as e:
            log(f"[{name}] main post is out, but the reply with the full page FAILED: {e!r}"); bad.append(f"{name} reply")
    return bad


# ---------- main ----------
WEEKLY = ("nba-standings", "nba-tonight", "nfl-standings", "nfl-schedule", "nfl-odds", "nfl-clinch")


def post_graphic(a, live):
    """NBA daily and NFL weekly graphics. Caption + alt + png name live in a JSON beside the graphic:
    nba: graphics/nba/captions/<date>.json[kind]  (nba/caption.py; png path is relative to graphics/nba/)
    nfl: graphics/nfl/weekly/nfl_<standings|schedule>_<date>.json (nfl/weekly.py), nfl_<odds|clinch>_<date>.json (nfl/playoff_post.py)
    Marker graphics/posted/<date>-<kind>.json blocks a second post on each platform."""
    if a.kind.startswith("nba"):
        cf = ROOT / f"graphics/nba/captions/{a.date}.json"
        cap = json.load(open(cf)).get(a.kind) if cf.exists() else None
        png = ROOT / "graphics/nba" / cap["png"] if cap else None
    else:
        cf = ROOT / f"graphics/nfl/weekly/nfl_{a.kind.split('-')[1]}_{a.date}.json"
        cap = json.load(open(cf)) if cf.exists() else None
        png = cf.parent / cap["png"] if cap else None
    log(f"== {a.kind} {a.date} mode={a.mode}")
    if not cap or not png.exists():
        log("no graphic/caption built for this date (no games, or not built yet): nothing to post"); return
    rp = ROOT / f"graphics/nba/repost/{a.date}-{a.kind}.json"  # a one-off repost file may carry its own exact caption
    if rp.exists() and a.kind.startswith("nba") and json.load(open(rp)).get("text"):
        r_ = json.load(open(rp))
        cap = {**cap, "text": r_["text"], **({"copy_approved": r_["copy_approved"]} if r_.get("copy_approved") else {})}
        log(f"using the caption from {rp.relative_to(ROOT)}")
    extra = [(png.parent / cap["png2"], cap.get("alt2", cap["alt"]))] if cap.get("png2") else None
    extra = (extra or []) + [(png.parent / m, al) for m, al in cap.get("more", [])] or None   # a busy clinching Sunday takes several cards
    for p, _ in extra or []:
        if not p.exists(): sys.exit(f"image missing: {p.relative_to(ROOT)}")
    failed = post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/{a.date}-{a.kind}.json", live, extra=extra,
                      cap=cap, kind=a.kind, date=a.date)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["standings", "tonight", "nfl", "nba", "nhl-game", "nhl-preview", "nfl-preview", "promo", "scheduled", *WEEKLY], required=True)
    ap.add_argument("--game", default="")
    ap.add_argument("--date", required=True)
    ap.add_argument("--mode", choices=["dry", "live"], default="dry")
    a = ap.parse_args()
    live = a.mode == "live"
    if a.kind in WEEKLY:
        return post_graphic(a, live)
    if a.kind in ("nfl", "nba"):
        return post_nfl(a, live, a.kind)
    if a.kind == "nhl-game":
        return post_nhl_game(a, live)
    if a.kind == "nhl-preview":
        return post_nhl_preview(a, live)
    if a.kind == "nfl-preview":
        return post_nfl_preview(a, live)
    if a.kind == "promo":
        return post_promo(a, live)
    if a.kind == "scheduled":
        return post_scheduled(a, live)
    if a.kind == "standings" and special(a.date):
        return post_special(a, live)
    png = ROOT / (f"graphics/standings/nhl_321_{a.date}.png" if a.kind == "standings"
                  else f"graphics/tonight/tonight_{a.date}.png")
    cap_path = ROOT / f"graphics/captions/{a.date}.json"
    mark = ROOT / f"graphics/posted/{a.date}-{a.kind}.json"
    log(f"== {a.kind} {a.date} mode={a.mode}")
    if not png.exists():
        log(f"no graphic at {png.relative_to(ROOT)} (no games, or not built yet): nothing to post")
        return
    if not cap_path.exists() or a.kind not in json.load(open(cap_path)):
        sys.exit(f"missing caption for {a.kind} in {cap_path.relative_to(ROOT)}: run captions.py")
    done = json.load(open(mark)) if mark.exists() else {}
    cap = json.load(open(cap_path))[a.kind]
    if done.get("x") and done.get("bluesky"):
        log(f"already posted on both platforms: {mark.relative_to(ROOT)}"); return
    if not cap.get("facts"):  # hand-written NHL captions: give the editor last night's results, streaks and the day's log
        sys.path.insert(0, str(ROOT))
        import captions
        cap = {**cap, "facts": captions.facts(a.date)}
    failed = post_one(png, cap["text"], cap["alt"], mark, live, text_bsky=cap.get("text_bsky"), cap=cap, kind=a.kind, date=a.date)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


def special(date):
    """A one-off NHL post Eric approved for this date (graphics/nhl/special/<date>.json). It takes the standings slot that day."""
    f = ROOT / f"graphics/nhl/special/{date}.json"
    return f if f.exists() else None


def post_special(a, live):
    """The one-off instead of standings: one lead image, then up to four more in a reply. Marker: graphics/posted/<date>-nhl-special.json."""
    f = special(a.date); cap = json.load(open(f)); png = f.parent / cap["png"]
    reply = [(f.parent / p, al) for p, al in cap.get("reply", [])]
    log(f"== {cap['what']} {a.date} mode={a.mode} (in place of the standings graphic)")
    for p, _ in [(png, "")] + reply:
        if not p.exists(): sys.exit(f"image missing: {p.relative_to(ROOT)}")
    if reply: REPLY_TEXT["nhl-special"] = cap["reply_text"]
    failed = post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/{a.date}-nhl-special.json", live, cap=cap, kind="nhl-special",
                      date=a.date, reply_images=reply)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


def post_nfl_preview(a, live):
    """A single-game NFL preview, four phone cards (nfl/game_cards.py): graphics/nfl/games/<game>_preview.json. Marker: graphics/posted/nfl-<game>_preview.json."""
    f = ROOT / f"graphics/nfl/games/{a.game}_preview.json"
    if not f.exists(): sys.exit(f"no preview at {f.relative_to(ROOT)}")
    cap = json.load(open(f)); png = f.parent / cap["png"]; extra = [(f.parent / p, al) for p, al in cap["more"]]
    log(f"== nfl preview {a.game} mode={a.mode}")
    for p, _ in [(png, "")] + extra:
        if not p.exists(): sys.exit(f"image missing: {p.relative_to(ROOT)}")
    failed = post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/nfl-{a.game}_preview.json", live, extra=extra, cap=cap, kind="nfl-preview", date=a.date)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


def with_link(text, link):
    lines = text.rstrip().split("\n")
    if lines and lines[-1].lstrip().startswith("#"):
        return "\n".join(lines[:-1]).rstrip() + f"\n\n{link}\n\n" + lines[-1]
    return text.rstrip() + f"\n\n{link}"


def with_cta(text, cta):
    """The closing line, cut to its last sentence and then without the last hashtag if the Copy Editor's version left too little room."""
    short = re.split(r"(?<=[.!?])\s+", cta)[-1]
    for t, c in ((text, cta), (text, short), (re.sub(r"\s+#\w+\s*$", "", text), short)):
        out = with_link(t, c)
        if len(out) <= 280: break
    return out


def with_credit(text, credit, tag_ok):
    """A source line above the hashtags. It may tag one account, and only on a post where Eric asked for that tag ("tag_approved": "Eric, <date>...")."""
    if "@" in credit and not (str(tag_ok or "").startswith("Eric, ") and credit.count("@") == 1):
        credit = no_mentions(credit)
    return with_link(text, credit)


def post_promo(a, live):
    """A one-off post that points to a new Substack article, on Eric's ask: graphics/promo/<name>.json
    ({"date", "png", "text", "alt", "link", "facts"}) and its PNG. The link is added after the caption checks."""
    f = ROOT / f"graphics/promo/{a.game}.json"
    if not f.exists():
        sys.exit(f"no promo at {f.relative_to(ROOT)}")
    cap = json.load(open(f)); png = f.parent / cap["png"]
    log(f"== promo {a.game} mode={a.mode}")
    if not png.exists(): sys.exit(f"image missing: {png.relative_to(ROOT)}")
    failed = post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/promo-{a.game}.json", live, cap=cap, kind="promo")
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


SCHEDULED_FOR = dt.timedelta(hours=3)   # a timed post still goes out this long after its time, never before it and never later


def due(now=None):
    """Names of the timed posts to send now: graphics/scheduled/<name>.json with "at" (ISO time with its offset). Already sent on both platforms: left out."""
    now = now or dt.datetime.now(dt.timezone.utc); out = []
    for f in (ROOT / "graphics/scheduled").glob("*.json"):
        at = dt.datetime.fromisoformat(json.loads(f.read_text())["at"]); mark = ROOT / f"graphics/posted/scheduled-{f.stem}.json"
        done = json.loads(mark.read_text()) if mark.exists() else {}
        if at <= now <= at + SCHEDULED_FOR and not (done.get("x") and done.get("bluesky")): out.append((at, f.stem))
    return [n for _, n in sorted(out)]


def post_now(name, now=None):
    """Eric said "now": a run started by hand that names one queued post sends it before its "at" time. Never after its window, never twice."""
    f = ROOT / f"graphics/scheduled/{name}.json"
    if os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch" or not f.exists(): return False
    at = dt.datetime.fromisoformat(json.loads(f.read_text())["at"]); mark = ROOT / f"graphics/posted/scheduled-{name}.json"
    done = json.loads(mark.read_text()) if mark.exists() else {}
    return (now or dt.datetime.now(dt.timezone.utc)) <= at + SCHEDULED_FOR and not (done.get("x") and done.get("bluesky"))


def post_scheduled(a, live):
    """Timed one-off posts Eric asked for: the ones due now, or --game NAME to preview one early in dry mode
    (or, in a run started by hand, to send that one now). "cta" (say, "Link in bio.") goes in
    after the caption checks, above the hashtags. Marker: graphics/posted/scheduled-<name>.json. The clock is in .github/workflows/post.yml."""
    ready = due(); names = [a.game] if a.game and (not live or a.game in ready or post_now(a.game)) else [] if a.game else ready; failed = []
    log(f"== scheduled mode={a.mode}: {', '.join(names) or 'nothing due'}")
    for n in names:
        f = ROOT / f"graphics/scheduled/{n}.json"; cap = json.loads(f.read_text()); png = f.parent / cap["png"]
        for p in [png] + [f.parent / m for m, _ in cap.get("more", [])]:
            if not p.exists(): sys.exit(f"image missing: {p.relative_to(ROOT)}")
        failed += [f"{n}:{p}" for p in post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/scheduled-{n}.json", live, cap=cap, kind="promo",
                                               extra=[(f.parent / m, al) for m, al in cap.get("more", [])] or None)]   # up to 4 images in one post
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


def post_one(png, text, alt, mark, live, text_bsky=None, extra=None, cap=None, kind="post", date=None, reply_images=None, under=None):
    """Post one graphic to each platform, skipping any platform already recorded in `mark`. Returns failed platforms.
    Every caption goes through the Copy Editor gate first (cap = the caption dict, for its facts/headline).
    under = {"x": tweet id, "bluesky": reply refs} from social/gotn_thread.parent: the post goes out as a reply under that preview
    on the platforms listed (the Game of the Night thread test); a platform not listed posts on its own."""
    import signoff
    done = json.load(open(mark)) if mark.exists() else {}
    signoff.start(mark.stem)
    full = png; png, lead_alt, extra, reply = (
        with_phone(kind, date, png, alt, extra, recap_cards(cap, png.parent) if kind.endswith("-recap") else None)
        if kind in REPLY_TEXT and (date or kind.endswith("-recap")) else (png, alt, extra, []))
    reply = reply_images or reply
    if done.get("x") and done.get("bluesky"):
        if not (live and reply and done.get("phone") and not (done.get("x_reply") and done.get("bluesky_reply"))):
            log(f"already posted on both platforms: {mark.relative_to(ROOT)}"); return []
        signoff.resume(mark.stem, done.get("signoff"))
        failed = phone_reply(done, kind, reply)   # catch-up run: only the reply is missing
        mark.write_text(json.dumps(done, indent=2, ensure_ascii=False) + "\n"); return failed
    text = no_mentions(text); text_bsky = no_mentions(text_bsky) if text_bsky else None
    said = (done.get("copy_editor") or {}).get("after")
    if said and (done.get("x") or done.get("bluesky")):   # out on one platform: the other gets the same checked words, no second paid edit
        text, text_bsky, cap = said, None, {**(cap or {}), "copy_approved": "the first platform's Copy Editor pass"}
    import held, league_check   # the league check is free, and before the paid look: teams, home and away, time, records and scores against the league's own feed
    out = [png] + [p for p, _ in extra or []] + [p for p, _ in reply or []]   # every image that goes out
    seen = (out if len(out) > 1 else png) if held.CARDS else full   # what is checked, and what a hold is tied to: the same for every reviewer and for held.shown
    day = date or (full.parent.name if re.fullmatch(r"\d{4}-\d\d-\d\d", full.parent.name) else None)
    league_check.gate(kind, day, mark.stem, seen, cap, [text, text_bsky, alt, (cap or {}).get("headline")])
    if live and not done:   # a card that disagrees with the box score: draw the recap again from fresh data before anything goes out (Eric, Dec 29 2026: nothing comes off the cards)
        import fact_lock
        off = fact_lock.wrong_cards(kind, mark.stem, day, cap, [(png, lead_alt)] + (extra or []))
        if off and held.ask_redraw(mark.stem, off): sys.exit(f"{mark.stem}: drawn again from fresh data before it posts: {'; '.join(off)[:600]}")
    text, text_bsky, edited = copy_edit(text, mark.stem, {**(cap or {}), **(described(alt, [(png, lead_alt)] + (extra or []) + (reply or []), (cap or {}).get("facts")) if held.CARDS else {})}, seen, kind, text_bsky, date,
                                        keep_on_fail=kind == "nhl-special" or bool((cap or {}).get("at")))   # a caption checked ahead of time stands if the editor is down
    reviewed(mark.stem, edited, cap)
    if cap and cap.get("link"):   # a promo's link goes in after the checks, above the hashtags
        text, text_bsky = with_link(text, cap["link"]), with_link(text_bsky, cap["link"]) if text_bsky else None
    if cap and cap.get("cta"):
        text, text_bsky = with_cta(text, cap["cta"]), with_cta(text_bsky, cap["cta"]) if text_bsky else None
    if cap and cap.get("credit"):   # {"x": line, "bluesky": line}: who reported it
        text, text_bsky = with_credit(text, cap["credit"]["x"], cap.get("tag_approved")), with_credit(text_bsky or text, cap["credit"]["bluesky"], cap.get("tag_approved"))
    if cap and cap.get("league_tags"):
        text, text_bsky = add_league_tags(text, cap["league_tags"]), add_league_tags(text_bsky, cap["league_tags"]) if text_bsky else None
    import fact_lock   # after the last edit: every sentence and card figure worked out again from the game itself (Eric, Dec 29 2026)
    (text, text_bsky), sent, looked = fact_lock.last_look(kind, mark.stem, day, cap, [text, text_bsky], [(png, lead_alt)] + (extra or []))
    if looked:
        signoff.review(mark.stem, "claim check", "pass", json.dumps(looked, ensure_ascii=False))
        if looked.get("cards left off"): done["cards_left_off"] = [f"{len(looked['cards left off'])} of {1 + len(extra or [])} cards"] + looked["why"]   # social/watch.py tells the project
        if not sent:
            held.hold(mark.stem, seen, looked["why"])   # else every run pays for another look
            signoff.refuse(mark.stem, "every card has a figure that disagrees with the game: " + "; ".join(looked["why"]))
        (png, lead_alt), extra = sent[0], sent[1:] or None
        if looked.get("cut"): text, text_bsky = guard_copy(text, mark.stem), guard_copy(text_bsky, mark.stem) if text_bsky else None
    import day_check   # standings and Tonight: the same, from the day's own tables
    if kind in day_check.KIND:
        try: (new, new_bsky), looked = day_check.last_look(kind, date, cap, [text, text_bsky])
        except day_check.Unreadable as e: signoff.refuse(mark.stem, str(e))
        if looked["cut"]:
            if kind in HEADLINES:   # NHL: the team tags follow the words that are left
                from captions import retag
                new, new_bsky = retag(new), retag(new_bsky) if new_bsky else None
            text, text_bsky = guard_copy(new, mark.stem), guard_copy(new_bsky, mark.stem) if new_bsky else None
        signoff.review(mark.stem, "claim check", "pass", json.dumps(looked, ensure_ascii=False))
    if why := too_long(text, text_bsky):   # both platforms, before either one posts
        sys.exit(f"{why}. Nothing posted.")
    signed = signoff.sign(mark.stem, kind, day, seen, cap, [text, text_bsky, alt, lead_alt] + [al for _, al in extra or []])   # the Editor in Chief's final read
    failed, new = [], False
    for name, fn in (("x", x_post), ("bluesky", bsky_post)):
        if done.get(name):
            log(f"[{name}] already posted: {done[name]}")
            continue
        day = re.fullmatch(r"\d{4}-\d\d-\d\d", full.parent.name)   # recaps live in graphics/<sport>/.../<game date>/
        if name == "x" and kind.endswith("-recap") and day and x_too_old(day[0]):
            log("[x] this recap is too old for X now; Bluesky only")
            done["x_skipped"] = "too old for X"; continue   # on purpose, so the post watch doesn't read it as an X outage
        try:
            ru = {"reply_to": under[name]} if name == "x" and under and under.get("x") else \
                 {"reply": under[name]} if name == "bluesky" and under and under.get("bluesky") else {}
            try:
                url = fn(png, text if name == "x" else (text_bsky or text), lead_alt, live, extra=extra, **ru)
            except requests.HTTPError as e:
                if not ru: raise
                log(f"[{name}] reply under the preview failed ({e}); posting on its own so the recap is not lost")
                ru = {}; url = fn(png, text if name == "x" else (text_bsky or text), lead_alt, live, extra=extra)
            if url:
                done[name] = url; new = True
                if ru: done[f"{name}_thread"] = True
                if live and reply:
                    done["phone"] = True
                    if name == "bluesky": done["bsky_ref"] = dict(BSKY_LAST)
        except requests.HTTPError as e:
            r = e.response
            if r is not None and r.status_code == 402:
                log(f"[{name}] not posted: X API credits are used up. Add credits at https://console.x.com")
            else:
                log(f"[{name}] FAILED: {e} {r.text[:300] if r is not None else ''}")
            failed.append(name)   # an empty balance is a missed post too, never a green run
        except Exception as e:
            log(f"[{name}] FAILED: {e!r}"); failed.append(name)
    def save():
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(json.dumps(done, indent=2, ensure_ascii=False) + "\n")
    if live and reply and done.get("phone"):
        save()   # the main post is on record before the reply is tried
        failed += phone_reply(done, kind, reply); new = True
    if live and new:
        done["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        done["copy_editor"] = edited; done["signoff"] = signed
        save()
        log(f"wrote {mark.relative_to(ROOT)}")
    return failed


def post_nfl(a, live, sport="nfl"):
    """NFL recaps: graphics/nfl/<date>/<game_id>.json (caption) + its PNG. Posts the drafts for that day,
    oldest kickoff first, or only --game. A recap goes out once per platform (graphics/posted/nfl-<game_id>.json)."""
    day = ROOT / f"graphics/{sport}/{a.date}"
    caps = sorted(day.glob("*.json")) if day.exists() else []
    if a.game:
        caps = [c for c in caps if c.stem == a.game]
    if not caps:
        log(f"no {sport.upper()} drafts in graphics/{sport}/{a.date}" + (f" for {a.game}" if a.game else "")); return
    failed = []
    for c in caps:
        cap = json.load(open(c))
        png = day / cap["png"]
        log(f"== {sport} {c.stem} mode={a.mode}")
        if sport == "nfl" and "qc" in cap and not cap["qc"].get("pass"):
            log(f"{c.stem}: model QC failed, not posting: {'; '.join(cap['qc'].get('fails', []))}"); failed.append(f"{c.stem}:qc"); continue
        if sport == "nba" and cap.get("status") != "auto":
            log(f"{c.stem}: status {cap.get('status')!r}, not posting"); continue
        if not png.exists():
            log(f"missing {png.relative_to(ROOT)}"); failed.append(c.stem); continue
        failed += [f"{c.stem}:{p}" for p in post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/{sport}-{c.stem}.json", live,
                                                       text_bsky=cap.get("text_bsky"), cap=cap, kind=f"{sport}-preview" if c.stem.endswith("_preview") else f"{sport}-recap",
                                                       extra=[(day / p, al) for p, al in cap.get("more", [])])]
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


def post_nhl_game(a, live):
    """NHL game recaps (nhl/game/live.py): graphics/nhl/recaps/<date>/<game_id>.json + .png, one game per call.
    X gets "text", Bluesky "text_bsky". Posted once per platform (graphics/posted/nhl-game-<game_id>.json)."""
    c = ROOT / f"graphics/nhl/recaps/{a.date}/{a.game}.json"
    if not c.exists():
        sys.exit(f"no NHL recap queued at {c.relative_to(ROOT)}")
    cap = json.load(open(c))
    png = c.parent / cap["png"]
    log(f"== nhl-game {a.game} mode={a.mode}")
    if cap.get("status") != "auto":
        sys.exit(f"{a.game} is not cleared to post: status {cap.get('status')}")
    under = {}   # Game of the Night thread test: on a thread day the recap replies under that game's preview (gotn_thread.py)
    if cap.get("gotn") and gotn_thread.is_thread_day("nhl", a.date):
        under = gotn_thread.parent("nhl", a.game, ROOT)
        log(f"[thread] Game of the Night thread day: replying under the preview on {', '.join(under) or 'no platform (posting on its own)'}")
    failed = post_one(png, cap["text"], cap["alt"], ROOT / f"graphics/posted/nhl-game-{a.game}.json", live, cap.get("text_bsky"),
                      cap=cap, kind="nhl-recap", under=under)
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


# Eric, Dec 12: preview captions never say who we think wins and never mention the model. The pick is on the cards only.
PICK_TALK = re.compile(r"\b(?:model\w*|simulat\w*|sims?|10,?000|probabilit\w*|xG|expected goals|picks?|picked|favou?rites?|"
                       r"favored|predict\w*|projected|projection|odds|underdogs?|chance|likely final|will win|should win)\b", re.I)


def preview_facts(folder, th):
    """What the Copy Editor may check a preview caption against: records, recent results, stakes, the card stats.
    No pick, win chance or projected score (Eric, Dec 12: captions never say who we think wins)."""
    out = {"rules": "Game preview, one caption for four cards. Captions must NOT name a pick, favorite, odds, win chance, projected score or "
                    "the model. A caption may repeat its card's headline numbers.", "game": th.get("game")}
    f = folder / "facts.json"
    if f.exists():
        F = json.loads(f.read_text())
        out["listing"] = F.get("listing")
        for t, T in F.get("teams", {}).items():
            out[t] = {"name": T.get("name"), "record": T.get("record"), "pts": T.get("pts"),
                      "recent": [{k: r.get(k) for k in ("date", "opp", "home", "gf", "ga", "result")} for r in T.get("recent", [])],
                      "stats": {k: {"value": m.get("season"), "last10": m.get("last10"), "rank": m.get("rank")} for k, m in T.get("metrics", {}).items()},
                      "little": {k: {"value": v.get("disp"), "rank": v.get("rank"), "label": v.get("label")} for k, v in T.get("little", {}).items()}}
        out["h2h"] = F.get("h2h")
        out["goalies"] = {t: g for t, g in F.get("goalies", {}).items() if g}
    return out


def check_goalies(game, th, folder):
    """Hold a preview whose goalie card or words name someone other than the goalies its win chance assumes. The next run
    builds the preview again, so a hold clears itself once the two agree; social/held.py says how to release one."""
    import claims, held
    f, c = folder / "facts.json", folder / "copy.json"
    if not f.exists():
        return
    F, C = json.loads(f.read_text()), json.loads(c.read_text()) if c.exists() else {}
    if "model_starters" not in F:   # facts built before this check
        return
    p = th["posts"][0]
    png, alt = next(((m, al) for m, al in p.get("more", []) if al.startswith("The goalies.")), (p["png"], None))
    words = [p["text"], p["text_bsky"]] + [C.get(k) for k in ("headline_card", "v2_pick_line", "v2_little_title", "v2_little_line",
             "v2_ladder_title", "v2_ladder_line") + (("v2_goalies_title",) if alt else ())]
    bad, label = claims.preview_goalies(F, alt) + claims.other_goalies(words, F), f"nhl-preview-{game}"
    if not bad or held.released(label, ROOT / png):
        return
    held.hold(label, ROOT / png, bad)
    sys.exit(f"{th['game']}: preview HELD, nothing posted: {'; '.join(bad)}")


def post_nhl_preview(a, live):
    """NHL game preview (nhl/game/preview_thread.py): out/preview/<date>_<A>_at_<H>/thread.json, built in the same run.
    One post with up to four cards, on the platforms the file names (Eric, Dec 22: every game on Bluesky, featured games on X).
    Every post passes the Copy Editor and mechanical gates BEFORE the first one goes out, so it never stops halfway
    on a held caption. More than one post would go out as a thread, each replying to the one before.
    graphics/posted/nhl-preview-<game_id>.json records every post, so a rerun picks up where a failure stopped."""
    hits = [t for t in (ROOT / "out/preview").glob(f"{a.date}_*/thread.json") if json.load(open(t))["game_id"] == int(a.game)]
    if not hits:
        sys.exit(f"no preview built for game {a.game} on {a.date}")
    th = json.load(open(hits[0]))
    log(f"== nhl-preview {th['game']} ({a.game}) mode={a.mode}, {len(th['posts'])} posts")
    if th.get("status") != "auto":
        sys.exit(f"{th['game']}: preview HELD, not posting: {'; '.join(th.get('needs_review', []))}")
    mark = ROOT / f"graphics/posted/nhl-preview-{a.game}.json"
    done = json.load(open(mark)) if mark.exists() else {}
    where = th.get("platforms") or ["x", "bluesky"]
    if all(done.get(f"{n}_done") for n in where):
        log(f"already posted on {' and '.join(where)}: {mark.relative_to(ROOT)}"); return
    q = ""
    if th.get("gotn") and gotn_thread.is_thread_day("nhl", a.date):   # Game of the Night thread test: the approved question, if any
        q = gotn_thread.question("nhl", a.date, ROOT, bad=PICK_TALK, game=th["game"])
        log(f"[thread] Game of the Night thread day; question: {q or 'none approved for this game, posting without one'}")
    import signoff
    signoff.start(f"nhl-preview-{a.game}")
    facts = preview_facts(hits[0].parent, th)
    check_goalies(a.game, th, hits[0].parent)
    signoff.review(f"nhl-preview-{a.game}", "graphic check", "pass", "goalie card and words name the goalies the win chance assumes")
    f, p0 = hits[0].parent / "facts.json", th["posts"][0]
    if f.exists():
        import league_check   # the league's own feed, read now: teams, home and away, start time, records, published goalies
        league_check.gate("nhl-preview", json.loads(f.read_text())["date"], f"nhl-preview-{a.game}", ROOT / p0["png"], {"facts": json.loads(f.read_text())},
                          [p0["text"], p0.get("text_bsky"), p0.get("alt")] + [al for _, al in p0.get("more", [])])
    ready, reports = [], []
    said = done.get("copy_editor") if any(done.get(f"{n}_done") for n in ("x", "bluesky")) else None
    if said and len(said) == len(th["posts"]) and all(r.get("after") for r in said):   # out on one platform: same checked words on the other
        th = {**th, "copy_approved": "the first platform's Copy Editor pass",
              "posts": [{**p, "text": r["after"], "text_bsky": r["after"]} for p, r in zip(th["posts"], said)]}
    for i, p in enumerate(th["posts"], 1):
        png = ROOT / p["png"]
        if not png.exists():
            sys.exit(f"missing card {p['png']}: nothing posted")
        import held
        seen = [png] + [f for f in [ROOT / m for m in [p.get("png2")] + [m for m, _ in p.get("more", [])] if m] if f.exists()]   # every card in the post
        # every card's alt text: the editor must not write about "this card" when the post carries several
        alt = " ".join([p["alt"]] + [al for _, al in p.get("more", [])])
        cap = {"alt": alt, "facts": facts, "headline": None}
        if p.get("more"):
            cap["facts"] = {**facts, "images": f"One post with {len(p['more']) + 1} images side by side; the alt text covers all of them. "
                                               "Write about the games, never about cards or which card a game is on."}
        if th.get("copy_approved"):
            cap["copy_approved"] = th["copy_approved"]
        tx, tb, rep = copy_edit(no_mentions(p["text"]), f"{th['game']} post {i}", cap, seen if held.CARDS and len(seen) > 1 else png, "nhl-preview", no_mentions(p["text_bsky"]),
                                keep_on_fail=True)
        if PICK_TALK.search(tx) or PICK_TALK.search(tb or ""):   # the editor put a pick or the model back in: keep the checked original
            log(f"[copy-editor] {th['game']} post {i}: rewrite names a pick or the model; posting the checked original")
            tx = guard_copy(no_mentions(p["text"]), f"{th['game']} post {i}")
            tb = guard_copy(no_mentions(p["text_bsky"]), f"{th['game']} post {i} (bluesky)")
            rep["verdict"] = "KEPT ORIGINAL"
            if PICK_TALK.search(tx) or PICK_TALK.search(tb or ""):
                sys.exit(f"{th['game']} post {i}: caption names a pick or the model. Nothing posted.")
        if why := too_long(tx, tb):
            sys.exit(f"post {i}: {why}. Nothing posted.")
        if q and i == 1:   # added after the Copy Editor, so Eric's approved words are never rewritten
            tb = tb or tx
            if gotn_thread.room(tx, q) and len(gotn_thread.with_question(tb, q)) <= 300:
                tx, tb = gotn_thread.with_question(tx, q), gotn_thread.with_question(tb, q)
            else:   # a question must never cost the preview its post
                log("::warning title=Game of the Night question left off::it would not fit under the caption")
        extra = []
        if p.get("png2"):   # second card of the pair, its own image so a tap opens it full size
            if not (ROOT / p["png2"]).exists():
                sys.exit(f"missing card {p['png2']}: nothing posted")
            extra = [(ROOT / p["png2"], p.get("alt2") or p["alt"])]
        for m, al in p.get("more", []):   # up to 4 cards in one post
            if not (ROOT / m).exists():
                sys.exit(f"missing card {m}: nothing posted")
            extra.append((ROOT / m, al))
        ready.append((png, tx, tb or tx, p["alt"], extra)); reports.append(rep)
    reviewed(f"nhl-preview-{a.game}", reports[-1] if reports else None, th)
    signed = signoff.sign(f"nhl-preview-{a.game}", "nhl-preview", th.get("date") or a.date, ROOT / p0["png"], {"facts": facts},
                          [x for _, tx, tb, alt, extra in ready for x in [tx, tb, alt] + [al for _, al in extra]])   # the Editor in Chief's final read
    failed, new = [], False
    for name in where:
        if done.get(f"{name}_done"):
            log(f"[{name}] already posted"); continue
        urls = done.setdefault(name, [])
        refs = done.setdefault("bsky_refs", []) if name == "bluesky" else None
        try:
            for i, (png, tx, tb, alt, extra) in enumerate(ready):
                if i < len(urls):
                    continue   # posted on an earlier run
                if name == "x":
                    url = x_post(png, tx, alt, live, extra=extra, reply_to=urls[-1].rsplit("/", 1)[-1] if urls else None)
                else:
                    reply = {"root": refs[0], "parent": refs[-1]} if refs else None
                    url = bsky_post(png, tb, alt, live, extra=extra, reply=reply)
                    if url: refs.append(dict(BSKY_LAST))
                if not url:
                    break   # dry run (or platform skipped): nothing more to chain onto
                urls.append(url); new = True
                log(f"[{name}] post {i + 1}/{len(ready)}: {url}")
            if live and len(urls) == len(ready):
                done[f"{name}_done"] = True
        except requests.HTTPError as e:
            r = e.response
            if r is not None and r.status_code == 402:
                log(f"[{name}] not posted: X API credits are used up. Add credits at https://console.x.com")
            else:
                log(f"[{name}] FAILED: {e} {r.text[:300] if r is not None else ''}")
            failed.append(name)
        except Exception as e:
            log(f"[{name}] FAILED: {e!r}"); failed.append(name)
    if live and new:
        done["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        done["copy_editor"] = reports; done["signoff"] = signed
        f = hits[0].parent / "facts.json"   # who we said is in goal, so the post watch can see a late change
        shown = [al for _, al in th["posts"][0].get("more", []) if al.startswith("The goalies.")]
        if f.exists() and shown: done["starters"] = {t: g["name"] for t, g in (json.loads(f.read_text()).get("goalies") or {}).items() if g}
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(json.dumps(done, indent=2, ensure_ascii=False) + "\n")
        log(f"wrote {mark.relative_to(ROOT)}")
    if failed:
        sys.exit(f"failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
