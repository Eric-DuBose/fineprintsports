// Every address under /beta/ goes through this first (site/lib/beta.js).
import { beta } from "../../lib/beta.js";

export const onRequest = (context) => beta(context);
