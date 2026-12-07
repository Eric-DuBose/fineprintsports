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

// Model whitepapers ("Methods"). One Markdown file per model in src/content/methods/; equations in $...$ / $$...$$ (KaTeX).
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

export const collections = { posts, methods };
