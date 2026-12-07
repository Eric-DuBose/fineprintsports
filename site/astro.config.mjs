// @ts-check
import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";

// Static site. Every page is pre-rendered from the repo at build time, so any host that serves files
// works (Cloudflare Pages, Netlify, GitHub Pages). Nothing is deployed yet: see site/README.md.
export default defineConfig({
  site: "https://fineprintsports.com",
  trailingSlash: "always",
  integrations: [sitemap()],
  build: { format: "directory" },
});
