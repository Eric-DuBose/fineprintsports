// /api/live/nhl/score?date=2026-12-29, /api/live/nhl/game?id=2026020628, /api/live/nhl/ice?id=2026020628&side=H (site/lib/live.js)
import { relay } from "../../../../lib/live.js";

export const onRequestGet = (context) => relay(context);
