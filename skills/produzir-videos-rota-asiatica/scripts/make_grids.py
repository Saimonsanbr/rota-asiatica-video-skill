#!/usr/bin/env python3
"""Monta os grids de escolha por cena: 1 PNG por cena.

Layout: texto falado à esquerda, 3 a 5 thumbs à direita, numeradas 1..5.
Cada thumb leva, no canto superior esquerdo, um ícone que diz se é
VÍDEO, IMAGEM ou YOUTUBE, para o usuário diferenciar na hora de escolher.
Imagem vira vídeo de 5s antes da montagem (ver scripts/img2vid.py).
YouTube: trecho de no máximo 7s, baixado em 480p (ver references/youtube.md).

Uso:
    python3 make_grids.py --config cenas.json --thumbs ./thumbs --out ./grids

Formato do JSON (cenas.json):
    {"scenes": [
      {"n": 2,
       "time": "3,52s - 6,36s  (2,84s)",
       "text": "Desde as ruas cheias à noite de pessoas,",
       "candidates": [
         {"id": "35600425", "dur": "7s", "title": "Chengdu Bustling Streets",
          "kind": "video", "thumb": "s2_1.jpg",
          "page": "https://www.pexels.com/video/35600425/"},
         {"id": "pexels-img-123", "dur": "foto", "title": "Rua à noite",
          "kind": "image", "thumb": "s2_2.jpg",
          "page": "https://www.pexels.com/photo/123/"}
       ]}
    ]}

O campo "thumb" é o nome do arquivo dentro de --thumbs.
"kind" é "video", "image" ou "youtube". "dur" é a duração do vídeo ("7s") ou
"foto" para imagem (a imagem vira vídeo de 5s depois). Para "youtube",
"dur" é o trecho escolhido, ex. "1m12s-1m19s (7s)", e "page" é a URL do
vídeo com o timestamp.
"""
import argparse
import json
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]
FONTB_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]


def _pick_font(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def font(size, bold=False):
    path = _pick_font(FONTB_CANDIDATES if bold else FONT_CANDIDATES)
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


LEFT_W = 640
THUMB_W, THUMB_H = 540, 304
H = 860


def draw_kind_badge(d, x, y, kind):
    """Ícone pequeno no canto superior esquerdo da thumb.

    Vídeo: retângulo escuro + triângulo de play + texto VÍDEO.
    Imagem: retângulo escuro + moldura com círculo e montanha + IMAGEM.
    Bing: retângulo azul + moldura com círculo e montanha + BING IMG.
    YouTube: retângulo vermelho + triângulo de play + texto YOUTUBE.
    Desenhado com formas, não com emoji, para não depender de fonte.
    """
    label = {"video": "VÍDEO", "image": "IMAGEM", "bing": "BING IMG", "youtube": "YOUTUBE"}.get(kind, "VÍDEO")
    bw = {"video": 170, "image": 190, "bing": 215, "youtube": 210}.get(kind, 170)
    bh = 44
    fill = {"youtube": (200, 0, 0), "bing": (0, 102, 204)}.get(kind, (0, 0, 0))
    d.rectangle([x, y, x + bw, y + bh], fill=fill)
    d.rectangle([x, y, x + bw, y + bh], outline=(255, 255, 255), width=2)
    if kind == "youtube":
        d.polygon([(x + 12, y + 10), (x + 12, y + 34), (x + 32, y + 22)], fill=(255, 255, 255))
        d.text((x + 42, y + 9), label, font=font(22, True), fill=(255, 255, 255))
        return
    if kind == "video":
        # triângulo de play
        d.polygon([(x + 12, y + 10), (x + 12, y + 34), (x + 32, y + 22)], fill=(255, 255, 255))
        d.text((x + 42, y + 9), label, font=font(22, True), fill=(255, 255, 255))
    else:
        # moldura de foto: retângulo + sol + montanha
        d.rectangle([x + 10, y + 11, x + 34, y + 33], outline=(255, 255, 255), width=2)
        d.ellipse([x + 14, y + 14, x + 19, y + 19], fill=(255, 255, 255))
        d.polygon([(x + 10, y + 33), (x + 18, y + 23), (x + 24, y + 29), (x + 29, y + 24), (x + 34, y + 33)], fill=(255, 255, 255))
        d.text((x + 44, y + 9), label, font=font(22, True), fill=(255, 255, 255))


def make_grid(sc, thumbs_dir, out_dir):
    cands = sc["candidates"]
    n = len(cands)
    W = LEFT_W + 30 + n * (THUMB_W + 20)
    img = Image.new("RGB", (W, H), (18, 18, 20))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, LEFT_W, H], fill=(28, 28, 32))
    x = 36
    y = 36
    d.text((x, y), f"CENA {sc['n']}", font=font(44, True), fill=(255, 255, 255))
    y += 70
    d.text((x, y), sc["time"], font=font(30, True), fill=(255, 200, 80))
    y += 60
    for line in textwrap.wrap(sc["text"], width=28):
        d.text((x, y), line, font=font(32), fill=(235, 235, 235))
        y += 46
    y += 30
    d.text((x, y), f"Escolha 1 a {n}.", font=font(28), fill=(160, 160, 170))
    y += 50
    for line in ["Todos Pexels / Commons,",
                 "horizontal, sem crédito",
                 "no Pexels. Rosto vai ser",
                 "censurado por você depois."]:
        d.text((x, y), line, font=font(24), fill=(160, 160, 170))
        y += 36
    for i, c in enumerate(cands):
        tx = LEFT_W + 30 + i * (THUMB_W + 20)
        ty = 90
        d.rectangle([tx, 20, tx + 70, 80], fill=(255, 200, 80))
        d.text((tx + 22, 26), str(i + 1), font=font(40, True), fill=(0, 0, 0))
        header = f"ID {c['id']}  ·  {c['dur']}"
        if len(header) > 32:
            header = header[:29] + "…"
        d.text((tx + 90, 28), header, font=font(26, True), fill=(255, 255, 255))
        path = os.path.join(thumbs_dir, c["thumb"])
        th = Image.open(path).convert("RGB")
        th = th.resize((THUMB_W, THUMB_H))
        img.paste(th, (tx, ty))
        draw_kind_badge(d, tx, ty, c.get("kind", "video"))
        ty2 = ty + THUMB_H + 16
        for line in textwrap.wrap(c.get("title", ""), width=32):
            d.text((tx, ty2), line, font=font(24), fill=(220, 220, 220))
            ty2 += 32
        d.text((tx, ty2 + 8), c.get("page", ""), font=font(22), fill=(140, 180, 255))
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"cena_{int(sc['n']):02d}.png")
    img.save(out)
    print(out, img.size)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, help="JSON com as cenas e candidatos")
    ap.add_argument("--thumbs", required=True, help="pasta com as thumbs .jpg")
    ap.add_argument("--out", required=True, help="pasta de saída dos grids PNG")
    args = ap.parse_args()
    with open(args.config, encoding="utf-8") as f:
        data = json.load(f)
    for sc in data["scenes"]:
        make_grid(sc, args.thumbs, args.out)
    print("OK")


if __name__ == "__main__":
    main()
