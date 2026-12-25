"""One zip per article for posting from a computer: open the page, press the buttons, paste into Substack.

    python3 nhl/holiday/packets.py          # after page.py -> out/holiday/packets/
"""
import pathlib, re, shutil, zipfile

H = pathlib.Path(__file__).resolve().parents[2] / "out/holiday"
DIVS = ["Atlantic", "Metropolitan", "Central", "Pacific"]


def build():
    out = H / "packets"; shutil.rmtree(out, ignore_errors=True); out.mkdir(); src = (H / "kit-one.html").read_text(); files = []
    for i, d in enumerate(DIVS, 1):
        page = src
        for o in DIVS:
            if o != d: page = re.sub(rf'<section id="{o.lower()}">.*?</section>', "", page, flags=re.S)
        page = re.sub(r"<nav>.*?</nav>", "", page, flags=re.S).replace("NHL Christmas article paste kit", f"Part {i}: {d} Division")
        assert page.count("<section") == 1
        z = out / f"{i}-{d.lower()}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
            f.writestr(f"{i}-{d.lower()}/open-me.html", page)
            for p in sorted((H / "kit").glob(f"{d.lower()}-*")): f.write(p, f"{i}-{d.lower()}/images/{p.name}")
        files.append(z)
    return files


if __name__ == "__main__":
    for z in build(): print(z.name, z.stat().st_size // 1024, "KB")
