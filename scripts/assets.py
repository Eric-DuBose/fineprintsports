"""The asset library: docs/asset-library/register.json lists everything The Fine Print has made, each with a fixed number and one owner.

    python scripts/assets.py add G "NHL Something card" --sport NHL --owner "NHL Desk Editor" --where visual/phone/x.py
    python scripts/assets.py readme                 rewrite docs/asset-library/README.md from the register
    python scripts/assets.py page OUT.html [--links links.json] [--images dir-list.txt]     the private library page

A number is given once and never reused or changed. An asset that is finished with stays, with its state saying so.
One entry per design: a graphic redrawn every day is one asset, and its dated renders live under graphics/.
"""
import argparse, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs/asset-library/register.json"
README = ROOT / "docs/asset-library/README.md"
TYPES = {"G": "Graphics", "V": "Videos", "A": "Articles", "M": "Models", "W": "Website and app", "B": "Brand and merch",
         "D": "Documents and pages"}
NO_OWNER = "No owner yet"


def load():
    return json.loads(REGISTER.read_text())


def owners():
    """Role names from the staff table, plus the coordinator's seat and the honest blank."""
    text = (ROOT / ".claude/agents/README.md").read_text()
    names = set()
    for row in re.findall(r"^\| ([^|]+) \| [\w.\-, ]+\.md", text, re.M):
        name = re.sub(r"\s*\(.*?\)", "", row).strip()
        names.add(name)
    if "MLB / MLS Desk Editors" in names:
        names |= {"MLB Desk Editor", "MLS Desk Editor"}
    return names | {"Chief of Staff", NO_OWNER}


def next_number(rows, kind):
    used = [int(x["no"][2:]) for x in rows if x["type"] == kind]
    return f"{kind}-{max(used, default=0) + 1:03d}"


def readme(rows):
    out = ["# Asset library", "",
           "Everything The Fine Print has made, each with a fixed number and one owner. `register.json` is the source; this file is",
           "written from it by `python scripts/assets.py readme`, so don't edit the tables by hand.", "",
           "## Rules", "",
           "- **A new asset is added in the pull request that creates it:** `python scripts/assets.py add <type> \"Name\" --owner \"Role\"`,",
           "  then `python scripts/assets.py readme`. A test fails when a new phone card or model whitepaper is missing.",
           "- **Numbers never change and are never reused.** A retired asset stays listed with its status.",
           "- **One entry per design.** Daily renders of a graphic are not new assets; they live under `graphics/`.",
           "- **One owner each**, a role from `.claude/agents/README.md`. Write `No owner yet` rather than guess.",
           "- **Locked** means Eric approved the layout. Repair defects freely; a design change needs his OK first.",
           "- This repository is public, so links to private pages stay out of it.",
           "- Types: " + ", ".join(f"`{k}` {v.lower()}" for k, v in TYPES.items()) + ".", ""]
    for kind, title in TYPES.items():
        out += [f"## {title}", "", "| No. | Name | Sport | Status | Owner | Where | Locked |", "|---|---|---|---|---|---|---|"]
        for x in rows:
            if x["type"] == kind:
                where = x.get("script", "")
                where = f"`{where}`" if where and " " not in where else where
                out.append(f"| {x['no']} | {x['name']} | {x['sport']} | {x['state']} | {x['owner']} | {where} | "
                           f"{'yes' if x.get('locked') else ''} |")
        out.append("")
    return "\n".join(out)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Fine Print asset library</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap">
<style>
:root{color-scheme:light dark;--bg:light-dark(#F4EFE6,#16130F);--ink:light-dark(#1A1612,#F4EFE6);--line:light-dark(#1A161233,#F4EFE633);--red:light-dark(#B4361B,#FF8A6B)}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 Inter,system-ui,sans-serif}
.w{max-width:1000px;margin:auto;padding:0 16px 60px}header{border-top:14px solid var(--ink);padding-top:20px}
h1{font-size:clamp(30px,5vw,46px);line-height:1.05;letter-spacing:-.03em;margin:0 0 10px}p{max-width:68ch;margin:0 0 10px}a{color:inherit}
.f{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}
input,select{font:inherit;color:inherit;background:var(--bg);border:1.5px solid var(--ink);min-height:44px;padding:8px 10px;border-radius:0}
input{flex:1 1 220px}
details{border-top:1px solid var(--line)}summary{display:grid;grid-template-columns:62px minmax(0,1fr) minmax(0,.55fr);gap:10px;padding:11px 0;cursor:pointer}
summary b{font-weight:800}small{display:block;font-size:13px;opacity:.75}.none{color:var(--red);font-weight:800}
.d{padding:0 0 16px 72px}.d img{display:block;max-width:min(360px,100%);border:1px solid var(--line);margin-top:10px}code{font-size:13px;overflow-wrap:anywhere}
@media(max-width:600px){summary{grid-template-columns:56px minmax(0,1fr)}summary span:last-child{grid-column:2;font-size:14px}.d{padding-left:0}}
</style></head><body><div class="w">
<header><h1>Asset library</h1>
<p>Everything The Fine Print has made, each with a number you can point to and one owner. A number never changes. A design gets one number, however many times it is redrawn.</p>
<p id="sum"></p>@REVIEW@</header>
<div class="f"><input id="q" type="search" placeholder="Search name or number" aria-label="Search name or number">
<select id="t" aria-label="Type"></select><select id="s" aria-label="Sport"></select><select id="o" aria-label="Owner"></select></div>
<p id="c" role="status"></p><div id="l"></div></div>
<script>
const A=@DATA@, T=@TYPES@, $=i=>document.getElementById(i), NONE="No owner yet";
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function fill(el,label,vals){el.innerHTML='<option value="">'+label+'</option>'+vals.map(v=>'<option value="'+esc(v[0])+'">'+esc(v[1])+'</option>').join('')}
const count=(k,v)=>A.filter(a=>a[k]===v).length;
fill($('t'),'All types',Object.entries(T).map(([k,v])=>[k,v+' ('+count('type',k)+')']));
fill($('s'),'All sports',[...new Set(A.map(a=>a.sport))].sort().map(v=>[v,v]));
fill($('o'),'All owners',[...new Set(A.map(a=>a.owner))].sort().map(v=>[v,v+' ('+count('owner',v)+')']));
const n=count('owner',NONE);$('sum').innerHTML=A.length+' assets. <a href="#" id="gap" class="none">'+n+' have no owner yet.</a>';
$('gap').onclick=e=>{e.preventDefault();$('o').value=NONE;$('t').value=$('s').value=$('q').value='';draw()};
function draw(){const q=$('q').value.toLowerCase();
const r=A.filter(a=>(!$('t').value||a.type===$('t').value)&&(!$('s').value||a.sport===$('s').value)&&(!$('o').value||a.owner===$('o').value)&&(a.no+' '+a.name).toLowerCase().includes(q));
$('c').textContent=r.length+' shown';
$('l').innerHTML=r.map(a=>'<details><summary><b>'+a.no+'</b><span>'+esc(a.name)+'<small>'+esc(a.sport+', '+a.state+(a.locked?', design locked':''))+'</small></span><span class="'+(a.owner===NONE?'none':'')+'">'+esc(a.owner)+'</span></summary><div class="d">'
+(a.what?'<p>'+esc(a.what)+'</p>':'')+(a.script?'<p><code>'+esc(a.script)+'</code></p>':'')+(a.url?'<p><a href="'+a.url+'" target="_blank" rel="noopener">Open the page</a></p>':'')
+(a.img?'<img loading="lazy" alt="'+esc(a.name)+'" src="'+a.img+'">':'')+'</div></details>').join('')}
for(const i of ['q','t','s','o'])$(i).oninput=draw;draw();
</script></body></html>
"""


def page(rows, links, images, review=False):
    data = []
    for x in rows:
        item = {k: x[k] for k in ("no", "name", "type", "sport", "state", "owner", "what", "script", "locked") if k in x}
        key = x.get("image", x["id"])
        # the newest approved picture wins over the older one
        for path in (f"new/{key}.jpg", f"img/{key}.jpg"):
            if path in images:
                item["img"] = path
                break
        if x["id"] in links:
            item["url"] = links[x["id"]]
        data.append(item)
    note = '<p><a href="review.html">The Dec 22 design review is here.</a></p>' if review else ""
    blob = json.dumps(data).replace("</", "<\\/")
    return PAGE.replace("@REVIEW@", note).replace("@TYPES@", json.dumps(TYPES)).replace("@DATA@", blob)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("type", choices=TYPES)
    a.add_argument("name")
    a.add_argument("--id")
    a.add_argument("--sport", default="All")
    a.add_argument("--owner", required=True)
    a.add_argument("--state", default="live")
    a.add_argument("--where", default="")
    a.add_argument("--what", default="")
    sub.add_parser("readme")
    p = sub.add_parser("page")
    p.add_argument("out")
    p.add_argument("--links")
    p.add_argument("--images")
    p.add_argument("--review", action="store_true")
    args = ap.parse_args()
    rows = load()
    if args.cmd == "add":
        if args.owner not in owners():
            sys.exit(f"Unknown owner {args.owner!r}. Use one of: {', '.join(sorted(owners()))}")
        slug = args.id or re.sub(r"[^a-z0-9]+", "-", args.name.lower()).strip("-")
        if any(x["id"] == slug for x in rows):
            sys.exit(f"{slug} is already listed")
        row = {"no": next_number(rows, args.type), "id": slug, "name": args.name, "type": args.type, "sport": args.sport,
               "state": args.state, "owner": args.owner}
        row.update({k: v for k, v in (("what", args.what), ("script", args.where)) if v})
        rows.append(row)
        REGISTER.write_text(json.dumps(rows, indent=1) + "\n")
        print(row["no"], row["name"])
    elif args.cmd == "readme":
        README.write_text(readme(rows))
    else:
        links = json.loads(pathlib.Path(args.links).read_text()) if args.links else {}
        images = set(pathlib.Path(args.images).read_text().split()) if args.images else set()
        pathlib.Path(args.out).write_text(page(rows, links, images, args.review))


if __name__ == "__main__":
    main()
