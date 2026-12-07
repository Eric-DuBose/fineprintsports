// @ts-check
import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";

// Static site. Every page is pre-rendered from the repo at build time, so any host that serves files
// works (Cloudflare Pages, Netlify, GitHub Pages). Nothing is deployed yet: see site/README.md.
export default defineConfig({
  site: "https://fineprintsports.com",
  trailingSlash: "always",
  integrations: [sitemap()],
  build: { format: "directory" },
  // Methods pages carry equations: $inline$ and $$display$$ math rendered to HTML at build time (no client JS).
  markdown: { remarkPlugins: [remarkMath], rehypePlugins: [rehypeKatex] },
});
