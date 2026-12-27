// The Fine Print's look on a phone. Same paper, ink, red and Lora as site/src/styles/global.css: change both together.
import { LOGO_FILES } from "./data/logos";

export const C = {
  paper: "#F4EFE6", panel: "#EBE4D6", ice: "#FBF8F2", ink: "#1A1612", mut: "#5E554B", hair: "#CFC5B5",
  red: "#B4361B", blue: "#1E7BFF", navy: "#1F3A5F", up: "#1E7B45", down: "#B4361B",
};
export const F = { r: "Lora_400Regular", m: "Lora_500Medium", s: "Lora_600SemiBold", b: "Lora_700Bold", i: "Lora_700Bold_Italic" };
export const PAD = 18;

export type Sport = "nhl" | "nfl" | "nba";
export const SPORTS: Sport[] = ["nhl", "nfl", "nba"];
export const SPORT_NAME: Record<Sport, string> = { nhl: "NHL", nfl: "NFL", nba: "NBA" };

/** One switch for team logos. A store build runs `npm run logos:none`, which empties the list, and names carry the color. */
export const LOGOS = LOGO_FILES;
export const logoOf = (s: Sport, t: string): string | undefined => LOGOS[s]?.[t];

export function mix(hex: string, a: number, bg: string = C.paper) {
  const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [x, y] = [p(hex), p(bg)];
  return "#" + x.map((v, i) => Math.round(v * a + y[i] * (1 - a)).toString(16).padStart(2, "0")).join("");
}
