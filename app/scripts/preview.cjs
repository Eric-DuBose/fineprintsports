// Turns `npm run export:web` into a folder that works from any address: relative paths, flat asset names. Output: dist-preview/
const fs = require("fs"), path = require("path");
const root = path.resolve(__dirname, ".."), src = path.join(root, "dist"), out = path.join(root, "dist-preview");
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(path.join(out, "files"), { recursive: true });
const js = walk(path.join(src, "_expo")).filter((f) => f.endsWith(".js"));
if (js.length !== 1) throw new Error(`expected one bundle, found ${js.length}`);
let code = fs.readFileSync(js[0], "utf8"), n = 0;
for (const f of walk(path.join(src, "assets"))) {
  const from = "/" + path.relative(src, f).split(path.sep).join("/"), to = "files/" + path.basename(f);
  if (!code.includes(from)) continue;
  code = code.split(from).join("./" + to); fs.copyFileSync(f, path.join(out, to)); n++;
}
if (code.includes('"/assets/')) throw new Error("an asset path was missed");
fs.writeFileSync(path.join(out, "app.js"), code);
fs.writeFileSync(path.join(out, "index.html"), `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>The Fine Print app</title><meta name="claude:search" content="Private preview of The Fine Print phone app for hockey, football and basketball. Replay finished games on a clock you drag, see win chance, shots and drives, play back the standings, simulate the NHL season draft a nightly fantasy lineup, build your own prediction model and make picks. Cream paper look with team colors and tabs along the bottom, like a sports scores app."><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>html,body{height:100%;margin:0;background:#F4EFE6}body{overflow:hidden}#root{display:flex;height:100%;flex:1}:focus-visible{outline:3px solid #1E7BFF;outline-offset:2px}</style></head>
<body><noscript>This preview needs JavaScript.</noscript><div id="root"></div><script src="./app.js" defer></script></body></html>
`);
console.log(`dist-preview: app.js ${(code.length / 1e6).toFixed(1)} MB, ${n} files`);
