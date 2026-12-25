"""Four Substack articles, one per division (Eric, Dec 24), two ways: a reading preview, and a paste kit (whole-article copy buttons, with text pieces and numbered images as a backup).

    python3 nhl/holiday/page.py 2026-12-22     # after cards.py and pictures.py -> out/holiday/page/ and out/holiday/kit/
"""
import base64, html, json, pathlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import deepdive as DD, facts, paragraphs as PG, pictures, players, scorecards as SC   # noqa: E402

DIVS = list(DD.PARTS)
P = {n: f"pic_{{day}}_{i}.png" for i, n in enumerate(pictures.NAMES, 1)}
# where each picture goes: after a team's paragraphs, or after a closer look (team + "+")
AFTER = {"STL": "blues", "EDM": "mcdavid", "ANA": "gauthier"}
ALT = dict(tree="Four Christmas trees in the snow, one per NHL division, with team logos as ornaments from first place at the top to eighth", Atlantic="Atlantic Division: one thing to celebrate and one wish for each team", Metropolitan="Metropolitan Division: one thing to celebrate and one wish for each team",
           Central="Central Division: one thing to celebrate and one wish for each team", Pacific="Pacific Division: one thing to celebrate and one wish for each team", droughts="Brayden Point kept shooting through his 14-game goal drought. Cole Caufield did not.",
           owed="Detroit, Calgary, the Rangers, Utah and Tampa Bay have scored 10 to 18 fewer goals than their chances were worth", goalies="The five goalies who have saved the most goals compared with average, led by Joel Hofer and Ilya Sorokin", chances="The best five-on-five teams by expected goals share. Washington and Utah are outside the playoffs.",
           missing="Five scorers well behind last season's goal totals", avs="Colorado's seven players with 10 or more goals", blues="Joel Hofer has kept out 18 goals more than average and Jordan Binnington has allowed 16 more", race="Dallas, Nashville and St. Louis have 46 points, Utah 45 and Winnipeg 43",
           mcdavid="Connor McDavid has 82 points in 39 games and needs 118 more to reach 200", gauthier="Where Cutter Gauthier's 31 goals came from, with 14 on the power play", hot="Seattle, Edmonton, Anaheim, New Jersey and Colorado have scored 10 to 25 more goals than their chances were worth")


def flow(day):
    """One article per division: ("h2"|"h3"|"p", text), ("gift", (label, text)) and ("img", name). Team images are "score:TBL" and "players:TBL"."""
    F, R = PG.load(day); S = json.loads((facts.ROOT / f"out/holiday/season_{day}.json").read_text()); GIFTS.update(SC.gifts(F, R)); arts = {}
    for d, (_, _, intro, close) in DD.PARTS.items():
        out = [("img", f"score:{d}")] + [("p", x) for x in intro + DD.HOW]
        for k, t in F.items():
            if t["division"] != d: continue
            g = {"ov": S[k]["overall"], **{a: b["g"] for a, b in S[k]["s"].items()}}
            out += [("h2", f"{PG.FULL[k]}: {SC.rec(t)}"), ("why", DD.WHY[k].format(**g)), ("img", f"score:{k}")] + [("p", x) for x in PG.paras(k, t, R[k])]
            if k in players.DIVE: out.append(("img", f"players:{k}"))
            elif k in AFTER: out.append(("img", AFTER[k]))
            for h, b in PG.looks(k, t, R[k]): out += [("h3", h), ("p", b[0])] + ([("img", "droughts")] if k == "MTL" else []) + [("p", x) for x in b[1:]]   # Point and Caufield side by side, once both have been introduced
            if k in players.DIVE and k in AFTER: out.append(("img", AFTER[k]))
            for h, b in DD.DIVE.get(k, []): out += [("h3", h)] + [("p", x) for x in b.split("\n\n")]
            out += [("gift", ("Celebrate", GIFTS[k][0])), ("gift", ("Christmas wish", GIFTS[k][1]))]   # the last thing in every team's writeup, at the article's own text size
        arts[d] = out + [("hr", "")] + [("img", "score:ALL") if x == "@ALL" else ("p", x) for x in close]
    return arts


GIFTS = {}   # team -> (celebrate, wish)


def alt(n):
    if n == "score:ALL": return "Season grades for all 32 NHL teams, from Carolina's A+ to Vancouver's F"
    kind, _, k = n.partition(":")
    if k in DIVS: return f"A Christmas tree with the eight {k} Division teams in order of the standings, each with its record and season grade"
    if kind == "wish": return f"A lit Christmas tree in the snow with presents in {PG.FULL[k]} colors"
    return ALT[n] if not k else f"{PG.FULL[k]} season scorecard: grades, scoring leaders, lines and goalies" if kind == "score" else f"{PG.FULL[k]} player breakdown: this season against last season"


ROOT_CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#141210);--ink:light-dark(#1a1612,#eee9e1);--mute:light-dark(#5f564c,#a69d92);--rule:light-dark(#e4ddd2,#34302b);--acc:#B4361B}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:18px/1.6 Inter,system-ui,sans-serif}
main{max-width:680px;margin:0 auto;padding:24px 18px 64px}h1{font-size:clamp(30px,8vw,44px);line-height:1.1;letter-spacing:-.02em;margin:0 0 8px}h2{font-size:29px;line-height:1.15;margin:48px 0 10px}h3{font-size:22px;line-height:1.25;margin:34px 0 6px}p{margin:0 0 16px}hr{border:0;border-top:2px solid var(--rule);margin:36px 0}img{max-width:100%;height:auto;display:block}"""
HEAD = '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{t}</title><meta name="claude:search" content="{s}"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{c}</style></head><body><main>'
KIT_CSS = """.steps{background:light-dark(#f4efe6,#221f1b);padding:14px 16px;border-radius:8px;font-size:16px}.steps ol{margin:6px 0 8px;padding-left:22px}section{border-top:2px solid var(--ink);margin-top:24px;padding-top:12px}.lab{font-weight:800;font-size:16px;color:light-dark(#B4361B,#F08A70);margin:10px 0 6px}
button{font:700 17px Inter,system-ui,sans-serif;min-height:48px;padding:10px 16px;border-radius:8px;border:0;background:var(--acc);color:#fff;width:100%}button.ok{background:#1E7A46}.txt{max-height:150px;overflow:auto;border:1px solid var(--rule);border-radius:8px;padding:8px 12px;margin-top:8px;font-size:15px}.txt h2{font-size:18px;margin:12px 0 4px}.txt h3{font-size:16px;margin:12px 0 4px}.hint{font-size:15px;color:var(--mute);margin:0 0 8px}"""
NAV_CSS = """nav{display:flex;flex-wrap:wrap;gap:8px 18px;margin:0 0 22px;font-weight:700}nav a{color:light-dark(#B4361B,#F08A70)}details{margin-top:14px}summary{cursor:pointer;font-weight:700;min-height:44px;padding:10px 0}"""
JS = """<script>{const copy=async(el,b)=>{const tpl=el.tagName==='TEMPLATE',plain=(tpl?el.content.textContent:el.innerText).trim(),done=m=>{b.textContent=m;b.classList.add('ok')};
try{await navigator.clipboard.write([new ClipboardItem({'text/html':new Blob([el.innerHTML],{type:'text/html'}),'text/plain':new Blob([plain],{type:'text/plain'})})]);done('Copied')}
catch(e){let set=false;const on=v=>{v.clipboardData.setData('text/html',el.innerHTML);v.clipboardData.setData('text/plain',plain);v.preventDefault();set=true};
const r=document.createRange();r.selectNodeContents(tpl?b:el);const s=getSelection();s.removeAllRanges();s.addRange(r);document.addEventListener('copy',on,{once:true});let ok=false;try{ok=document.execCommand('copy')}catch(e2){}document.removeEventListener('copy',on);
if(ok&&set){s.removeAllRanges();done('Copied')}else b.textContent=tpl?'Copy was blocked. Use the pieces below.':'Copy was blocked. Select the text and copy it.'}};
document.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>copy(document.getElementById(b.dataset.t),b)))}</script>"""


RAW = "https://raw.githubusercontent.com/Eric-DuBose/fineprintsports"


def small(a, b):
    """256 colors cuts each picture to about a third. The house colors go in exactly, so a C never turns from gold to red and the cream stays cream."""
    from PIL import Image
    im = Image.open(a).convert("RGB")
    if str(b).endswith(".jpg"): im.save(b, quality=88, subsampling=0); return   # the painted scenes; 256 colors would band their skies
    q = im.quantize(240, method=Image.Quantize.MEDIANCUT, kmeans=1, dither=Image.Dither.NONE).getpalette()[:720]
    keep = [int(c[n:n + 2], 16) for c in ("FBF7EF", "1A1612", "4A4239", "B4361B", "1E7A4C", "FFC93C", "7A5200", "1F3A5F", "C8402A", "FBE9DF", "FFFFFF", "FFFDF8", "E3DACB", "DCE8F3", "F4F8FB", "1E5B3E") for n in (0, 2, 4)]
    pal = Image.new("P", (1, 1)); pal.putpalette(keep + q); im.quantize(palette=pal, dither=Image.Dither.NONE).save(b)


def build(day):
    arts = flow(day); esc = lambda x: html.escape(x, quote=False); H = facts.ROOT / "out/holiday"; names = {}
    for sub in ("page", "kit"): shutil.rmtree(H / sub, ignore_errors=True); (H / sub).mkdir(parents=True)
    for d in DIVS:
        for i, n in enumerate([x for k, x in arts[d] if k == "img"], 1):
            src = P[n].format(day=day) if ":" not in n else f"{n.split(':')[0]}_{day}_{n.split(':')[1]}.png"; names[n] = (i, f"{d.lower()}-{i:02d}-{n.replace(':', '-').lower()}.{'jpg' if n.startswith('wish:') or n.split(':')[-1] in DIVS else 'png'}")
            small(H / src, H / "page" / names[n][1]); shutil.copy(H / "page" / names[n][1], H / "kit" / names[n][1])
    def tag(k, x, base=""):
        if k == "img": return f'<img src="{base}{names[x][1]}" alt="{html.escape(alt(x))}">'
        if k == "hr": return "<hr>"
        if k == "gift": return f"<p><strong><em>{x[0]}: {esc(x[1])}</em></strong></p>"   # Eric, Dec 25: the whole line bold italic
        if k == "why": return re.sub(r"^<p>(Grade: [A-F][+-]?)\.", r"<p><strong>\1.</strong>", f"<p>{esc(x)}</p>")   # his too: the grade in bold
        return f"<{k}>{esc(x)}</{k}>"
    nav = '<nav>' + "".join(f'<a href="#{d.lower()}">{d}</a>' for d in DIVS) + "</nav>"
    (H / "page/index.html").write_text(HEAD.format(t="NHL Christmas wishes in four parts", s="Four hockey articles, one per NHL division, with a season grade, a scorecard, something to celebrate and one wish for every team, plus a longer look at 12 of them.", c=ROOT_CSS + NAV_CSS + "article>img{width:100%;margin:22px 0;border-radius:6px}article+article{border-top:3px solid var(--ink);margin-top:64px;padding-top:28px}")
                                       + nav + "\n".join(f'<article id="{d.lower()}"><h1>{DD.PARTS[d][0]}</h1><p style="color:var(--mute)">{DD.PARTS[d][1]}</p>' + "\n".join(tag(*x) for x in arts[d]) + "</article>" for d in DIVS) + "</main></body></html>\n")
    sha = subprocess.run(["git", "log", "-1", "--format=%H", "--", "nhl/holiday/article"], cwd=facts.ROOT, capture_output=True, text=True).stdout.strip()   # commit HOSTED first; the whole-article button points at that commit
    b = []
    for j, d in enumerate(DIVS, 1):
        web = "\n".join(tag(k, x, f"{RAW}/{sha}/nhl/holiday/article/") for k, x in arts[d]); m = sum(k == "img" for k, _ in arts[d]); L = d.lower(); cur, n, pieces = [], 0, []
        for k, x in arts[d] + [("img", None)]:
            if k != "img": cur.append(tag(k, x)); continue
            if cur: n += 1; pieces.append(f'<div class="lab">Text {n}</div><button data-t="{L}{n}">Copy text {n}</button><div class="txt" id="{L}{n}">{"".join(cur)}</div>'); cur = []
            if x: pieces.append(f'<div class="lab">Image {names[x][0]}</div>{tag("img", x)}')
        b.append(f'<section id="{L}"><h2>Part {j}: {d}</h2><div class="lab">Title</div><button data-t="ti{j}">Copy title</button><div class="txt" id="ti{j}">{DD.PARTS[d][0]}</div><div class="lab">Subtitle</div><button data-t="su{j}">Copy subtitle</button><div class="txt" id="su{j}">{DD.PARTS[d][1]}</div>'
                 f'<div class="lab">The whole article, with {m} pictures</div><button data-t="all{j}">Copy the whole article</button><template id="all{j}">{web}</template><details><summary>Pictures didn\'t come through? Post it in pieces</summary>{"".join(pieces)}</details></section>')
    (H / "kit/index.html").write_text(HEAD.format(t="NHL Christmas article paste kit", s="A kit for posting the four NHL Christmas articles: for each one, a button that copies the whole article with its pictures, and text pieces and numbered images as a backup.", c=ROOT_CSS + NAV_CSS + KIT_CSS)
        + f'<h1>NHL Christmas article paste kit</h1>{nav}<div class="steps"><b>How to post each part, best on a computer</b><ol><li>Start a new post at substack.com and copy the title and subtitle into their fields.</li><li>Tap Copy the whole article, click in the body of the post and paste.</li>'
          '<li>Give it a minute, then scroll down and check that the pictures and headings are there.</li><li>Before you publish, choose whether this part goes out by email or only on the site.</li></ol></div>' + "\n".join(b) + "</main>" + JS + "</body></html>\n")
    for sub in ("page", "kit"):   # one self-contained file each, for the artifacts
        uri = lambda m: f'src="data:image/{"jpeg" if m[1].endswith("jpg") else "png"};base64,{base64.b64encode((H / sub / m[1]).read_bytes()).decode()}"'
        (H / f"{sub}-one.html").write_text(re.sub(r'src="([a-z]+-\d\d-[^"/]+)"', uri, (H / sub / "index.html").read_text()))
    md = "\n\n".join(f"# {DD.PARTS[d][0]}\n{DD.PARTS[d][1]}\n\n" + "\n\n".join({"img": f"[IMAGE] {x}", "h2": f"## {x}", "h3": f"### {x}", "p": x, "why": re.sub(r"^(Grade: [A-F][+-]?\.)", r"**\1**", x) if k == "why" else "", "hr": "---"}[k] if k != "gift" else f"***{x[0]}: {x[1]}***" for k, x in arts[d]) for d in DIVS)
    (H / "article-paragraphs.md").write_text(md + "\n")
    return names, {d: (sum(k == "img" for k, _ in a), len(re.findall(r"\S+", " ".join(x if k != "gift" else " ".join(x) for k, x in a if k != "img")))) for d, a in arts.items()}


if __name__ == "__main__":
    names, n = build(sys.argv[1])
    if "--host" in sys.argv:   # copy the pictures into the repo so the whole-article buttons can link to them; commit and push, then run again without it
        D = facts.ROOT / "nhl/holiday/article"; shutil.rmtree(D, ignore_errors=True); D.mkdir()
        [shutil.copy(facts.ROOT / "out/holiday/page" / f, D / f) for _, f in names.values()]
    print("pictures, words:", n)
