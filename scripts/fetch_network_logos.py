"""One-off: download TV network logos (for "where to watch" on previews) into assets/logos/networks/.

Run from GitHub Actions (the sandbox cannot reach this host). Each network lists candidate Wikimedia Commons
file names; the first that downloads wins. Missing ones are reported, not fatal. Nothing reads this folder yet."""
import pathlib, sys, urllib.parse, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets/logos/networks"
NETS = {
    "CBS": ["CBS logo (2020).svg", "CBS logo.svg", "CBS Eyemark.svg"],
    "FOX": ["FOX wordmark.svg", "Fox Broadcasting Company logo (2019).svg", "Fox Sports Logo.svg"],
    "NBC": ["NBC logo.svg", "NBC Peacock 1986.svg", "NBC logo (2022).svg"],
    "ESPN": ["ESPN wordmark.svg", "ESPN logo.svg"],
    "ABC": ["ABC-2021-LOGO.svg", "American Broadcasting Company Logo.svg", "ABC (2013) Dark Grey.svg"],
    "PRIME": ["Amazon Prime Video logo.svg", "Prime Video.svg", "Amazon Prime Video logo (2022).svg"],
    "NETFLIX": ["Netflix 2015 logo.svg", "Netflix logo.svg"],
    "NFLN": ["NFL Network logo.svg", "NFL Network.svg"],
}
ROOT.mkdir(parents=True, exist_ok=True)
missing = []
for net, names in NETS.items():
    for name in names:
        url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(name.replace(" ", "_"))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "logo-fetch/1.0 (one-off GitHub Actions job)"})
            data = urllib.request.urlopen(req, timeout=30).read()
            if b"<svg" not in data[:4000]: raise ValueError("not an SVG")
            (ROOT / f"{net}.svg").write_bytes(data); print(f"{net}: {name}"); break
        except Exception as e:
            print(f"{net}: {name} failed ({e})")
    else:
        missing.append(net)
print("missing:", ", ".join(missing) or "none")
sys.exit(1 if "CBS" in missing else 0)
