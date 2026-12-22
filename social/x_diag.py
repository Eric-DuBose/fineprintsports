"""X upload diagnostics: posts nothing. Signs in, shows granted scopes and account, then tries uploads of
different sizes/formats and prints what X returns. Run via Actions > "X diagnostics"."""
import io, json, os, pathlib, sys, time
import requests
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import post

cid, sec, rt = (os.environ[k] for k in ("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN"))
rt = os.environ.get("X_REFRESH_TOKEN_FRESH") or rt
r = requests.post(f"{post.X_API}/oauth2/token", auth=(cid, sec),
                  data={"grant_type": "refresh_token", "refresh_token": rt}, timeout=30)
print("token:", r.status_code)
tok = r.json()
if tok.get("refresh_token"):
    pathlib.Path(os.environ["NEW_REFRESH_FILE"]).write_text(tok["refresh_token"])
print("scopes granted:", tok.get("scope"))
h = {"Authorization": f"Bearer {tok['access_token']}"}
me = requests.get(f"{post.X_API}/users/me", headers=h, timeout=30)
print("users/me:", me.status_code, me.text[:200])

png = pathlib.Path(sys.argv[1])
im = Image.open(png).convert("RGB")
def as_bytes(img, fmt, **kw):
    b = io.BytesIO(); img.save(b, fmt, **kw); return b.getvalue()
tests = [("tiny PNG 240x300", as_bytes(im.resize((240, 300)), "PNG"), "image/png"),
         ("JPEG full size q85", as_bytes(im, "JPEG", quality=85), "image/jpeg"),
         ("PNG 1200x1500", as_bytes(im.resize((1200, 1500)), "PNG"), "image/png"),
         ("original PNG", png.read_bytes(), "image/png")]
for name, data, mime in tests[:2]:
    try:
        print(f"chunked {name}: OK, media id", post.x_upload_chunked(h, data, mime))
    except Exception as e:
        print(f"chunked {name}: FAILED {e} {getattr(getattr(e, 'response', None), 'text', '')[:200]}")
for name, data, mime in tests:
    u = requests.post(f"{post.X_API}/media/upload", headers=h, timeout=120,
                      files={"media": ("x." + mime.split("/")[1], data, mime)}, data={"media_category": "tweet_image"})
    keep = {k: v for k, v in u.headers.items() if k.lower().startswith(("x-rate", "x-transaction", "x-access"))}
    print(f"upload {name} ({len(data)//1024} KB): {u.status_code} {u.text[:200]} {keep}")
    time.sleep(3)
