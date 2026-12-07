import rss from "@astrojs/rss";
import type { APIContext } from "astro";
import { getCollection } from "astro:content";
import { graphics } from "../data/feed";
import { sport } from "../data/sports";
import { SITE } from "../data/site";

export async function GET(context: APIContext) {
  const posts = await getCollection("posts", (p) => !p.data.draft);
  const items = [
    ...graphics
      .filter((g) => g.status === "published")
      .map((g) => ({
        title: `${sport(g.sport).name}: ${g.title}`,
        link: `/g/${g.id}/`,
        pubDate: new Date(`${g.date}T12:00:00Z`),
        description: g.summary || g.alt,
        content: `<p><img src="${new URL(g.image.web, context.site)}" alt="${g.alt.replace(/"/g, "&quot;")}"/></p>${g.summary.split("\n\n").map((p) => `<p>${p}</p>`).join("")}`,
      })),
    ...posts.map((p) => ({ title: p.data.title, link: `/posts/${p.id}/`, pubDate: p.data.date, description: p.data.dek })),
  ].sort((a, b) => +b.pubDate - +a.pubDate).slice(0, 60);
  return rss({ title: SITE.name, description: SITE.description, site: context.site!, items });
}
