import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";

// Written posts and videos. Add a Markdown file to src/content/posts/ and it is on the site at the next build.
// `draft: true` keeps it off the public site (it still shows in `npm run dev`).
const posts = defineCollection({
  loader: glob({ pattern: "**/*.md", base: "./src/content/posts" }),
  schema: z.object({
    title: z.string(),
    dek: z.string(),
    date: z.coerce.date(),
    sport: z.enum(["nhl", "nfl", "nba", "mlb", "mls", "all"]).default("all"),
    author: z.string().default("The Fine Print"),
    graphic: z.string().optional(), // a feed id, e.g. nhl-standings-2026-12-07, shown as the lead image
    video: z.string().url().optional(), // YouTube or other embeddable video URL
    draft: z.boolean().default(false),
  }),
});

// Short public explanations of each model ("the short version"). Shown at the top of the model's page; the full
// technical paper follows. Which page carries which file is set in src/data/models.mjs.
const methods = defineCollection({
  loader: glob({ pattern: "**/*.md", base: "./src/content/methods" }),
  schema: z.object({
    title: z.string(),
    dek: z.string(),
    sport: z.enum(["nhl", "nfl", "nba", "mlb", "mls", "all"]).default("all"),
    version: z.string(),
    updated: z.coerce.date(),
    order: z.number().default(100),
  }),
});

// The full technical papers, read straight from docs/ so the repo keeps one copy: docs/whitepapers/*.md,
// docs/whitepapers/review/*.md and docs/models/CHANGELOG.md. They have no front matter; titles and tiers come
// from src/data/models.mjs. Links between papers are rewritten to site URLs by remarkPapers (same file).
const papers = defineCollection({
  loader: glob({ pattern: ["whitepapers/**/*.md", "models/CHANGELOG.md"], base: "../docs" }),
  schema: z.object({}).passthrough(),
});

// One overview per sport (/<sport>/models/): how the numbers fit together, notation, how we test, results at a glance.
const guides = defineCollection({
  loader: glob({ pattern: "*.md", base: "./src/content/model-guides" }),
  schema: z.object({ title: z.string(), dek: z.string(), updated: z.coerce.date() }),
});

export const collections = { posts, methods, papers, guides };
