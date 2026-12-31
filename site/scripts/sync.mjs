// Turns what the desks commit under graphics/ into the website's feed.
//
//   graphics/standings/nhl_321_<date>.png      NHL morning 3-2-1 standings
//   graphics/tonight/tonight_<date>.png        NHL tonight preview
//   graphics/captions/<date>.json              NHL caption text + alt text
//   graphics/nfl/<date>/<game_id>.json + .png  NFL game recaps (caption, alt, status)
//   graphics/posted/<date>-<kind>.json         proof a graphic went out (X / Bluesky links)
//   graphics/posted/nfl-<game_id>.json
//
// Publishing rule: the site shows a graphic only once it has been posted (a graphics/posted/ marker
// exists). NHL graphics from before posting was tracked (LEGACY_BEFORE) were all posted by hand and
// count as published. Drafts never reach the public site. For a local preview, PREVIEW_DRAFTS=1
// includes drafts with a "Draft" badge.
//
// Output: src/data/feed.json (the index every page reads) and public/g/ (web-sized images + originals).
// Both are generated and git-ignored. Images are only re-encoded when the source PNG is newer.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const SITE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ROOT = path.resolve(SITE, "..");
const G = path.join(ROOT, "graphics");
const OUT_IMG = path.join(SITE, "public", "g");
const OUT_FEED = path.join(SITE, "src", "data", "feed.json");
const LEGACY_BEFORE = "2026-12-03";
const PREVIEW_DRAFTS = process.env.PREVIEW_DRAFTS === "1";

const readJson = (p) => {
  try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return null; }
};
const ls = (d) => (fs.existsSync(d) ? fs.readdirSync(d) : []);

// Caption text -> readable summary: drop the "Today's Fine Print" line and hashtag lines.
function clean(text = "") {
  return text
    .split(/\n+/)
    .map((l) => l.trim())
    .filter((l) => l && !/^today'?s fine print/i.test(l) && !/^(#\S+\s*)+$/.test(l))
    .join("\n\n");
}

const prettyDate = (d) =>
  new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

const items = [];

// ---- NHL ---------------------------------------------------------------
const nhlKinds = [
  { kind: "standings", dir: "standings", re: /^nhl_321_(\d{4}-\d{2}-\d{2})\.png$/, title: (d) => `3-2-1 standings, ${prettyDate(d)}`, label: "Morning standings" },
  { kind: "tonight", dir: "tonight", re: /^tonight_(\d{4}-\d{2}-\d{2})\.png$/, title: (d) => `Tonight in the NHL, ${prettyDate(d)}`, label: "Tonight preview" },
];
for (const k of nhlKinds) {
  for (const f of ls(path.join(G, k.dir))) {
    const m = f.match(k.re);
    if (!m) continue;
    const date = m[1];
    const cap = readJson(path.join(G, "captions", `${date}.json`))?.[k.kind];
    const posted = readJson(path.join(G, "posted", `${date}-${k.kind}.json`));
    const published = Boolean(posted) || date < LEGACY_BEFORE;
    items.push({
      id: `nhl-${k.kind}-${date}`,
      sport: "nhl",
      kind: k.kind,
      label: k.label,
      date,
      title: k.title(date),
      summary: clean(cap?.text),
      alt: cap?.alt || `The Fine Print NHL ${k.label.toLowerCase()} graphic for ${prettyDate(date)}.`,
      source: path.join(G, k.dir, f),
      links: { x: posted?.x || null, bluesky: posted?.bluesky || null },
      status: published ? "published" : "draft",
    });
  }
}

// ---- NFL ---------------------------------------------------------------
for (const date of ls(path.join(G, "nfl")).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d))) {
  const dir = path.join(G, "nfl", date);
  for (const f of ls(dir).filter((f) => f.endsWith(".json"))) {
    const cap = readJson(path.join(dir, f));
    if (!cap?.png || !fs.existsSync(path.join(dir, cap.png))) continue;
    const gameId = cap.game_id || f.replace(/\.json$/, "");
    const posted = readJson(path.join(G, "posted", `nfl-${gameId}.json`));
    const lines = clean(cap.text).split("\n\n");
    const week = gameId.split("_")[1];
    items.push({
      id: `nfl-${gameId.toLowerCase().replace(/_/g, "-")}`,
      sport: "nfl",
      kind: "recap",
      label: week ? `Week ${Number(week)} recap` : "Game recap",
      date,
      title: lines[0] || cap.png.replace(/\.png$/, ""),
      summary: lines.slice(1).join("\n\n"),
      alt: cap.alt || `The Fine Print NFL recap: ${lines[0]}`,
      source: path.join(dir, cap.png),
      links: { x: posted?.x || null, bluesky: posted?.bluesky || null },
      status: posted || cap.status === "posted" ? "published" : "draft",
    });
  }
}

// ---- Headlines ---------------------------------------------------------
// The caption's opening sentence is written as the hook, so it leads on the site too (NFL already
// leads with the score). `body` is the rest of the caption, so nothing repeats.
for (const it of items) {
  // "NHL standings through Dec 29" and "NHL tonight: 5 games, ..." label the graphic; they aren't part of the first sentence.
  const said = it.sport === "nfl" ? it.summary : it.summary.replace(/^[^\n.!?]{1,70}\n\n(?=\S)/, (l) => (/^N(HL|BA) (standings|tonight|today)/.test(l) ? "" : l));
  const [first, ...rest] = said.split(/(?<!\b(?:St|Mt|Jr|Sr|vs|No|Dr|[A-Z])\.)(?<=[.!?])\s+(?=[A-Z0-9"“])/);
  if (it.sport !== "nfl" && first && first.length <= 140) {
    it.headline = first;
    it.body = rest.join(" ").replace(/\s*\n\n\s*/g, "\n\n").trim();
  } else {
    it.headline = it.title;
    it.body = it.summary;
  }
}

// ---- Images ------------------------------------------------------------
const visible = items.filter((i) => i.status === "published" || PREVIEW_DRAFTS);
fs.mkdirSync(OUT_IMG, { recursive: true });
const fresh = (out, src) => fs.existsSync(out) && fs.statSync(out).mtimeMs >= fs.statSync(src).mtimeMs;

const keep = new Set();
await Promise.all(
  visible.map(async (it) => {
    const base = path.join(OUT_IMG, it.id);
    const outs = { full: `${base}.png`, web: `${base}.webp`, thumb: `${base}-thumb.webp` };
    for (const o of Object.values(outs)) keep.add(path.basename(o));
    if (!fresh(outs.full, it.source)) fs.copyFileSync(it.source, outs.full);
    if (!fresh(outs.web, it.source)) await sharp(it.source).resize({ width: 1200 }).webp({ quality: 84 }).toFile(outs.web);
    if (!fresh(outs.thumb, it.source)) await sharp(it.source).resize({ width: 560 }).webp({ quality: 78 }).toFile(outs.thumb);
    const meta = await sharp(outs.web).metadata();
    it.image = { full: `/g/${it.id}.png`, web: `/g/${it.id}.webp`, thumb: `/g/${it.id}-thumb.webp`, width: meta.width, height: meta.height };
    delete it.source;
  }),
);
// Remove images for anything no longer visible (e.g. a draft after a preview run).
for (const f of ls(OUT_IMG)) if (!keep.has(f)) fs.rmSync(path.join(OUT_IMG, f));

visible.sort((a, b) => (a.date === b.date ? a.id.localeCompare(b.id) : b.date.localeCompare(a.date)));
fs.mkdirSync(path.dirname(OUT_FEED), { recursive: true });
fs.writeFileSync(OUT_FEED, JSON.stringify({ generated: new Date().toISOString(), previewDrafts: PREVIEW_DRAFTS, items: visible }, null, 1));
const drafts = visible.filter((i) => i.status === "draft").length;
console.log(`feed: ${visible.length} graphics (${drafts} drafts shown), ${items.length - visible.length} held back as unposted drafts`);
