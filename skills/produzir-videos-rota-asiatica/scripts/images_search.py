#!/usr/bin/env python3
"""Busca IMAGENS no Pexels (fotos) e no Wikimedia Commons.

Lógica original do projeto broll do usuário:
https://github.com/Saimonsanbr/broll - electron/images.js

Regras de licença (do broll, verificadas em 2026-12-05):
- Pexels: licença livre, attributionRequired=false. NUNCA gera crédito.
- Wikimedia Commons: allowlist CC0 / domínio público / CC BY / CC BY-SA / FAL.
  NC, ND, fair use, "all rights reserved" ou licença desconhecida = descarta.
  CC0 e domínio público NÃO precisam de crédito.
  CC BY, CC BY-SA e FAL precisam, com texto "{artista} · Wikimedia Commons · {licença}".
- Pixabay: NÃO usar nesta skill. Exige chave de API e o usuário excluiu
  (2026-12-05). Não há busca Pixabay aqui.

Uso:
    python3 images_search.py "Tokyo night" --source pexels
    python3 images_search.py "Tokyo night" --source commons
    python3 images_search.py "Tokyo night" --source all
    python3 images_search.py "Tokyo night" --source commons --download commons-81420139 --out ./foto.jpg

O script só lista candidatos com miniatura, tamanho, licença e crédito.
Baixar só acontece com --download e um id explícito. Mostre a miniatura
ao usuário para aprovar ANTES de baixar.
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request

PEXELS_WEB_ID = "4faffa81915014bbd90c420f22898950"
PEXELS_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36"
COMMONS_UA = "broll/0.2 (https://github.com/Saimonsanbr/broll)"

MIN_SIDE = 480


def fits_size(w, h):
    if not w or not h:
        return False
    return min(w, h) >= MIN_SIDE and min(w, h) <= 12000 and max(w, h) <= 12000


def target_width(w, h):
    s = min(1, 4000 / min(w, h), 6000 / max(w, h))
    return max(480, round(w * s))


def clean_html(s):
    return html.unescape(re.sub(r"<[^>]*>", "", str(s or ""))).strip()


# ---- Pexels fotos: endpoint web interno (sem chave) ----
def search_pexels_photos(query, page=1, per_page=8):
    url = "https://www.pexels.com/api/v3/search/photos?" + urllib.parse.urlencode(
        {"query": query, "page": page, "per_page": per_page, "seo_tags": "true"})
    req = urllib.request.Request(url, headers={
        "accept": "application/json",
        "pexels-client-id": PEXELS_WEB_ID,
        "x-client-type": "react",
        "referer": f"https://www.pexels.com/search/photos/{urllib.parse.quote(query)}/",
        "user-agent": PEXELS_UA,
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status in (429, 403):
            raise SystemExit(f"Bloqueio temporário HTTP {resp.status}. Espere 90s e tente de novo.")
        return json.load(resp)


def normalize_pexels_photo(v):
    a = v.get("attributes", {}) or {}
    w, h = a.get("width"), a.get("height")
    if not fits_size(w, h):
        return None
    img = a.get("image", {}) or {}
    dl = None
    if img.get("large") and "images.pexels.com" in img["large"]:
        u = urllib.parse.urlparse(img["large"])
        qs = urllib.parse.parse_qs(u.query)
        qs["w"] = [str(target_width(w, h))]
        dl = urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(qs, doseq=True)))
    dl = dl or img.get("download_link") or img.get("large") or img.get("medium")
    if not dl:
        return None
    user = a.get("user", {}) or {}
    author = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x) \
        or user.get("username") or "Pexels"
    return {
        "id": f"pexels-img-{a.get('id')}", "kind": "image", "source": "pexels",
        "width": w, "height": h,
        "thumb": img.get("medium") or img.get("small"),
        "previewUrl": img.get("large") or img.get("medium"),
        "downloadUrl": dl, "author": author,
        "pageUrl": f"https://www.pexels.com/photo/{a.get('id')}/",
        "license": "Pexels", "attributionRequired": False, "credit": None,
    }


# ---- Wikimedia Commons ----
def parse_commons_license(ext):
    short = clean_html((ext.get("LicenseShortName") or {}).get("value"))
    lic_id = clean_html((ext.get("License") or {}).get("value"))
    url = clean_html((ext.get("LicenseUrl") or {}).get("value"))
    attr_req = clean_html((ext.get("AttributionRequired") or {}).get("value")) == "true"
    hay = f"{short} {lic_id}"
    if re.search(r"non[\s-]?commercial|\bNC\b|no[\s-]?deriv|\bND\b|fair.use|all.rights.reserved", hay, re.I):
        return None
    if re.search(r"cc-?0|public.domain|\bpd\b|pd-old|pd-us|pd-self", hay, re.I):
        m = {"attribution": False, "shareAlike": False}
    elif re.search(r"cc[-\s]?by[-\s]?sa|by-sa", hay, re.I):
        m = {"attribution": True, "shareAlike": True}
    elif re.search(r"cc[-\s]?by\b", hay, re.I):
        m = {"attribution": True, "shareAlike": False}
    elif re.search(r"free.art|art.libre|\bFAL\b", hay, re.I):
        m = {"attribution": True, "shareAlike": True}
    else:
        return None
    if attr_req:
        m["attribution"] = True
    return {"shortName": short or licId or "Commons", "url": url, **m}


def commons_artist(ext):
    a = clean_html((ext.get("Artist") or {}).get("value"))
    if a and not a.lower().startswith("unknown"):
        return a[:120]
    c = clean_html((ext.get("Credit") or {}).get("value"))
    if c and c.lower() != "own work":
        return c[:120]
    return "Wikimedia Commons"


def search_commons_images(query, per_page=8, offset=0):
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": "6",
        "gsrlimit": str(per_page), "gsroffset": str(offset),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": "640",
    })
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + params,
                                 headers={"User-Agent": COMMONS_UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def normalize_commons_hit(pageid, title, ii):
    if not re.search(r"\.(jpe?g|png|webp)$", title or "", re.I):
        return None
    w, h = ii.get("width"), ii.get("height")
    if not fits_size(w, h):
        return None
    ext = ii.get("extmetadata", {}) or {}
    lic = parse_commons_license(ext)
    if not lic:
        return None
    artist = commons_artist(ext)
    return {
        "id": f"commons-{pageid}", "kind": "image", "source": "wikimedia",
        "width": w, "height": h,
        "thumb": ii.get("thumburl"), "previewUrl": ii.get("thumburl"),
        "downloadUrl": None, "fileTitle": title,
        "downloadWidth": min(2560, target_width(w, h)),
        "author": artist, "pageUrl": ii.get("descriptionurl"),
        "license": lic["shortName"], "licenseUrl": lic.get("url"),
        "attributionRequired": lic["attribution"], "shareAlike": lic["shareAlike"],
        "credit": f"{artist} · Wikimedia Commons · {lic['shortName']}" if lic["attribution"] else None,
    }


def get_commons_file_url(file_title, width):
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": file_title,
        "prop": "imageinfo", "iiprop": "url|size", "iiurlwidth": str(width or 2560),
    })
    req = urllib.request.Request("https://commons.wikimedia.org/w/api.php?" + params,
                                 headers={"User-Agent": COMMONS_UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    pages = ((data.get("query") or {}).get("pages") or {})
    first = next(iter(pages.values()), {}) if pages else {}
    ii = (first.get("imageinfo") or [{}])[0]
    return ii.get("thumburl") or ii.get("url")


def download(url, out, user_agent):
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(req, timeout=60) as resp, open(out, "wb") as f:
        while True:
            chunk = resp.read(1024 * 64)
            if not chunk:
                break
            f.write(chunk)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--source", choices=["pexels", "commons", "all"], default="all")
    ap.add_argument("--per-page", type=int, default=8)
    ap.add_argument("--download", help="id da imagem para baixar (pexels-img-<id> ou commons-<pageid>)")
    ap.add_argument("--out", default="foto.jpg")
    args = ap.parse_args()

    items = []
    if args.source in ("pexels", "all"):
        try:
            data = search_pexels_photos(args.query, per_page=args.per_page)
            for v in data.get("data", []):
                it = normalize_pexels_photo(v)
                if it:
                    items.append(it)
        except SystemExit as e:
            print(e, file=sys.stderr)
            sys.exit(1)
    if args.source in ("commons", "all"):
        data = search_commons_images(args.query, per_page=args.per_page)
        pages = (data.get("query") or {}).get("pages") or {}
        for pageid, p in pages.items():
            ii = (p.get("imageinfo") or [None])[0]
            if not ii or not ii.get("thumburl"):
                continue
            it = normalize_commons_hit(pageid, p.get("title"), ii)
            if it:
                items.append(it)

    print(f"Encontradas: {len(items)}")
    chosen = None
    for it in items:
        print(f"\nID {it['id']} | {it['source']} | {it['width']}x{it['height']}")
        print(f"  thumb: {it['thumb']}")
        print(f"  autor: {it['author']} | licença: {it['license']} | crédito obrigatório: {it['attributionRequired']}")
        if it.get("credit"):
            print(f"  crédito: {it['credit']}")
        print(f"  página: {it['pageUrl']}")
        if args.download and it["id"] == args.download:
            chosen = it
    if args.download:
        if not chosen:
            print(f"ID {args.download} não encontrado.", file=sys.stderr)
            sys.exit(1)
        url = chosen["downloadUrl"]
        if chosen["source"] == "wikimedia":
            # Commons: re-buscar a fonte LIMPA em alta, nunca a versão já creditada.
            url = get_commons_file_url(chosen["fileTitle"], chosen["downloadWidth"])
        if not url:
            print("Sem URL de download.", file=sys.stderr)
            sys.exit(1)
        print(f"\nBaixando {url} para {args.out} ...")
        time.sleep(0.7)
        # urlretrieve não envia User-Agent e o Commons/Pexels devolve 403;
        # o broll baixa sempre com UA descritivo.
        download(url, args.out,
                 COMMONS_UA if chosen["source"] == "wikimedia" else PEXELS_UA)
        if chosen.get("credit"):
            with open(args.out.rsplit(".", 1)[0] + ".license.txt", "w", encoding="utf-8") as f:
                f.write(f"arquivo original: {chosen.get('fileTitle') or chosen['id']}\n"
                        f"autor: {chosen['author']}\n"
                        f"página: {chosen['pageUrl']}\n"
                        f"licença: {chosen['license']}\n"
                        f"url da licença: {chosen.get('licenseUrl') or ''}\n"
                        f"share-alike: {'sim' if chosen.get('shareAlike') else 'não'}\n"
                        f"crédito aplicado no vídeo: {chosen['credit']}\n")
        print("Pronto.")


if __name__ == "__main__":
    main()
