#!/usr/bin/env python3
"""
bingimg — search and download images from Bing.

Single file, zero dependencies (Python 3.8+ stdlib only).
Built to be driven by an AI agent: every command can emit JSON on stdout
(human-readable logs go to stderr), paths returned are absolute.

Usage
-----
    python bingimg.py search  "golden retriever" --limit 20
    python bingimg.py download "golden retriever" --limit 8 --outdir images
    python bingimg.py download "sunset" "mountains" --limit 5 --aspect 16:9 --json

Python API
----------
    from bingimg import search_images, download_images

    for hit in search_images("sunset", limit=10):
        print(hit["url"], hit["title"])

    result = download_images(
        "sunset", outdir="images", limit=5,
        min_width=1280, min_height=720, aspect="16:9",
    )
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

__version__ = "1.0.0"
__all__ = ["search_images", "download_images", "ImageError"]

SEARCH_URL = "https://www.bing.com/images/async"

# A modern, realistic UA. Bing returns an empty page for old/odd UAs.
USER_AGENT = os.environ.get(
    "BINGIMG_UA",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
)

PAGE_SIZE = 35
MAX_PAGES = 20
DEFAULT_MAX_BYTES = 20 * 1024 * 1024
DEFAULT_MIN_BYTES = 2048

IMAGE_TYPES = {
    "photo": "+filterui:photo-photo",
    "clipart": "+filterui:photo-clipart",
    "line": "+filterui:photo-linedrawing",
    "transparent": "+filterui:photo-transparent",
    "gif": "+filterui:photo-animatedgif",
}

IMAGE_SIZES = {
    "small": "+filterui:imagesize-small",
    "medium": "+filterui:imagesize-medium",
    "large": "+filterui:imagesize-large",
}

ASPECT_BUCKETS = {
    "wide": "+filterui:aspect-wide",
    "tall": "+filterui:aspect-tall",
    "square": "+filterui:aspect-square",
}

_PRIVATE_HOST_RE = re.compile(
    r"^(localhost|127\.|10\.|192\.168\.|169\.254\.|0\.)"
    r"|^172\.(1[6-9]|2\d|3[01])\."
    r"|^\[?::1\]?$",
    re.IGNORECASE,
)


class ImageError(Exception):
    """Raised when a candidate image cannot be used."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(detail or reason)
        self.reason = reason
        self.detail = detail


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

def _build_opener() -> urllib.request.OpenerDirector:
    """Opener that refuses to follow redirects to non-HTTP schemes."""

    class _SafeRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            scheme = urllib.parse.urlsplit(newurl).scheme.lower()
            if scheme not in ("http", "https"):
                raise urllib.error.HTTPError(
                    newurl, code, f"refused redirect to {scheme}://", headers, fp
                )
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return urllib.request.build_opener(_SafeRedirect)


_OPENER = _build_opener()


def _header_safe(value: str) -> str:
    """HTTP headers must be ASCII/latin-1; percent-encode anything else."""
    return urllib.parse.quote(value, safe=":/?#[]@!$&'()*+,;=%~-._ ")


def _request_headers(extra: dict | None = None) -> dict:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "identity",
        "Connection": "keep-alive",
    }
    if extra:
        headers.update(extra)
    return {k: _header_safe(v) for k, v in headers.items()}


def _is_public_url(url: str) -> bool:
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    return not _PRIVATE_HOST_RE.search(parts.hostname)


# --------------------------------------------------------------------------
# Search
# --------------------------------------------------------------------------

_M_ATTR_RE = re.compile(r'\bm="(\{[^"]*?\})"')


def _parse_page(page_html: str) -> list[dict]:
    """Extract image candidates from one Bing async result page."""
    hits: list[dict] = []
    for raw in _M_ATTR_RE.findall(page_html):
        try:
            meta = json.loads(html.unescape(raw))
        except (ValueError, TypeError):
            continue

        url = (meta.get("murl") or "").strip()
        if not url:
            continue
        # Bing thumbnails are not the original asset; skip them.
        if "bing.net/th" in url or "bing.com/th" in url:
            continue

        hits.append(
            {
                "url": url,
                "title": html.unescape(meta.get("t") or ""),
                "source": html.unescape(meta.get("purl") or ""),
                "md5": meta.get("md5") or "",
            }
        )
    return hits


def _iter_hits(
    query: str,
    *,
    adult: str,
    image_type: str,
    size: str,
    aspect: str,
    timeout: int,
    max_pages: int,
    seen: set[str],
    verbose: bool = False,
):
    """Yield Bing result pages (lists of new, de-duplicated candidates)."""
    qft = "".join(
        {
            "image_type": IMAGE_TYPES.get(image_type, ""),
            "size": IMAGE_SIZES.get(size, ""),
            "aspect": ASPECT_BUCKETS.get(aspect, ""),
        }.values()
    )

    first = 1
    for page in range(max_pages):
        params = urllib.parse.urlencode(
            {"q": query, "first": first, "count": PAGE_SIZE, "adlt": adult, "qft": qft}
        )
        req = urllib.request.Request(
            f"{SEARCH_URL}?{params}",
            headers=_request_headers({"Referer": "https://www.bing.com/images/search"}),
        )
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError) as exc:
            raise ImageError("search_failed", f"Bing request failed: {exc}") from exc

        page_hits = _parse_page(body)
        if verbose:
            print(f"[search] page {page + 1}: {len(page_hits)} candidates", file=sys.stderr)
        if not page_hits:
            return

        fresh: list[dict] = []
        for hit in page_hits:
            key = hit["md5"] or hit["url"]
            if key in seen:
                continue
            seen.add(key)
            fresh.append(hit)

        if not fresh:
            return
        yield fresh
        first += PAGE_SIZE


def search_images(
    query: str,
    limit: int = 20,
    *,
    adult: str = "off",
    image_type: str = "",
    size: str = "",
    aspect: str = "",
    timeout: int = 15,
    max_pages: int = MAX_PAGES,
    verbose: bool = False,
) -> list[dict]:
    """Search Bing Images and return up to `limit` candidates (no download).

    Each hit: {"url", "title", "source", "md5"}.
    """
    if limit <= 0:
        return []

    seen: set[str] = set()
    results: list[dict] = []
    try:
        for page in _iter_hits(
            query,
            adult=adult,
            image_type=image_type,
            size=size,
            aspect=aspect,
            timeout=timeout,
            max_pages=max_pages,
            seen=seen,
            verbose=verbose,
        ):
            results.extend(page)
            if len(results) >= limit:
                return results[:limit]
    except ImageError:
        if results:
            return results
        raise

    return results


# --------------------------------------------------------------------------
# Image inspection (format, size, EXIF orientation)
# --------------------------------------------------------------------------

def _jpeg_orientation(data: bytes) -> int:
    """Read EXIF orientation (1-8) from a JPEG, else 1."""
    i = 2
    n = len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if marker == 0xDA:  # start of scan
            return 1
        seg_len = int.from_bytes(data[i + 2 : i + 4], "big")
        if marker == 0xE1 and data[i + 4 : i + 10] == b"Exif\x00\x00":
            return _tiff_orientation(data[i + 10 : i + 10 + seg_len])
        i += 2 + seg_len
    return 1


def _tiff_orientation(tiff: bytes) -> int:
    if len(tiff) < 8:
        return 1
    if tiff[:2] == b"II":
        end = "little"
    elif tiff[:2] == b"MM":
        end = "big"
    else:
        return 1
    try:
        ifd = int.from_bytes(tiff[4:8], end)
        count = int.from_bytes(tiff[ifd : ifd + 2], end)
        for k in range(count):
            e = ifd + 2 + k * 12
            tag = int.from_bytes(tiff[e : e + 2], end)
            if tag == 0x0112:
                val = int.from_bytes(tiff[e + 8 : e + 10], end)
                return val if 1 <= val <= 8 else 1
    except (IndexError, ValueError):
        pass
    return 1


def inspect_image(data: bytes) -> dict:
    """Detect format, pixel size and orientation from raw bytes.

    Returns {"format", "width", "height"} where format is one of
    jpeg/png/gif/webp/bmp, or raises ImageError("not_an_image").
    Width/height are already corrected for EXIF rotation.
    """
    if len(data) < 16:
        raise ImageError("not_an_image", "too few bytes")

    if data[:2] == b"\xff\xd8":
        i, n = 2, len(data)
        while i + 9 < n:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if marker == 0xDA:
                break
            seg_len = int.from_bytes(data[i + 2 : i + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h = int.from_bytes(data[i + 5 : i + 7], "big")
                w = int.from_bytes(data[i + 7 : i + 9], "big")
                if w and h:
                    if _jpeg_orientation(data) in (5, 6, 7, 8):
                        w, h = h, w
                    return {"format": "jpeg", "width": w, "height": h}
                break
            i += 2 + seg_len
        raise ImageError("not_an_image", "JPEG without size header")

    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w = int.from_bytes(data[16:20], "big")
        h = int.from_bytes(data[20:24], "big")
        if w and h:
            return {"format": "png", "width": w, "height": h}

    if data[:6] in (b"GIF87a", b"GIF89a"):
        w = int.from_bytes(data[6:8], "little")
        h = int.from_bytes(data[8:10], "little")
        if w and h:
            return {"format": "gif", "width": w, "height": h}

    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        try:
            if chunk == b"VP8 ":
                w = int.from_bytes(data[26:28], "little") & 0x3FFF
                h = int.from_bytes(data[28:30], "little") & 0x3FFF
            elif chunk == b"VP8L":
                vals = int.from_bytes(data[21:25], "little")
                w = (vals & 0x3FFF) + 1
                h = ((vals >> 14) & 0x3FFF) + 1
            elif chunk == b"VP8X":
                w = 1 + int.from_bytes(data[24:27], "little")
                h = 1 + int.from_bytes(data[27:30], "little")
            else:
                raise ImageError("not_an_image", "unknown WebP chunk")
        except IndexError:
            raise ImageError("not_an_image", "truncated WebP") from None
        if w and h:
            return {"format": "webp", "width": w, "height": h}

    if data[:2] == b"BM":
        w = abs(int.from_bytes(data[18:22], "little", signed=True))
        h = abs(int.from_bytes(data[22:26], "little", signed=True))
        if w and h:
            return {"format": "bmp", "width": w, "height": h}

    # AVIF / HEIC: valid images, but not worth saving for video editing.
    if data[4:8] == b"ftyp" and data[8:12] in (b"avif", b"avis", b"heic", b"heix", b"mif1"):
        raise ImageError("unsupported_format", data[8:12].decode("ascii", "replace"))

    raise ImageError("not_an_image", "unrecognised image data")


_EXT = {"jpeg": "jpg", "png": "png", "gif": "gif", "webp": "webp", "bmp": "bmp"}


# --------------------------------------------------------------------------
# Download
# --------------------------------------------------------------------------

def _slug(text: str) -> str:
    text = re.sub(r"[^\w\s.-]", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s_]+", "-", text).strip("-.")
    return text[:60] or "images"


def _seed_hashes(target: Path, seen: set[str], limit: int = 2000) -> None:
    """Add hashes of images already on disk so reruns don't duplicate them."""
    count = 0
    try:
        for entry in target.iterdir():
            if count >= limit:
                return
            if not entry.is_file() or entry.suffix.lower() not in (
                ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"
            ):
                continue
            try:
                seen.add(hashlib.sha256(entry.read_bytes()).hexdigest())
                count += 1
            except OSError:
                continue
    except OSError:
        return


def _next_index(target: Path, prefix: str) -> int:
    """Highest free numeric suffix in `target` for files named prefix_NNN.ext."""
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)\.[A-Za-z0-9]+$")
    highest = 0
    try:
        for entry in target.iterdir():
            match = pattern.match(entry.name)
            if match:
                highest = max(highest, int(match.group(1)))
    except OSError:
        return 1
    return highest + 1


def _aspect_ok(width: int, height: int, spec: str, tolerance: float) -> bool:
    if not spec:
        return True
    ratio = width / height
    spec = spec.strip().lower()
    if spec == "landscape":
        return ratio > 1.0
    if spec == "portrait":
        return ratio < 1.0
    if spec == "square":
        return 0.9 <= ratio <= 1.11
    if ":" in spec:
        try:
            a, b = (float(x) for x in spec.split(":", 1))
        except ValueError:
            return True
        if not a or not b:
            return True
        target = a / b
        return abs(ratio - target) / target <= tolerance
    return True


def _encode_url(url: str) -> str:
    """Percent-encode non-ASCII (and unsafe) characters so http.client is happy."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    if not any(ord(c) > 127 for c in url) and " " not in url:
        return url
    return urllib.parse.urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            urllib.parse.quote(parts.path, safe="/:@!$&'()*+,;=%~"),
            urllib.parse.quote(parts.query, safe="=&+%:@!$'()*,;~/?"),
            urllib.parse.quote(parts.fragment, safe="=&+%:@!$'()*,;~/?"),
        )
    )


def _fetch_image(url: str, timeout: int, max_bytes: int, referer: str = "") -> bytes:
    # AVIF is deliberately NOT advertised: it is poorly supported by video
    # editors, and many servers would otherwise negotiate it over JPEG.
    headers = _request_headers(
        {
            "Accept": "image/apng,image/webp,image/png,image/*;q=0.8,*/*;q=0.5",
            "Referer": referer if _is_public_url(referer) else "https://www.bing.com/",
            "Sec-Fetch-Dest": "image",
            "Sec-Fetch-Mode": "no-cors",
            "Sec-Fetch-Site": "cross-site",
        }
    )
    req = urllib.request.Request(_encode_url(url), headers=headers)
    with _OPENER.open(req, timeout=timeout) as resp:
        declared = resp.headers.get("Content-Length")
        if declared and declared.isdigit() and int(declared) > max_bytes:
            raise ImageError("too_big", f"{int(declared)} bytes declared")
        buf = bytearray()
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) > max_bytes:
                raise ImageError("too_big", f"exceeds {max_bytes} bytes")
    return bytes(buf)


def _process(
    hit: dict,
    *,
    timeout: int,
    max_bytes: int,
    min_bytes: int,
    min_width: int,
    min_height: int,
    aspect: str,
    tolerance: float,
    seen_hashes: set[str],
    lock,
) -> dict:
    url = hit["url"]
    if not _is_public_url(url):
        raise ImageError("unsafe_url", url)

    last: ImageError | None = None
    for attempt in range(2):
        try:
            data = _fetch_image(url, timeout, max_bytes, hit.get("source", ""))
            break
        except ImageError as exc:
            last = exc
            if exc.reason == "too_big":
                raise
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = ImageError("fetch_failed", f"{type(exc).__name__}: {exc}")
        if attempt == 0:
            time.sleep(0.6)
    else:
        raise last or ImageError("fetch_failed", url)

    if len(data) < min_bytes:
        raise ImageError("too_small", f"{len(data)} bytes")

    info = inspect_image(data)
    w, h = info["width"], info["height"]
    if w < min_width or h < min_height:
        raise ImageError("low_resolution", f"{w}x{h}")
    if not _aspect_ok(w, h, aspect, tolerance):
        raise ImageError("aspect", f"{w}x{h}")

    digest = hashlib.sha256(data).hexdigest()
    with lock:
        if digest in seen_hashes:
            raise ImageError("duplicate", digest[:12])
        seen_hashes.add(digest)

    return {
        "url": url,
        "source": hit.get("source", ""),
        "title": hit.get("title", ""),
        "width": w,
        "height": h,
        "format": info["format"],
        "bytes": len(data),
        "_data": data,
    }


def download_images(
    queries,
    outdir: str = "images",
    limit: int = 10,
    *,
    adult: str = "off",
    image_type: str = "",
    size: str = "",
    bing_aspect: str = "",
    aspect: str = "",
    aspect_tolerance: float = 0.15,
    min_width: int = 0,
    min_height: int = 0,
    max_bytes: int = DEFAULT_MAX_BYTES,
    min_bytes: int = DEFAULT_MIN_BYTES,
    timeout: int = 20,
    workers: int = 6,
    flat: bool = False,
    verbose: bool = True,
) -> dict:
    """Search and download images. Returns a JSON-serialisable result dict."""
    if isinstance(queries, str):
        queries = [queries]
    queries = [q for q in queries if q and q.strip()]
    if not queries:
        raise ValueError("at least one non-empty query is required")
    if limit <= 0:
        raise ValueError("limit must be > 0")

    root = Path(outdir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    import threading

    lock = threading.Lock()
    seen_hashes: set[str] = set()
    images: list[dict] = []
    rejected: dict[str, int] = {}
    errors: list[str] = []
    per_query: dict[str, dict] = {}

    def log(msg: str) -> None:
        if verbose:
            print(msg, file=sys.stderr, flush=True)

    for query in queries:
        target = root if flat else root / _slug(query)
        target.mkdir(parents=True, exist_ok=True)
        prefix = _slug(query) if flat else "img"
        log(f"[bingimg] '{query}' -> {target}")

        got = 0
        processed = 0
        next_index = _next_index(target, prefix)
        budget = max(limit * 25, 60)  # never hammer Bing for a hopeless filter
        seen: set[str] = set()
        _seed_hashes(target, seen_hashes)

        try:
            pages = _iter_hits(
                query,
                adult=adult,
                image_type=image_type,
                size=size,
                aspect=bing_aspect,
                timeout=timeout,
                max_pages=MAX_PAGES,
                seen=seen,
                verbose=verbose,
            )

            for page in pages:
                if got >= limit or processed >= budget:
                    break

                batch_size = max(1, workers * 2)
                for start in range(0, len(page), batch_size):
                    if got >= limit or processed >= budget:
                        break
                    batch = page[start : start + batch_size]
                    with ThreadPoolExecutor(max_workers=workers) as pool:
                        futures = [
                            pool.submit(
                                _process,
                                hit,
                                timeout=timeout,
                                max_bytes=max_bytes,
                                min_bytes=min_bytes,
                                min_width=min_width,
                                min_height=min_height,
                                aspect=aspect,
                                tolerance=aspect_tolerance,
                                seen_hashes=seen_hashes,
                                lock=lock,
                            )
                            for hit in batch
                        ]
                        for fut in futures:
                            processed += 1
                            try:
                                item = fut.result()
                            except ImageError as exc:
                                key = exc.reason
                                rejected[key] = rejected.get(key, 0) + 1
                                if key in ("fetch_failed", "write_failed"):
                                    errors.append(f"{exc.detail}")
                                continue
                            except Exception as exc:  # never let a worker kill the run
                                rejected["error"] = rejected.get("error", 0) + 1
                                errors.append(f"{type(exc).__name__}: {exc}")
                                continue

                            if got >= limit:
                                continue  # batch finished, we are already full

                            ext = _EXT.get(item["format"], "jpg")
                            path = target / f"{prefix}_{next_index:03d}.{ext}"
                            while path.exists():  # never clobber anything
                                next_index += 1
                                path = target / f"{prefix}_{next_index:03d}.{ext}"

                            tmp = path.with_suffix(path.suffix + ".part")
                            try:
                                tmp.write_bytes(item.pop("_data"))
                                os.replace(tmp, path)
                            except OSError as exc:
                                tmp.unlink(missing_ok=True)
                                rejected["write_failed"] = rejected.get("write_failed", 0) + 1
                                errors.append(f"write {path}: {exc}")
                                continue

                            next_index += 1
                            got += 1
                            item["path"] = str(path)
                            item["query"] = query
                            images.append(item)
                            log(
                                f"  [{got}/{limit}] {path.name}  "
                                f"{item['width']}x{item['height']}  {item['bytes'] // 1024} KB"
                            )

        except ImageError as exc:
            errors.append(f"{query}: {exc.detail or exc.reason}")

        per_query[query] = {
            "query": query,
            "dir": str(target),
            "downloaded": got,
            "candidates_checked": processed,
        }
        if got < limit:
            log(f"[bingimg] '{query}': only {got}/{limit} usable images")

    return {
        "ok": bool(images),
        "outdir": str(root),
        "queries": per_query,
        "requested": limit,
        "downloaded": len(images),
        "images": images,
        "rejected": rejected,
        "errors": errors[:20],
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _print_search(hits: list[dict], as_json: bool) -> None:
    if as_json:
        print(json.dumps({"ok": True, "count": len(hits), "results": hits},
                         ensure_ascii=False, indent=2))
        return
    for i, hit in enumerate(hits, 1):
        print(f"{i:2d}. {hit['title'][:70]}")
        print(f"    {hit['url']}")
        if hit["source"]:
            print(f"    via {hit['source']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bingimg",
        description="Search and download images from Bing (stdlib only).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python bingimg.py search "aurora borealis" --limit 15
  python bingimg.py download "aurora borealis" --limit 6 --outdir images/aurora
  python bingimg.py download "city night" --limit 8 --aspect 16:9 --min-width 1920
  python bingimg.py download "vertical shot" --limit 5 --aspect 9:16 --json
""",
    )
    parser.add_argument("--version", action="version", version=f"bingimg {__version__}")
    sub = parser.add_subparsers(dest="command")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("queries", nargs="+", metavar="QUERY")
    common.add_argument("--limit", type=int, default=10, help="images per query (default 10)")
    common.add_argument("--json", action="store_true", help="machine-readable output on stdout")
    common.add_argument("--safe", action="store_true", help="strict adult filter")
    common.add_argument("--type", dest="image_type", choices=sorted(IMAGE_TYPES),
                        help="image kind filter")
    common.add_argument("--size", choices=sorted(IMAGE_SIZES), help="Bing size bucket")
    common.add_argument("--bing-aspect", choices=sorted(ASPECT_BUCKETS),
                        help="Bing aspect bucket (wide/tall/square)")
    common.add_argument("--timeout", type=int, default=15, help="per-request timeout (s)")
    common.add_argument("--quiet", action="store_true", help="no progress logs")

    p_search = sub.add_parser("search", parents=[common], help="list candidates only")
    p_search.set_defaults(func="search")

    p_dl = sub.add_parser("download", parents=[common], help="search and save images")
    p_dl.add_argument("--outdir", default="images", help="output root (default: images)")
    p_dl.add_argument("--min-width", type=int, default=0)
    p_dl.add_argument("--min-height", type=int, default=0)
    p_dl.add_argument("--aspect", default="",
                      help="16:9, 9:16, square, landscape, portrait")
    p_dl.add_argument("--aspect-tolerance", type=float, default=0.15,
                      help="relative tolerance for W:H (default 0.15)")
    p_dl.add_argument("--max-mb", type=float, default=DEFAULT_MAX_BYTES / 1024 / 1024,
                      help="max bytes per image in MB (default 20)")
    p_dl.add_argument("--min-kb", type=float, default=DEFAULT_MIN_BYTES / 1024,
                      help="min bytes per image in KB (default 2)")
    p_dl.add_argument("--workers", type=int, default=6, help="parallel downloads (default 6)")
    p_dl.add_argument("--flat", action="store_true", help="save all queries into outdir")
    p_dl.set_defaults(func="download")

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    verbose = not args.quiet
    adult = "strict" if args.safe else "off"

    try:
        if args.func == "search":
            hits = search_images(
                args.queries[0], limit=args.limit, adult=adult,
                image_type=args.image_type or "", size=args.size or "",
                aspect=args.bing_aspect or "", timeout=args.timeout,
                verbose=verbose,
            )
            _print_search(hits, args.json)
            return 0 if hits else 3

        result = download_images(
            args.queries,
            outdir=args.outdir,
            limit=args.limit,
            adult=adult,
            image_type=args.image_type or "",
            size=args.size or "",
            bing_aspect=args.bing_aspect or "",
            aspect=args.aspect,
            aspect_tolerance=args.aspect_tolerance,
            min_width=args.min_width,
            min_height=args.min_height,
            max_bytes=int(args.max_mb * 1024 * 1024),
            min_bytes=int(args.min_kb * 1024),
            timeout=args.timeout,
            workers=max(1, args.workers),
            flat=args.flat,
            verbose=verbose,
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"\nDownloaded {result['downloaded']} image(s) to {result['outdir']}")
            for img in result["images"]:
                print(f"  {img['path']}  ({img['width']}x{img['height']})")
            if result["rejected"]:
                print("Skipped:", ", ".join(f"{k}={v}" for k, v in sorted(result["rejected"].items())))
        return 0 if result["ok"] else 3

    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except (ImageError, ValueError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
