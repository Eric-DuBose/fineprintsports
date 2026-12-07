// After `npm run build`: every internal link and image in dist/ must point at a real file.
import fs from "node:fs";
import path from "node:path";
const DIST = path.resolve("dist");
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
const pages = walk(DIST).filter((f) => f.endsWith(".html"));
const bad = [];
for (const page of pages) {
  const html = fs.readFileSync(page, "utf8");
  for (const [, url] of html.matchAll(/(?:href|src)="(\/[^"#?]*)"/g)) {
    const target = path.join(DIST, decodeURIComponent(url));
    const ok = fs.existsSync(target) && (fs.statSync(target).isFile() || fs.existsSync(path.join(target, "index.html")));
    if (!ok) bad.push(`${path.relative(DIST, page)} -> ${url}`);
  }
}
if (bad.length) { console.error(`${bad.length} broken links:\n` + [...new Set(bad)].join("\n")); process.exit(1); }
console.log(`links ok: ${pages.length} pages checked`);
