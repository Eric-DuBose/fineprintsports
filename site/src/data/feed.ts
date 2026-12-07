// Typed access to the generated feed (scripts/sync.mjs writes src/data/feed.json before every build).
import raw from "./feed.json";

export type Graphic = {
  id: string;
  sport: string;
  kind: string;
  label: string;
  date: string;
  title: string;
  summary: string;
  headline: string; // the hook: caption's first sentence (NHL) or the score (NFL)
  body: string; // caption after the headline
  alt: string;
  links: { x: string | null; bluesky: string | null };
  status: "published" | "draft";
  image: { full: string; web: string; thumb: string; width: number; height: number };
};

export const graphics = (raw as { items: Graphic[] }).items;
export const bySport = (slug: string) => graphics.filter((g) => g.sport === slug);
export const latestDate = graphics[0]?.date;

export const fmtDate = (d: string, opts: Intl.DateTimeFormatOptions = { weekday: "long", month: "long", day: "numeric", year: "numeric" }) =>
  new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { ...opts, timeZone: "UTC" });
export const shortDate = (d: string) => fmtDate(d, { month: "short", day: "numeric" });

export function groupByDate(list: Graphic[]) {
  const out = new Map<string, Graphic[]>();
  for (const g of list) out.set(g.date, [...(out.get(g.date) ?? []), g]);
  return [...out.entries()];
}
