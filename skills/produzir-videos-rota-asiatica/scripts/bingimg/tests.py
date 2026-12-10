#!/usr/bin/env python3
"""Offline tests for bingimg. No network needed.

    python3 tests.py            # fast checks
    python3 tests.py --live     # also talks to Bing (needs internet)
"""

import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bingimg import (  # noqa: E402
    ImageError,
    _aspect_ok,
    _encode_url,
    _header_safe,
    _next_index,
    _slug,
    inspect_image,
)

FAILS = 0


def check(label, got, want):
    global FAILS
    ok = got == want
    if not ok:
        FAILS += 1
    print(("PASS " if ok else "FAIL ") + label + ("" if ok else f"  got={got!r} want={want!r}"))


def expect_error(label, blob, reason):
    global FAILS
    try:
        inspect_image(blob)
    except ImageError as exc:
        check(label, exc.reason, reason)
    else:
        FAILS += 1
        print("FAIL " + label + "  (accepted)")


# --- synthetic images -------------------------------------------------------

def png(w, h):
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + struct.pack(">II", w, h) + b"\x00" * 20


def gif(w, h):
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\x00" * 20


def bmp(w, h):
    return b"BM" + b"\x00" * 16 + struct.pack("<ii", w, h) + b"\x00" * 10


def webp_vp8x(w, h):
    return (b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8X" + b"\x0a\x00\x00\x00" + b"\x00" * 4
            + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little") + b"\x00" * 10)


def webp_vp8l(w, h):
    vals = (w - 1) | ((h - 1) << 14)
    return b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8L" + b"\x2f\x00\x00\x00" + b"\x2f" + vals.to_bytes(4, "little") + b"\x00" * 10


def webp_vp8(w, h):
    return (b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8 " + b"\x00\x00\x00\x00"
            + b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", w, h) + b"\x00" * 10)


def jpeg(w, h, orientation=None):
    sof = (b"\xff\xc0" + struct.pack(">H", 17) + b"\x08" + struct.pack(">HH", h, w)
           + b"\x03" + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01")
    app = b""
    if orientation:
        tiff = (b"II\x2a\x00" + struct.pack("<I", 8) + struct.pack("<H", 1)
                + struct.pack("<HHI", 0x0112, 3, 1) + struct.pack("<H", orientation)
                + b"\x00\x00" + b"\x00\x00\x00\x00")
        payload = b"Exif\x00\x00" + tiff
        app = b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload
    return b"\xff\xd8" + app + sof + b"\xff\xd9"


def main():
    # formats / dimensions
    for label, blob, want in [
        ("png 640x480", png(640, 480), ("png", 640, 480)),
        ("gif 40x30", gif(40, 30), ("gif", 40, 30)),
        ("bmp 100x50", bmp(100, 50), ("bmp", 100, 50)),
        ("webp VP8X 3000x4500", webp_vp8x(3000, 4500), ("webp", 3000, 4500)),
        ("webp VP8L 800x600", webp_vp8l(800, 600), ("webp", 800, 600)),
        ("webp VP8 1280x720", webp_vp8(1280, 720), ("webp", 1280, 720)),
        ("jpeg 1920x1080", jpeg(1920, 1080), ("jpeg", 1920, 1080)),
        ("jpeg exif-6 rotated", jpeg(4000, 3000, 6), ("jpeg", 3000, 4000)),
        ("jpeg exif-8 rotated", jpeg(4000, 3000, 8), ("jpeg", 3000, 4000)),
        ("jpeg exif-1 as-is", jpeg(4000, 3000, 1), ("jpeg", 4000, 3000)),
    ]:
        info = inspect_image(blob)
        check(label, (info["format"], info["width"], info["height"]), want)

    expect_error("reject html", b"<html>nope</html>" * 10, "not_an_image")
    expect_error("reject avif", b"\x00\x00\x00 ftypavif\x00\x00\x00\x00" + b"\x00" * 40, "unsupported_format")
    expect_error("reject tiny", b"\xff\xd8", "not_an_image")

    # aspect filter
    for spec, w, h, want in [
        ("16:9", 1920, 1080, True), ("16:9", 1080, 1920, False),
        ("9:16", 1080, 1920, True), ("9:16", 1920, 1080, False),
        ("square", 1000, 1000, True), ("square", 1600, 900, False),
        ("landscape", 1600, 900, True), ("portrait", 900, 1600, True),
        ("", 1, 1, True),
    ]:
        check(f"aspect {spec or 'any'} {w}x{h}", _aspect_ok(w, h, spec, 0.15), want)

    # text helpers
    check("slug traversal", _slug("../../etc/passwd"), "etcpasswd")
    check("slug symbols", _slug('a/b\\c:d*e?f"g<h>i|j'), "abcdefghij")
    check("slug empty", _slug("  ..  "), "images")
    check("slug unicode", _slug("Café com leite"), "Café-com-leite")

    # url / header encoding (the "☕" crash)
    check("encode unicode path",
          _encode_url("https://x.com/a☕b.jpg"), "https://x.com/a%E2%98%95b.jpg")
    check("encode keeps percent",
          _encode_url("https://x.com/100%25.jpg"), "https://x.com/100%25.jpg")
    check("encode space",
          _encode_url("https://x.com/a b.jpg"), "https://x.com/a%20b.jpg")
    check("header safe", _header_safe("https://x.com/☕page"), "https://x.com/%E2%98%95page")

    # numbering never reuses a slot
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "img_001.jpg").write_bytes(b"x")
        (d / "img_002.webp").write_bytes(b"x")
        (d / "other_009.jpg").write_bytes(b"x")
        check("next index", _next_index(d, "img"), 3)

    if "--live" in sys.argv:
        from bingimg import search_images, download_images

        hits = search_images("red apple", limit=3)
        check("live search returns hits", len(hits) == 3, True)
        check("live hit has url", all(h["url"].startswith("http") for h in hits), True)

        with tempfile.TemporaryDirectory() as tmp:
            res = download_images("red apple", outdir=tmp, limit=2, verbose=False)
            check("live download", res["downloaded"], 2)
            for img in res["images"]:
                check(f"live file exists {Path(img['path']).name}", Path(img["path"]).is_file(), True)
                check(f"live file non-empty {Path(img['path']).name}", Path(img["path"]).stat().st_size > 2000, True)

    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
