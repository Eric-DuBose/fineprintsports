"""The Substack article two ways: a reading preview, and a paste kit for posting from a phone (copy buttons for the text, numbered images to save).

    python3 nhl/holiday/page.py 2026-12-22     # after cards.py and pictures.py -> out/holiday/page/ and out/holiday/kit/
"""
import html, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import facts, paragraphs as PG, pictures, wishes as WI   # noqa: E402

TITLE, SUB = "32 Christmas wishes for the NHL", "What every team should celebrate, what it still needs, and nine players whose seasons need explaining"
P = {n: f"pic_{{day}}_{i}.png" for i, n in enumerate(pictures.NAMES, 1)}
CARD = {d: f"nhl_wishes_{{day}}_{i}.png" for i, d in enumerate(("Atlantic", "Metropolitan", "Central", "Pacific"), 2)}
# where each picture goes: after a team's paragraphs, or after a closer look (team + "+")
AFTER = {"TBL+": "droughts", "DET": "owed", "NYI": "goalies", "WSH": "chances", "PHI": "missing", "COL": "avs", "STL": "blues", "WPG": "race", "EDM": "mcdavid", "ANA": "gauthier", "SEA": "hot"}
ALT = dict(tree="Four Christmas trees in the snow, one per NHL division, with team logos as ornaments from first place at the top to eighth", Atlantic="Atlantic Division: one thing to celebrate and one wish for each team", Metropolitan="Metropolitan Division: one thing to celebrate and one wish for each team",
           Central="Central Division: one thing to celebrate and one wish for each team", Pacific="Pacific Division: one thing to celebrate and one wish for each team", droughts="Brayden Point kept shooting through his 14-game goal drought. Cole Caufield did not.",
           owed="Detroit, Calgary, the Rangers, Utah and Tampa Bay have scored 10 to 18 fewer goals than their chances were worth", goalies="The five goalies who have saved the most goals compared with average, led by Joel Hofer and Ilya Sorokin", chances="The best five-on-five teams by expected goals share. Washington and Utah are outside the playoffs.",
           missing="Five scorers well behind last season's goal totals", avs="Colorado's seven players with 10 or more goals", blues="Joel Hofer has kept out 18 goals more than average and Jordan Binnington has allowed 16 more", race="Dallas, Nashville and St. Louis have 46 points, Utah 45 and Winnipeg 43",
           mcdavid="Connor McDavid has 82 points in 39 games and needs 118 more to reach 200", gauthier="Where Cutter Gauthier's 31 goals came from, with 14 on the power play", hot="Seattle, Edmonton, Anaheim, New Jersey and Colorado have scored 10 to 25 more goals than their chances were worth")


def flow(day):
    """The article in order: ("h2"|"h3"|"p", text) and ("img", name)."""
    F, R = PG.load(day); WI.wishes(F, strict=False); out, d = [("img", "tree")] + [("p", x) for x in PG.INTRO], None
    for k, t in F.items():
        if t["division"] != d: d = t["division"]; out += [("h2", f"{d} Division"), ("img", d)]
        out += [("h3", f"{PG.FULL[k]} ({t['record']})")] + [("p", x) for x in PG.paras(k, t, R[k])]
        if k in AFTER: out.append(("img", AFTER[k]))
        for h, b in PG.looks(k, t, R[k]): out += [("h3", h)] + [("p", x) for x in b]
        if k + "+" in AFTER: out.append(("img", AFTER[k + "+"]))
    return out + [("p", x) for x in PG.CLOSE]


ROOT_CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#141210);--ink:light-dark(#1a1612,#eee9e1);--mute:light-dark(#5f564c,#a69d92);--rule:light-dark(#e4ddd2,#34302b);--acc:#B4361B}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:18px/1.6 Inter,system-ui,sans-serif}
main{max-width:680px;margin:0 auto;padding:24px 18px 64px}h1{font-size:clamp(30px,8vw,44px);line-height:1.1;letter-spacing:-.02em;margin:0 0 8px}h2{font-size:29px;line-height:1.15;margin:48px 0 10px}h3{font-size:22px;line-height:1.25;margin:34px 0 6px}p{margin:0 0 16px}img{max-width:100%;height:auto;display:block}"""
HEAD = '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{t}</title><meta name="claude:search" content="{s}"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{c}</style></head><body><main>'
KIT_CSS = """.steps{background:light-dark(#f4efe6,#221f1b);padding:14px 16px;border-radius:8px;font-size:16px}.steps ol{margin:6px 0 8px;padding-left:22px}section{border-top:2px solid var(--ink);margin-top:24px;padding-top:12px}.lab{font-weight:800;font-size:16px;color:light-dark(#B4361B,#F08A70);margin:10px 0 6px}
button{font:700 17px Inter,system-ui,sans-serif;min-height:48px;padding:10px 16px;border-radius:8px;border:0;background:var(--acc);color:#fff;width:100%}button.ok{background:#1E7A46}.txt{max-height:150px;overflow:auto;border:1px solid var(--rule);border-radius:8px;padding:8px 12px;margin-top:8px;font-size:15px}.txt h2{font-size:18px;margin:12px 0 4px}.txt h3{font-size:16px;margin:12px 0 4px}.hint{font-size:15px;color:var(--mute);margin:0 0 8px}"""
JS = """<script>{const copy=async(el,b)=>{const plain=el.innerText.trim(),done=m=>{b.textContent=m;b.classList.add('ok')};
try{await navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([el.innerHTML],{type:'text/html'}),'text/plain':new Blob([plain],{type:'text/plain'})})]);done('Copied')}
catch(e){const r=document.createRange();r.selectNodeContents(el);const s=getSelection();s.removeAllRanges();s.addRange(r);let ok=false;try{ok=document.execCommand('copy')}catch(e2){}if(ok){s.removeAllRanges();done('Copied')}else b.textContent='Copy was blocked. The text is selected, so press and hold it to copy.'}};
document.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>copy(document.getElementById(b.dataset.t),b)))}</script>"""


def build(day):
    items = flow(day); esc = lambda x: html.escape(x, quote=False); H = facts.ROOT / "out/holiday"; made = []; names = {}
    for sub in ("page", "kit"): shutil.rmtree(H / sub, ignore_errors=True); (H / sub).mkdir(parents=True)
    for i, (_, n) in enumerate([x for x in items if x[0] == "img"], 1):
        src = (f"nhl_wishes_{day}_1.png" if n == "tree" else (P.get(n) or CARD[n]).format(day=day)); names[n] = (i, f"{i:02d}-{n.lower()}.png")
        for sub in ("page", "kit"): shutil.copy(H / src, H / sub / names[n][1])
    tag = lambda k, x: f'<img src="{names[x][1]}" alt="{html.escape(ALT[x])}">' if k == "img" else f"<{k}>{esc(x)}</{k}>"
    (H / "page/index.html").write_text(HEAD.format(t=TITLE, s="A hockey article with stats and pictures on all 32 NHL teams at Christmas: what to celebrate, one wish each, and closer looks at nine players. Grouped by division.", c=ROOT_CSS + "main>img{width:100%;margin:22px 0;border-radius:6px}")
                                       + f'<h1>{TITLE}</h1><p style="color:var(--mute)">{SUB}</p>' + "\n".join(tag(*x) for x in items) + "</main></body></html>\n")
    blocks, cur = [], []
    for k, x in items + [("img", None)]:
        if k != "img": cur.append(tag(k, x)); continue
        if cur: blocks.append(("txt", "".join(cur))); cur = []
        if x: blocks.append(("img", x))
    n = 0; b = [f'<section><div class="lab">Title</div><button data-t="ti">Copy title</button><div class="txt" id="ti">{TITLE}</div><div class="lab">Subtitle</div><button data-t="su">Copy subtitle</button><div class="txt" id="su">{SUB}</div></section>']
    for k, x in blocks:
        if k == "txt": n += 1; b.append(f'<section><div class="lab">Text {n}</div><button data-t="t{n}">Copy text {n}</button><div class="txt" id="t{n}">{x}</div></section>')
        else: b.append(f'<section><div class="lab">Image {names[x][0]}</div>{tag("img", x)}</section>')
    m = len(names)
    (H / "kit/index.html").write_text(HEAD.format(t="NHL Christmas article paste kit", s="A phone-friendly kit for posting the NHL Christmas article: copy buttons for the title, subtitle and each block of text, with numbered images to save, in posting order.", c=ROOT_CSS + KIT_CSS)
        + f'<h1>NHL Christmas article paste kit</h1><div class="steps"><b>How to post from your phone</b><ol><li>Save the {m} images to Photos in order. Press and hold each one, then tap Save to Photos.</li><li>Start a new post in the Substack app. Copy the title and subtitle into their fields.</li>'
          f'<li>Work down this page: add Image 1, paste Text 1, add Image 2, and so on.</li><li>Check that the headings came through, then publish. If one pasted as plain text, select it and set it as a heading.</li></ol>Short on time? Keep images 1, 2, 3, 5, 9 and 13. The text reads fine without the others.</div>' + "\n".join(b) + "</main>" + JS + "</body></html>\n")
    return names, n


if __name__ == "__main__":
    names, n = build(sys.argv[1]); print(n, "text blocks"); [print(i, f) for i, f in names.values()]
