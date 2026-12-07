"""Export The Fine Print lens marks from brand.py as SVG files for the website.
Run from the repo root or anywhere:  python3 site/scripts/brand_svgs.py
The site and the graphics share one source of truth (brand.py), so re-run this after any logo change."""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import brand  # noqa: E402

OUT = ROOT / "site" / "public" / "brand"
OUT.mkdir(parents=True, exist_ok=True)
for sport in ("lens", "hockey", "football", "basketball", "baseball", "soccer", "golf", "tennis"):
    body = brand.shape(sport)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-62 -52 124 104">{body}</svg>\n'
    (OUT / f"{sport}.svg").write_text(svg)
# Favicon: the plain lens, square viewBox.
(ROOT / "site" / "public" / "favicon.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-52 -52 104 104">{brand.shape("lens")}</svg>\n')
print("wrote", sorted(p.name for p in OUT.iterdir()))
