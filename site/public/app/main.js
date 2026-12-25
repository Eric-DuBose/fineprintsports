/* Entry point for the sport pages. Each Astro page renders <div id="app" data-sport data-view>; this loads the sport module and draws the view. */
import { fail } from "./core.js";

const app = document.getElementById("app");
if (app) {
  const { sport, view } = app.dataset;
  import(`./${sport}.js`)
    .then((m) => (m.views[view] ? m.views[view]() : Promise.reject(new Error(`No ${view} view for ${sport}`))))
    .then(() => {
      if (location.hash) { const t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }
    })
    .catch(fail);
}
