"""Take the picture of a full page only once everything on it fits.

Dec 28 2026: a page that ran past its bottom edge was saved cut off, the Copy Editor held it at posting time, and the post was missed.
A page that runs over is laid out on a slightly larger sheet and scaled back to the same picture size, up to 10% smaller. If it still
runs over, the render fails, which is hours before the post is due. With strict=False (a page whose post carries phone cards) it is saved
anyway with a warning: a flaw on the website page alone never stops the post (Eric, Dec 28 2026). Free: Chrome measures the page, no model calls.
"""
import datetime as dt, json, pathlib, re, subprocess

CHROME = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars"]
SCALES = (1, .98, .96, .94, .92, .9)
MEASURE = """<script>addEventListener('load',()=>{let e=0;const r=document.createRange(),w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
while(w.nextNode()){const n=w.currentNode;if(!n.textContent.trim()||n.parentElement.closest('script,style'))continue;r.selectNodeContents(n);e=Math.max(e,r.getBoundingClientRect().bottom)}
document.querySelectorAll('body img,body svg').forEach(x=>{e=Math.max(e,x.getBoundingClientRect().bottom)});
document.body.dataset.end=Math.ceil(e-.5)})</script>"""


def bottom(html_path, w, h):
    """How far down the lowest text, logo or drawing on the page ends, in page pixels."""
    html_path = pathlib.Path(html_path)
    probe = html_path.with_suffix(".fit.html"); probe.write_text(html_path.read_text() + MEASURE)
    try:
        dom = subprocess.run(CHROME + ["--virtual-time-budget=2000", f"--window-size={w},{h}", "--dump-dom", probe.as_uri()],
                             check=True, capture_output=True, text=True).stdout
    finally:
        probe.unlink()
    m = re.search(r'data-end="(\d+)"', dom)
    if not m: raise SystemExit(f"{html_path.name}: the layout check did not run")
    return int(m.group(1))


def flaw(out, msg):
    """Note a layout flaw beside the page, for the post watch to report. Used when the post carries phone cards and goes out anyway."""
    print(f"::warning::{msg}. Website page only: the phone cards still post")
    f = pathlib.Path(out).with_suffix(".flaw"); old = json.loads(f.read_text())["flaws"] if f.exists() else []
    f.write_text(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(), "flaws": [*old, msg]}) + "\n")


def shot(html_path, out, w=1200, h=1500, sheet=".card", strict=True):
    """Save the page at w x h (2x pixels). `sheet` is the element that has the page's fixed size. Returns the scale it was drawn at."""
    html_path = pathlib.Path(html_path); page = html_path.read_text()
    pathlib.Path(out).with_suffix(".flaw").unlink(missing_ok=True)
    for z in SCALES:
        W = round(w / z / 4) * 4; H = round(h * W / w)
        if z < 1: html_path.write_text(page + f"<style>html,body,{sheet}{{width:{W}px!important;height:{H}px!important}}</style>")
        end = bottom(html_path, W, H)
        if end <= H:
            break
        print(f"{pathlib.Path(out).name}: the page runs to {end}px of {H}px" + ("" if z == SCALES[-1] else "; drawing it slightly smaller"))
    else:
        msg = f"Layout check failed for {pathlib.Path(out).name}: the content still runs off the bottom at {z:.0%} size"
        if strict:
            html_path.write_text(page); raise SystemExit(msg)
        flaw(out, msg)
    subprocess.run(CHROME + [f"--force-device-scale-factor={2 * w / W}", f"--window-size={W},{H}", f"--screenshot={out}", html_path.as_uri()],
                   check=True, capture_output=True)
    return z
