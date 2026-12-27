// Draws the icon, Android icon, splash and favicon from the lens mark (site/public/brand/lens.svg). Run: node scripts/icons.cjs
const { chromium } = require("playwright"), path = require("path");
const mark = (s) => `<svg width="${s}" height="${s}" viewBox="-50 -50 100 100"><circle r="44" fill="#F4EFE6" stroke="#1A1612" stroke-width="9"/><clipPath id="c"><circle r="38"/></clipPath><polyline clip-path="url(#c)" points="-42,16 -26,12 -18,18 -8,4 2,8 8,-6 16,-2 22,-22 42,-26" fill="none" stroke="#1E7BFF" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage();
  for (const [f, size, m, clear] of [["icon", 1024, 0.7], ["icon-android", 1024, 0.52, 1], ["splash", 512, 0.96, 1], ["favicon", 64, 0.96, 1]]) {
    await p.setViewportSize({ width: size, height: size });
    await p.setContent(`<body style="margin:0;height:100vh;display:grid;place-items:center;background:${clear ? "transparent" : "#F4EFE6"}">${mark(size * m)}`);
    await p.screenshot({ path: path.join(__dirname, "../assets", f + ".png"), omitBackground: !!clear });
  }
  await b.close();
})();
