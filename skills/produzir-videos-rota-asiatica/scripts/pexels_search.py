#!/usr/bin/env python3
"""Busca vídeos no Pexels pelo endpoint web sem chave oficial.

Lógica original do projeto broll do usuário:
https://github.com/Saimonsanbr/broll - electron/main.js, searchPexelsWeb

Uso:
    python3 pexels_search.py "Tokyo night city" --per-page 8
    python3 pexels_search.py "Tokyo night city" --per-page 8 --download 18662635 --out ./stock.mp4

O script só lista candidatos com miniatura, duração e link.
Baixar só acontece com --download e um id explícito.
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request

PEXELS_WEB_ID = "4faffa81915014bbd90c420f22898950"
PEXELS_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36"
BASE = "https://www.pexels.com/api/v3/search/videos"


def search(query, page=1, per_page=8):
    params = urllib.parse.urlencode({
        "query": query,
        "page": page,
        "per_page": per_page,
        "seo_tags": "true",
    })
    url = f"{BASE}?{params}"
    req = urllib.request.Request(url, headers={
        "accept": "application/json",
        "pexels-client-id": PEXELS_WEB_ID,
        "x-client-type": "react",
        "referer": f"https://www.pexels.com/search/videos/{urllib.parse.quote(query)}/",
        "user-agent": PEXELS_UA,
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status in (429, 403):
            raise SystemExit(f"Bloqueio temporário HTTP {resp.status}. Espere 90s e tente de novo.")
        return json.load(resp)


def pick_file(video_files, max_h=1080, min_h=360):
    mp4s = [f for f in (video_files or [])
            if "mp4" in (f.get("file_type") or "")
            and f.get("width") and f.get("height") and f.get("link")]
    if not mp4s:
        return None
    def q(f):
        return min(f["width"], f["height"])
    within = sorted([f for f in mp4s if min_h <= q(f) <= max_h], key=q, reverse=True)
    if within:
        return within[0]
    above = sorted([f for f in mp4s if q(f) > max_h], key=q)
    if above:
        return above[0]
    return sorted(mp4s, key=q, reverse=True)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--per-page", type=int, default=8)
    ap.add_argument("--download", help="id do vídeo para baixar")
    ap.add_argument("--out", default="stock.mp4")
    args = ap.parse_args()

    data = search(args.query, args.page, args.per_page)
    items = data.get("data", [])
    print(f"Encontrados: {len(items)}")
    chosen = None
    for v in items:
        a = v.get("attributes", {}) or {}
        vid = a.get("id")
        video = a.get("video", {}) or {}
        thumb = (video.get("thumbnail") or {}).get("medium") or (video.get("thumbnail") or {}).get("small")
        files = video.get("video_files", []) or []
        best = pick_file(files)
        horiz = [f for f in files if f.get("width", 0) > f.get("height", 0)]
        print(f"\nID {vid} | {a.get('duration')}s | {a.get('title')}")
        print(f"  thumb: {thumb}")
        print(f"  page: https://www.pexels.com/video/{vid}/")
        if best:
            print(f"  melhor arquivo: {best['width']}x{best['height']} {best['link']}")
        if horiz:
            print(f"  horizontais: {[(f['width'], f['height']) for f in horiz[:3]]}")
        if args.download and str(vid) == str(args.download):
            chosen = best
    if args.download:
        if not chosen:
            print(f"ID {args.download} não encontrado ou sem arquivo mp4.", file=sys.stderr)
            sys.exit(1)
        print(f"\nBaixando {chosen['link']} para {args.out} ...")
        time.sleep(0.7)
        # urlretrieve sem headers leva 403 no videos.pexels.com.
        # Baixa com o mesmo User-Agent e referer da busca.
        req = urllib.request.Request(chosen["link"], headers={
            "user-agent": PEXELS_UA,
            "referer": "https://www.pexels.com/",
        })
        with urllib.request.urlopen(req, timeout=120) as resp, open(args.out, "wb") as out:
            out.write(resp.read())
        print("Pronto.")


if __name__ == "__main__":
    main()
