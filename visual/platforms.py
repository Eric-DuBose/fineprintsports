"""How each feed shows an image on a phone. All sizes in CSS points on a 393-pt-wide phone (iPhone 15 class).

Sources (checked Dec 10 2026):
- X: single images 4:5 and 3:4 show uncropped; taller images are cut to 3:4 in the timeline (Buffer 2026 size guide).
- Instagram: feed accepts 4:5 (1080x1350) and 3:4 (1080x1440); the profile grid is 3:4 since Jan 2025 (Buffer).
- Bluesky: the app crops only images taller than 1:2 in feeds (bluesky-social/social-app AutoSizedImage.tsx,
  `const ratio = 1 / 2 // max of 1:2 ratio in feeds`). Images over ~976 KB are rejected (social/post.py BSKY_MAX).
Feed widths are measured layouts (avatar column + padding), good to a few points. Two-image layouts are approximate.
"""

PHONE_W = 393

# width: how wide the image is drawn in the feed; min_ar: narrowest width/height shown before the feed crops
PLATFORMS = {
    "x":        {"label": "X feed",          "width": 313, "min_ar": 3 / 4},
    "x_open":   {"label": "X, tapped open",  "width": 393, "min_ar": 0.0},
    "ig":       {"label": "Instagram feed",  "width": 393, "min_ar": 3 / 4},
    "ig_grid":  {"label": "Instagram grid",  "width": 130, "min_ar": 3 / 4, "force_ar": 3 / 4},
    "bsky":     {"label": "Bluesky feed",    "width": 317, "min_ar": 1 / 2},
}
# Feeds where a reader decides to stop. Legibility is judged here, unzoomed.
FEEDS = ("x", "ig", "bsky")

# Font size on the phone, in points. Apple's smallest default text style is 11 pt (Caption 2) and feed post text is
# about 15 pt. Under ~8 pt nobody reads it without pinching.
READ_OK = 11.0     # reads at arm's length
READ_MIN = 8.0     # readable if you squint; below this you must zoom

# Phone-first card: 1080x1350 PNG, authored at 540x675 CSS px at deviceScaleFactor 2.
# On X (313 pt wide) a 540-px design is shown at 0.58x, so a 20 px font lands near 11.6 pt and 16 px near 9.3 pt.
CARD = {"w": 540, "h": 675, "scale": 2, "min_font": 16, "body_font": 20}
CARD_TALL = {"w": 540, "h": 720, "scale": 2, "min_font": 16, "body_font": 20}   # 3:4, the most a feed shows uncropped


def feed_box(img_w, img_h, key):
    """(shown_w, shown_h, crop_fraction) for an image of img_w x img_h px in platform `key`."""
    p = PLATFORMS[key]
    ar = img_w / img_h
    shown_ar = p.get("force_ar") or max(ar, p["min_ar"])
    w = p["width"]
    h = w / shown_ar
    crop = 1 - (ar / shown_ar) if shown_ar > ar else 0.0      # fraction of the image height hidden
    if p.get("force_ar") and ar > shown_ar:
        crop = 1 - shown_ar / ar                                # sides cut instead
    return w, h, max(crop, 0.0)


def scale_to_phone(img_w, key):
    """Multiply an image-pixel length by this to get phone points in that feed."""
    return PLATFORMS[key]["width"] / img_w
