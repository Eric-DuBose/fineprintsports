// Walks a finished site build the way a visitor on a phone would, at the public address, and lists what looks wrong: script errors,
// missing files, calls to the live relay, broken text, sideways scroll. Usage: node site/scripts/visit.cjs <dist folder> [folder for screenshots and page text]
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path");
const D = path.resolve(process.argv[2] || "site/dist"), OUT = process.argv[3], HOST = "http://www.fineprintsports.com", PORT = 8123;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".webmanifest": "application/manifest+json", ".woff2": "font/woff2" };
const BROKEN = /.{0,30}(\bNaN\b|\bundefined\b|\[object|\bInfinity\b|Invalid Date|Loading|[Cc]ouldn.t load|Sample data|Follow this game live).{0,40}/g;
const names = (d) => { try { return fs.readdirSync(path.join(D, "data", d)).map((f) => f.replace(".json", "")); } catch { return []; } };
const some = (a, n) => a.filter((_, i) => i % Math.max(1, Math.ceil(a.length / n)) === 0);      // spread over the season, not just the first n

const server = http.createServer((q, r) => {
  let p = path.join(D, decodeURIComponent(q.url.split("?")[0])); if (p.endsWith("/")) p += "index.html";
  if (!p.startsWith(D) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TYPES[path.extname(p)] || "application/octet-stream" }); fs.createReadStream(p).pipe(r);
});

const all = [];
(function walk(d) { for (const f of fs.readdirSync(d)) { const p = path.join(d, f); if (/^(data|brand|logos|app|_astro|beta)$/.test(f)) continue;      // beta is shut on a public address
  if (fs.statSync(p).isDirectory()) walk(p); else if (f === "index.html") all.push(p.slice(D.length, -10)); } })(D);
const pages = all.filter((u) => !/^\/(g|methods)\//.test(u) || u === "/methods/").concat(some(all.filter((u) => u.startsWith("/g/")), 8));
for (const s of ["nhl", "nfl", "nba"]) {
  for (const x of some(names(`${s}/games`), 30)) pages.push(`/${s}/games/?id=${x}`);
  for (const x of some(names(`${s}/previews`), 12)) pages.push(`/${s}/previews/?id=${x}`);
  for (const x of names(`${s}/teams`)) pages.push(`/${s}/teams/?t=${x}`);
}
for (const x of some(names("nhl/players"), 25)) pages.push(`/nhl/players/?id=${x}`);
for (const u of (process.env.ALSO || "").split(/\s+/)) if (u.startsWith("/") && !pages.includes(u)) pages.push(u);      // pages the sample skips

(async () => {
  await new Promise((ok) => server.listen(PORT, ok));
  const browser = await chromium.launch({ args: [`--host-resolver-rules=MAP www.fineprintsports.com 127.0.0.1:${PORT}`] });
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } }), bad = []; let i = 0;
  if (OUT) fs.mkdirSync(OUT, { recursive: true });
  await Promise.all([...Array(6)].map(async () => {
    while (i < pages.length) {
      const u = pages[i++], page = await ctx.newPage(), e = [];
      page.on("pageerror", (x) => e.push(`script error: ${x.message}`));
      page.on("response", (r) => r.status() >= 400 && e.push(`${r.status()} ${r.url()}`));
      page.on("request", (r) => /\/api\/live|nhle\.com/.test(r.url()) && e.push(`live call: ${r.url()}`));
      try {
        await page.goto(HOST + u, { waitUntil: "networkidle", timeout: 30000 });
        const { text, wide } = await page.evaluate(() => ({ text: document.body.innerText, wide: document.documentElement.scrollWidth }));
        if (!u.includes("/models/")) for (const m of text.match(BROKEN) || []) e.push(`text: ${m}`);      // the model papers may discuss NaN
        if (wide > 392) e.push(`scrolls sideways: ${wide}px`);
        if (text.length < 700) e.push(`nearly empty: ${text.length} characters`);
        if (OUT) {
          const f = path.join(OUT, u.replace(/[^\w-]+/g, "_").replace(/^_|_$/g, "") || "home");
          fs.writeFileSync(`${f}.txt`, `${u}\n\n${text}`);
          if (!u.includes("/models/")) await page.screenshot({ path: `${f}.jpg`, type: "jpeg", quality: 60, fullPage: true });
        }
      } catch (x) { e.push(`did not open: ${x.message.slice(0, 90)}`); }
      if (e.length) bad.push(`${u}\n   ${[...new Set(e)].slice(0, 5).join("\n   ")}`);
      await page.close();
    }
  }));
  await browser.close(); server.close();
  console.log(`${pages.length} pages opened, ${bad.length} flagged`); if (bad.length) console.log(bad.sort().join("\n"));
  process.exit(bad.length ? 1 : 0);
})();
