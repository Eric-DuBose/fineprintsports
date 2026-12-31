// @ts-check
import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { redirects as oldMethods, remarkPapers } from "./src/data/models.mjs";

// Static site. Every page is pre-rendered from the repo at build time, so any host that serves files
// works (Cloudflare Pages, Netlify, GitHub Pages). Nothing is deployed yet: see site/README.md.
export default defineConfig({
  site: "https://www.fineprintsports.com",
  trailingSlash: "always",
  integrations: [sitemap({ filter: (page) => !page.includes("/beta/") })],
  build: { format: "directory" },
  // Models pages moved from /methods/<id>/ to /<sport>/models/<slug>/ (Dec 20). The old URLs keep working.
  redirects: Object.fromEntries(Object.entries(oldMethods).map(([id, to]) => [`/methods/${id}/`, to])),
  // Models pages carry equations: $inline$ and $$display$$ math rendered to HTML at build time (no client JS).
  // remarkPapers rewrites links inside docs/whitepapers papers to their site pages.
  markdown: { remarkPlugins: [remarkMath, remarkPapers], rehypePlugins: [rehypeKatex] },
});
