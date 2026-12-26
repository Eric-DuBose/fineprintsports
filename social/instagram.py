"""Post an approved carousel, single image or Reel to Instagram (fine.print.sports). Runs in .github/workflows/instagram.yml, by hand only.

Usage: python social/instagram.py check                    signs in, reads the account and today's quota. Posts nothing.
       python social/instagram.py stats                    likes and comments on the last ten posts. Posts nothing.
       python social/instagram.py music "SONG, SONG"      looks songs up in Instagram's music library (no names = what is trending)
       python social/instagram.py fingerprint NAME         checks a draft and prints the fingerprint Eric's approval is tied to
       python social/instagram.py post NAME --mode dry|live

A draft is graphics/instagram/NAME.json, with its JPEGs beside it:
  {"text": caption, "images": [["file.jpg", "alt text"], ...],
   "approved": {"by": "Eric", "when": "2026-12-27", "fingerprint": "..."}}
A Reel has "video": "file.mp4", "cover": "file.jpg" in place of "images" (1080x1920, 3 to 90 seconds).
Eric approves every Instagram post (Dec 24 2026). The fingerprint covers the caption, the alt text and the files, so any
edit after the approval holds the post until Eric approves again. graphics/posted/instagram-NAME.json blocks a second post.

Environment: IG_ACCESS_TOKEN (never expires; Meta app "Fine Print Posting", Unified login). It travels in a header, never in a URL,
so it can't end up in a log. GITHUB_SHA: Meta fetches each image from the public repo at this commit.
"""
import argparse, hashlib, json, os, pathlib, re, struct, sys, time
import requests
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import copycheck   # noqa: E402

API = "https://graph.facebook.com/v27.0"   # host for Unified login tokens
ACCOUNT, USERNAME = "17841452828088878", "fine.print.sports"
RAW = "https://raw.githubusercontent.com/Eric-DuBose/fineprintsports"
MAX_TEXT, MAX_TAGS, MAX_IMAGES, MAX_BYTES = 2200, 5, 10, 8_000_000
REEL_SIZE, REEL_SECONDS, REEL_BYTES = (1080, 1920), (3, 90), 50_000_000   # 50 MB: our own limit, the file sits in the repo


class IGError(RuntimeError):
    pass


def call(method, path, **data):
    tok = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not tok: raise IGError("IG_ACCESS_TOKEN is not set in the repo's Actions secrets")
    r = requests.request(method, f"{API}/{path}", headers={"Authorization": f"Bearer {tok}"}, timeout=60,
                         **{"params" if method == "GET" else "data": data})
    if not r.ok:
        try: e = r.json()["error"]; why = f"{e.get('message')} (code {e.get('code')}, sub {e.get('error_subcode')})"
        except (ValueError, KeyError, TypeError): why = r.text[:200]
        raise IGError(f"{method} {path.split('?')[0]}: {r.status_code} {why}")
    return r.json()


def account():
    """The account the token reaches. Raises unless it is ours."""
    me = call("GET", ACCOUNT, fields="username,followers_count,media_count")
    if me.get("username") != USERNAME: raise IGError(f"the token reaches {me.get('username')!r}, not {USERNAME}")
    return me


def load(name):
    if not re.fullmatch(r"[\w-]+", name): sys.exit(f"bad draft name: {name!r}")
    f = ROOT / f"graphics/instagram/{name}.json"
    if not f.exists(): sys.exit(f"no draft at graphics/instagram/{name}.json")
    d = json.loads(f.read_text())
    if "video" in d: return d, [(f.parent / d["video"], ""), (f.parent / d["cover"], "")]
    return d, [(f.parent / p, alt) for p, alt in d["images"]]


def fingerprint(d, images):
    h = hashlib.sha256(d["text"].encode())
    for p, alt in images: h.update(b"\0" + alt.encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:16]


def mp4_facts(b):
    """(width, height, seconds, index first) read from the file's own header, so the run needs no video tools."""
    moov, mdat = b.find(b"moov"), b.find(b"mdat")
    mv = b.find(b"mvhd", moov)
    if min(moov, mdat, mv) < 0: raise ValueError("not an MP4")
    scale, length = struct.unpack(">IQ" if b[mv + 4] else ">II", b[mv + (24 if b[mv + 4] else 16):][:12 if b[mv + 4] else 8])
    w = h = 0; at = b.find(b"tkhd", moov)
    while at > 0:   # the video track is the one with a size
        end = at - 4 + struct.unpack(">I", b[at - 4:at])[0]
        tw, th = struct.unpack(">II", b[end - 8:end])
        if tw: w, h = tw >> 16, th >> 16
        at = b.find(b"tkhd", at + 4)
    return w, h, length / scale, moov < mdat


def reel_problems(video, cover):
    out = [f"file missing: {p.name}" for p in (video, cover) if not p.exists()]
    if out: return out
    try: w, h, secs, index_first = mp4_facts(video.read_bytes())
    except (ValueError, struct.error, ZeroDivisionError): return [f"not a readable MP4: {video.name}"]
    if (w, h) != REEL_SIZE: out.append(f"bad video size {w}x{h} (use 1080x1920)")
    if not REEL_SECONDS[0] <= secs <= REEL_SECONDS[1]: out.append(f"video is {secs:.0f} seconds (3 to 90 allowed)")
    if not index_first: out.append("video index is at the end of the file (encode with -movflags +faststart)")
    if video.stat().st_size > REEL_BYTES: out.append("video over 50 MB")
    with Image.open(cover) as im:
        if im.format != "JPEG" or im.mode != "RGB" or im.size != REEL_SIZE: out.append("cover is not a 1080x1920 RGB JPEG")
    if cover.stat().st_size > MAX_BYTES: out.append("cover over 8 MB")
    return out


def problems(d, images):
    """Why this draft can't go out. Empty list = fine."""
    text = d.get("text") or ""
    out = [p for p in copycheck.problems(text) if not p.startswith("over length")]   # that limit is X's
    if len(text) > MAX_TEXT: out.append(f"caption over {MAX_TEXT} characters")
    if re.search(r"(?<!\w)@\w", text): out.append("caption @-tags someone")
    if len(re.findall(r"(?<!\w)#\w+", text)) > MAX_TAGS: out.append(f"more than {MAX_TAGS} hashtags")
    if "video" in d: return out + reel_problems(*(p for p, _ in images))
    if not 1 <= len(images) <= MAX_IMAGES: out.append(f"{len(images)} images (1 to {MAX_IMAGES} allowed)")
    sizes = set()
    for p, alt in images:
        if not p.exists(): out.append(f"image missing: {p.name}"); continue
        if not alt.strip(): out.append(f"no alt text: {p.name}")
        with Image.open(p) as im:
            if im.format != "JPEG" or im.mode != "RGB": out.append(f"not an RGB JPEG: {p.name}")
            w, h = im.size
        sizes.add((w, h))
        if w < 1080 or not 0.8 <= w / h <= 1.91: out.append(f"bad size {w}x{h}: {p.name} (use 1080x1350)")
        if p.stat().st_size > MAX_BYTES: out.append(f"over 8 MB: {p.name}")
    if len(sizes) > 1: out.append("images differ in size, so Instagram would crop them to the first one")
    return out


def approval_problem(d, images):
    a = d.get("approved") or {}
    if a.get("by") != "Eric" or not a.get("when"): return "Eric has not approved this post"
    if a.get("fingerprint") != fingerprint(d, images): return "the caption, an image or the video changed after Eric approved it"
    return None


def find_live(text):
    """Link to a recent post with this exact caption, or None. Stops a double post when an earlier run lost its record."""
    for m in call("GET", f"{ACCOUNT}/media", fields="caption,permalink", limit=10).get("data", []):
        if (m.get("caption") or "").strip() == text.strip(): return m["permalink"]
    return None


def wait_ready(cid, tries=30, pause=10):
    for _ in range(tries):
        s = call("GET", cid, fields="status_code,status")
        if s.get("status_code") == "FINISHED": return
        if s.get("status_code") in ("ERROR", "EXPIRED"): raise IGError(f"Instagram could not process a file: {s.get('status')}")
        time.sleep(pause)
    raise IGError("Instagram was still processing the files after 5 minutes")


def publish(text, images):
    """Returns the post's link. The publish call is made once and never repeated, so an unclear answer can't post twice."""
    sha = os.environ.get("GITHUB_SHA") or sys.exit("GITHUB_SHA is not set, so Instagram can't be told where the images are")
    urls = [f"{RAW}/{sha}/{p.relative_to(ROOT).as_posix()}" for p, _ in images]
    if images[0][0].suffix == ".mp4":
        top = call("POST", f"{ACCOUNT}/media", media_type="REELS", video_url=urls[0], cover_url=urls[1], share_to_feed="true", caption=text)["id"]
    elif len(images) == 1:
        top = call("POST", f"{ACCOUNT}/media", image_url=urls[0], alt_text=images[0][1], caption=text)["id"]
    else:
        kids = [call("POST", f"{ACCOUNT}/media", image_url=u, alt_text=alt, is_carousel_item="true")["id"] for u, (_, alt) in zip(urls, images)]
        for k in kids: wait_ready(k)
        top = call("POST", f"{ACCOUNT}/media", media_type="CAROUSEL", children=",".join(kids), caption=text)["id"]
    wait_ready(top)
    try:
        mid = call("POST", f"{ACCOUNT}/media_publish", creation_id=top)["id"]
    except (IGError, requests.RequestException) as e:
        time.sleep(15)
        link = find_live(text)
        if link: return link
        raise IGError(f"publish failed: {e}") from None
    try: return call("GET", mid, fields="permalink")["permalink"]
    except (IGError, requests.RequestException): return f"posted, media id {mid}"


def cmd_check():
    me = account()
    print(f"::notice::Instagram sign-in works: {me['username']}, {me.get('followers_count')} followers, {me.get('media_count')} posts")
    q = call("GET", f"{ACCOUNT}/content_publishing_limit", fields="quota_usage,config")["data"][0]   # needs the publish permission
    print(f"::notice::Publishing allowed: {q.get('quota_usage')} used of {q.get('config', {}).get('quota_total')} in 24 hours. Nothing was posted.")


def cmd_stats():
    me = account(); print(f"::notice::{me.get('followers_count')} followers, {me.get('media_count')} posts")
    for m in call("GET", f"{ACCOUNT}/media", fields="caption,permalink,timestamp,like_count,comments_count", limit=10).get("data", []):
        print(f"::notice::{m.get('timestamp', '')[:10]} {m.get('like_count', '?')} likes, {m.get('comments_count', '?')} comments: {(m.get('caption') or '')[:50]!r} {m.get('permalink')}")


def cmd_music(names):
    """Which songs Instagram lets our account attach to a Reel through its Audio API. Being listed is not permission to use a song."""
    account()
    for q in [n.strip() for n in names.split(",") if n.strip()] or [""]:
        found = call("GET", "ig_audio", audio_type="music", user_id=ACCOUNT, **({"search_query": q} if q else {})).get("audio") or []
        print(f"::notice::{q or 'Trending'}: " + ("; ".join(
            f"{a.get('title')} by {a.get('display_artist')} ({round((a.get('duration_in_ms') or 0) / 1000)} s, id {a.get('audio_id')})" for a in found[:12]) or "nothing found"))


def cmd_post(name, live):
    d, images = load(name)
    mark = ROOT / f"graphics/posted/instagram-{name}.json"
    if mark.exists(): print(f"already posted: {mark.name}"); return
    bad = problems(d, images) or [b for b in [approval_problem(d, images)] if b]
    if bad: sys.exit(f"HELD, nothing posted: {'; '.join(bad)}")
    print(f"{'Reel' if 'video' in d else f'{len(images)} image(s)'}, caption:\n{d['text']}")
    if not live: print("DRY RUN, nothing posted"); return
    account()
    link = find_live(d["text"]) or publish(d["text"], images)
    mark.write_text(json.dumps({"instagram": link, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1) + "\n")
    print(f"::notice::Instagram: {link}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "stats", "music", "fingerprint", "post"]); ap.add_argument("name", nargs="?", default="")
    ap.add_argument("--mode", choices=["dry", "live"], default="dry")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check": return cmd_check()
        if a.cmd == "stats": return cmd_stats()
        if a.cmd == "music": return cmd_music(a.name)
        if a.cmd == "post": return cmd_post(a.name, a.mode == "live")
        d, images = load(a.name); bad = problems(d, images)
        if bad: sys.exit("; ".join(bad))
        print(fingerprint(d, images))
    except (IGError, requests.RequestException) as e:
        print(f"::error::{e}"); sys.exit(1)


if __name__ == "__main__":
    main()
