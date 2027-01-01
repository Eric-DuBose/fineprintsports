"""Reading preview and paste kit for one division review, in the format of the Christmas articles (nhl/holiday/page.py).

    python3 nhl/yearreview/kit.py Metropolitan <article.md> [--host]
    --host copies the pictures to nhl/yearreview/pictures/ so the whole-article button can link to them: commit, push, then run again without it.
The words stay out of this public repo until Eric posts them.
"""
import base64, html, importlib, pathlib, re, shutil, subprocess, sys, zipfile
R0 = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R0 / "nhl/holiday"), str(R0 / "nhl/yearreview"), str(R0)]
import page as PG, scorecards as SC   # noqa: E402

d, src = sys.argv[1], pathlib.Path(sys.argv[2]); W = importlib.import_module(f"words_{d.lower()}"); L = d.lower(); O = R0 / "out/yearreview"; K = O / f"kit_{L}"; HOST = R0 / "nhl/yearreview/pictures"
shutil.rmtree(K, ignore_errors=True); K.mkdir(parents=True); esc = lambda x: html.escape(x, quote=False)
blocks = [b.strip() for b in src.read_text().split("\n\n") if b.strip()]; title, sub = blocks[0].split("\n"); title = title[2:]; flow = []; names = {}
for b in blocks[1:]:
    if b.startswith("[IMAGE] "): n = b[8:]; names[n] = f"{L}-{len(names) + 1:02d}-{n.split('_')[0].lower()}.png"; PG.small(O / f"{n}.png", K / names[n]); flow.append(("img", n))
    else: flow.append(("h3", b[4:]) if b.startswith("### ") else ("h2", b[3:]) if b.startswith("## ") else ("p", b))
alt = lambda n: f"{SC.FULL[n]} in 2026: season numbers, leaders and a short timeline" if n in SC.FULL else f"One player from each {d} team, January to April against this season" if n.startswith("players") else f"{d} Division standings for calendar 2026"
tag = lambda k, x, base="": f'<img src="{base}{names[x]}" alt="{html.escape(alt(x))}">' if k == "img" else f"<{k}>{esc(x)}</{k}>"
if "--host" in sys.argv: HOST.mkdir(exist_ok=True); [shutil.copy(K / f, HOST / f) for f in names.values()]
sha = subprocess.run(["git", "log", "-1", "--format=%H", "--", str(HOST)], cwd=R0, capture_output=True, text=True).stdout.strip()
same = all((HOST / f).exists() and (HOST / f).read_bytes() == (K / f).read_bytes() for f in names.values())
uri = lambda t: re.sub(rf'src="({L}-\d\d-[^"]+)"', lambda m: f'src="data:image/png;base64,{base64.b64encode((K / m[1]).read_bytes()).decode()}"', t)
body = "\n".join(tag(*x) for x in flow); css = PG.ROOT_CSS + PG.NAV_CSS
(O / f"preview_{L}.html").write_text(uri(PG.HEAD.format(t=html.escape(title), s=html.escape(sub), c=css + "article>img{width:100%;margin:22px 0;border-radius:6px}") + f'<article><h1>{esc(title)}</h1><p style="color:var(--mute)">{esc(sub)}</p>{body}</article></main></body></html>\n'))
cur, n, pieces = [], 0, []
for k, x in flow + [("img", None)]:
    if k != "img": cur.append(tag(k, x)); continue
    if cur: n += 1; pieces.append(f'<div class="lab">Text {n}</div><button data-t="x{n}">Copy text {n}</button><div class="txt" id="x{n}">{"".join(cur)}</div>'); cur = []
    if x: pieces.append(f'<div class="lab">Image {list(names).index(x) + 1}</div>{tag("img", x)}')
web = "\n".join(tag(k, x, f"{PG.RAW}/{sha}/nhl/yearreview/pictures/") for k, x in flow)
kit = PG.HEAD.format(t=f"{d} 2026 review paste kit", s="", c=css + PG.KIT_CSS) + (f'<h1>{d} 2026 review</h1><div class="steps"><b>How to post it, best on a computer</b><ol><li>Start a new post at substack.com and copy the title and subtitle into their fields.</li><li>Press Copy the whole article, click in the body of the post and paste.</li>'
      f'<li>Give it a minute, then scroll down and check that all {len(names)} pictures are there.</li></ol></div><section><div class="lab">Title</div><button data-t="ti">Copy title</button><div class="txt" id="ti">{esc(title)}</div><div class="lab">Subtitle</div><button data-t="su">Copy subtitle</button><div class="txt" id="su">{esc(sub)}</div>'
      f'<div class="lab">The whole article, with {len(names)} pictures</div><button data-t="all">Copy the whole article</button><template id="all">{web}</template><details><summary>Pictures didn\'t come through? Post it in pieces</summary>{"".join(pieces)}</details></section></main>') + PG.JS + "</body></html>\n"
z = O / f"{L}-2026-review.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
    f.writestr(f"{L}-2026-review/open-me.html", uri(kit)); [f.write(K / x, f"{L}-2026-review/images/{x}") for x in names.values()]
print(len(names), "pictures;", len(re.findall(r"\S+", " ".join(x for k, x in flow if k != "img"))), "words; hosted pictures match:", same, sha[:8])
