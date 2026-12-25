"""The NBA Christmas article as two Substack posts, East and West: a reading preview, and a zip per post for posting from a computer (copy buttons, numbered pictures).

    python3 nba/holiday/page.py <article_text.py>     # after scorecards.py -> out/nbaholiday/page.html (one file) and out/nbaholiday/packets/*.zip

The words stay out of the repo until Eric has posted them; the file defines PARTS and T (see its docstring).
"""
import base64, html, importlib.util, json, pathlib, re, shutil, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]; H = ROOT / "out/nbaholiday"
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



def small(a, b):
    """256 colors cuts each picture to about a third. The house colors go in exactly, so a C never turns from gold to red and the cream stays cream."""
    from PIL import Image
    im = Image.open(a).convert("RGB")
    if str(b).endswith(".jpg"): im.save(b, quality=88, subsampling=0); return   # the painted scenes; 256 colors would band their skies
    q = im.quantize(240, method=Image.Quantize.MEDIANCUT, kmeans=1, dither=Image.Dither.NONE).getpalette()[:720]
    keep = [int(c[n:n + 2], 16) for c in ("FBF7EF", "1A1612", "4A4239", "B4361B", "1E7A4C", "FFC93C", "7A5200", "1F3A5F", "C8402A", "FBE9DF", "FFFFFF", "FFFDF8", "E3DACB", "DCE8F3", "F4F8FB", "1E5B3E") for n in (0, 2, 4)]
    pal = Image.new("P", (1, 1)); pal.putpalette(keep + q); im.quantize(palette=pal, dither=Image.Dither.NONE).save(b)


def load(path):
    spec = importlib.util.spec_from_file_location("article_text", path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m.PARTS, m.T


def flow(parts, T, S):
    out = {}
    for c, P in parts.items():
        a = [("p", x) for x in P["intro"]]
        for d in P["divs"]:
            ks = sorted((k for k in S if S[k]["division"] == d), key=lambda k: S[k]["place"]); a += [("img", d)]
            for k in ks:
                why, paras, cel, wish = T[k]
                a += [("h2", f"{S[k]['name']}: {S[k]['record']}"), ("why", (S[k]["overall"], why)), ("img", k)] + [("p", x) for x in paras] + [("gift", ("Celebrate", cel)), ("gift", ("Christmas wish", wish))]
        out[c] = a + [("hr", "")] + [("p", x) for x in P["close"]]
    return out


def tag(k, x, src, alt):
    e = lambda v: re.sub(r"\b\d+-\d+\b", r'<span style="white-space:nowrap">\g<0></span>', html.escape(v, quote=False))   # a record never breaks across lines
    if k == "img": return f'<img src="{src(x)}" alt="{html.escape(alt(x))}">'
    if k == "hr": return "<hr>"
    if k == "gift": return f"<p><strong><em>{x[0]}: {e(x[1])}</em></strong></p>"   # Eric, Dec 25: the whole line bold italic
    if k == "why": return f"<p><strong>Grade: {x[0]}.</strong> {e(x[1])}</p>"
    return f"<{k}>{e(x)}</{k}>"


def build(path):
    parts, T = load(path); S = json.loads((H / "season.json").read_text()); arts = flow(parts, T, S); img = H / "img"; shutil.rmtree(img, ignore_errors=True); img.mkdir(); name, stats = {}, {}
    alt = lambda k: f"{S[k]['name']} season scorecard: grades, leaders, lineups and scoring margin" if k in S else f"A Christmas tree with the five {k} Division teams in order of the standings, each with its record and season grade"
    for c, a in arts.items():
        for i, k in enumerate([x for t, x in a if t == "img"], 1): name[k] = f"{c.lower()}-{i:02d}-{k.lower()}.{'png' if k in S else 'jpg'}"; small(H / f"score_{k}.png", img / name[k])
        stats[c] = (sum(t == "img" for t, _ in a), len(re.findall(r"\S+", " ".join(x if isinstance(x, str) else " ".join(x) for t, x in a if t != "img"))))
    uri = lambda k: f'data:image/{"png" if k in S else "jpeg"};base64,{base64.b64encode((img / name[k]).read_bytes()).decode()}'
    body = "".join(f'<article id="{c.lower()}"><h1>{html.escape(P["title"])}</h1><p style="color:var(--mute)">{html.escape(P["sub"])}</p>' + "\n".join(tag(*x, uri, alt) for x in arts[c]) + "</article>" for c, P in parts.items())
    (H / "page.html").write_text(HEAD.format(t="NBA Christmas wishes, East and West", s="Two basketball articles, East and West, with a season grade, a scorecard, something to celebrate and one wish for all 30 NBA teams.",
        c=ROOT_CSS + NAV_CSS + "article>img{width:100%;margin:22px 0;border-radius:6px}article+article{border-top:3px solid var(--ink);margin-top:64px;padding-top:28px}") + '<nav><a href="#east">East</a><a href="#west">West</a></nav>' + body + "</main></body></html>\n")
    z = H / "packets"; shutil.rmtree(z, ignore_errors=True); z.mkdir(); files = []
    for j, (c, P) in enumerate(parts.items(), 1):
        cur, n, pieces = [], 0, []; web = "\n".join(tag(*x, uri, alt) for x in arts[c])
        for t, x in arts[c] + [("img", None)]:
            if t != "img": cur.append(tag(t, x, uri, alt)); continue
            if cur: n += 1; pieces.append(f'<div class="lab">Text {n}</div><button data-t="t{n}">Copy text {n}</button><div class="txt" id="t{n}">{"".join(cur)}</div>'); cur = []
            if x: pieces.append(f'<div class="lab">Picture {name[x]}</div>{tag("img", x, lambda k: "images/" + name[k], alt)}')
        page = (HEAD.format(t=f"Part {j}: the {c}", s="Posting kit", c=ROOT_CSS + NAV_CSS + KIT_CSS) + f'<h1>Part {j}: the {c}</h1><div class="steps"><b>How to post it, on a computer</b><ol><li>Start a new post at substack.com and copy the title and subtitle into their fields.</li><li>Press Copy the whole article, click in the body of the post and paste.</li>'
                '<li>Give the pictures a minute, then scroll down and check that they are all there.</li><li>If a picture is missing, drag it in from the images folder. They are numbered in order.</li><li>Once both parts are posted, link the line about the other article at the top to it.</li></ol></div>'
                f'<section><div class="lab">Title</div><button data-t="ti">Copy title</button><div class="txt" id="ti">{html.escape(P["title"])}</div><div class="lab">Subtitle</div><button data-t="su">Copy subtitle</button><div class="txt" id="su">{html.escape(P["sub"])}</div>'
                f'<div class="lab">The whole article, with {stats[c][0]} pictures</div><button data-t="all">Copy the whole article</button><template id="all">{web}</template><details><summary>Pictures didn\'t come through? Post it in pieces</summary>{"".join(pieces)}</details></section></main>' + JS + "</body></html>\n")
        f = z / f"{j}-nba-{c.lower()}.zip"; files.append(f)
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as q:
            q.writestr(f"{j}-nba-{c.lower()}/open-me.html", page)
            for k in [x for t, x in arts[c] if t == "img"]: q.write(img / name[k], f"{j}-nba-{c.lower()}/images/{name[k]}")
    md = "\n\n".join(f"# {P['title']}\n{P['sub']}\n\n" + "\n\n".join({"img": lambda x: f"[IMAGE {name[x]}]", "h2": lambda x: f"## {x}", "p": lambda x: x, "why": lambda x: f"**Grade: {x[0]}.** {x[1]}", "gift": lambda x: f"***{x[0]}: {x[1]}***", "hr": lambda x: "---"}[t](x) for t, x in arts[c]) for c, P in parts.items())
    (H / "article.md").write_text(md + "\n"); return stats, files


if __name__ == "__main__":
    stats, files = build(sys.argv[1]); print("pictures, words:", stats, [f"{f.name} {f.stat().st_size // 1024} KB" for f in files])
