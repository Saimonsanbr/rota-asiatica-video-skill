#!/usr/bin/env python3
"""Imagem -> vídeo (5s, 1920x1080, sem áudio), com crédito queimado quando exigido.

Adaptação em Python/Pillow da lógica do broll do usuário
(electron/img2vid.js + electron/tools.js), verificada em 2026-12-05.

Por que Pillow e não ImageMagick aqui:
- Pillow 10.2.0 já está instalado neste ambiente; ImageMagick não está
  (não há `magick` nem `convert`).
- É tudo em Python: sem achar caminho de binário, sem escapar texto para
  o shell, sem arquivo temporário no meio para a faixa de crédito.
- O ffmpeg daqui tem drawtext, mas o crédito continua por overlay de PNG,
  igual ao broll, para o visual ficar idêntico e não depender de drawtext.

Visual do crédito (idêntico ao broll):
- Fonte Poppins-Regular (assets/fonts/Poppins-Regular.ttf do broll).
  Se não achar, usa DejaVuSans e avisa — o visual fica próximo, não igual.
- Texto branco com 80% de opacidade, numa caixa preta com 50% de
  transparência, justa no texto com respiro, centralizada no topo.
- Tamanho: small 32 / medium 38 (padrão) / large 46, a 24px do topo,
  estático o vídeo inteiro. Largura máxima: 70% de 1920.
- Respiro da caixa: horizontal = tamanho*0.7, vertical = tamanho*0.35.
- Pillow precisa quebrar a linha na mão (o magick fazia sozinho com
  `caption`); este script quebra por largura máxima.
- Crédito SÓ quando a licença exige (Wikimedia CC BY / CC BY-SA / FAL).
  Pexels nunca precisa. Sem crédito, não gera faixa nenhuma.

Vídeo gerado (igual ao broll): 1920x1080, 30 fps, 5s, sem áudio, H.264
yuv420p + faststart. Animação padrão zoom-in lento (Ken Burns); zoom usa
base 3840x2160 para não tremer. Composição single (recorte que preenche);
use --composition duo para foto vertical com fundo desfocado (o script
usa gblur + overlay centralizado, como o broll).

Regra de duração na montagem (não aqui): o vídeo da imagem tem 5s.
- Trecho menor que 5s: corte (trim) para o tempo do trecho.
- Trecho maior (ex.: 7s): DESACELERE este vídeo com setpts (é estático),
  fator = duração do trecho / 5 (7s -> setpts=1.4*PTS).
- Vídeo de stock do Pexels: NUNCA desacelere; procure outro vídeo para
  preencher o tempo que falta.

Uso:
    python3 img2vid.py foto.jpg --out cena.mp4
    python3 img2vid.py foto.jpg --credit "Basile Morin · Wikimedia Commons · CC BY-SA 4.0" --out cena.mp4
    python3 img2vid.py foto.jpg --anim static --grain --out cena.mp4
    python3 img2vid.py foto.jpg --credit "..." --author "Basile Morin" --page "https://..." --license "CC BY-SA 4.0" --out cena.mp4
"""
import argparse
import os
import subprocess
import sys
import textwrap

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow não instalado. Instale com: pip install Pillow")

VID_W, VID_H, FPS, DUR = 1920, 1080, 30, 5
CREDIT_SIZES = {"small": 32, "medium": 38, "large": 46}
FONT_CANDIDATES = [
    "assets/fonts/Poppins-Regular.ttf",
    os.path.expanduser("~/workspace/custom-skills/habilidade_inicial_produzir_videos_rota_asiatica/assets/fonts/Poppins-Regular.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def find_font(explicit=None):
    for p in ([explicit] if explicit else []) + FONT_CANDIDATES:
        if p and os.path.isfile(p) and os.path.getsize(p) > 0:
            return p
    return None


def wrap_text(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def make_credit_strip(text, out_path, pointsize="medium", font_path=None):
    """Gera o PNG da faixa de crédito no estilo exato do broll."""
    ps = CREDIT_SIZES.get(pointsize, CREDIT_SIZES["medium"])
    max_w = round(VID_W * 0.7)
    font_file = find_font(font_path)
    if not font_file:
        print("Aviso: nenhuma fonte encontrada; usando fonte bitmap do Pillow.", file=sys.stderr)
        font = ImageFont.load_default()
    else:
        if "Poppins" not in font_file:
            print(f"Aviso: Poppins não encontrada; usando {font_file} (visual próximo, não idêntico).", file=sys.stderr)
        font = ImageFont.truetype(font_file, ps)
    # Mede o texto numa imagem provisória para quebrar as linhas.
    probe = Image.new("RGBA", (max_w, ps * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(probe)
    lines = wrap_text(d, text[:220], font, max_w)
    line_h = d.textbbox((0, 0), "Ag", font=font)[3]
    text_w = max(d.textlength(line, font=font) for line in lines)
    text_h = line_h * len(lines) + int(ps * 0.2) * (len(lines) - 1)
    bx, by = round(ps * 0.7), round(ps * 0.35)
    strip = Image.new("RGBA", (int(text_w) + 2 * bx, text_h + 2 * by), (0, 0, 0, 0))
    d = ImageDraw.Draw(strip)
    # Caixa preta 50% (alpha 128) + texto branco 80% (alpha 204).
    d.rectangle([0, 0, strip.width - 1, strip.height - 1], fill=(0, 0, 0, 128))
    y = by
    for line in lines:
        d.text((bx, y), line, font=font, fill=(255, 255, 255, 204))
        y += line_h + int(ps * 0.2)
    strip.save(out_path)
    return out_path


def build_filter(anim, composition, grain, has_credit):
    is_zoom = anim in ("zoom-in", "zoom-out")
    pre = "scale=3840:2160" if is_zoom else "scale=2400:1350"
    if composition == "duo":
        bg = (f"[0:v]scale={VID_W}:{VID_H}:force_original_aspect_ratio=increase,"
              f"crop={VID_W}:{VID_H},gblur=sigma=40,eq=brightness=-0.45[bg];"
              f"[0:v]scale=1920:1080:force_original_aspect_ratio=decrease[fg];"
              f"[bg][fg]overlay=(W-w)/2:(H-h)/2,{pre}[c]")
    else:
        bg = (f"[0:v]scale={VID_W}:{VID_H}:force_original_aspect_ratio=increase,"
              f"crop={VID_W}:{VID_H},{pre}[c]")
    zframes = 60 * DUR
    frames = FPS * DUR
    if anim == "zoom-out":
        a = f"[c]zoompan=z='1.125-0.125*on/{zframes}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={zframes}:s={VID_W}x{VID_H}:fps=60[a]"
    elif anim == "pan-down":
        a = f"[c]crop={VID_W}:{VID_H}:x='(in_w-{VID_W})/2':y='(in_h-{VID_H})*n/{frames}'[a]"
    elif anim == "pan-up":
        a = f"[c]crop={VID_W}:{VID_H}:x='(in_w-{VID_W})/2':y='(in_h-{VID_H})*(1-n/{frames})'[a]"
    elif anim == "pan-right":
        a = f"[c]crop={VID_W}:{VID_H}:x='(in_w-{VID_W})*n/{frames}':y='(in_h-{VID_H})/2'[a]"
    elif anim == "pan-left":
        a = f"[c]crop={VID_W}:{VID_H}:x='(in_w-{VID_W})*(1-n/{frames})':y='(in_h-{VID_H})/2'[a]"
    elif anim == "static":
        a = f"[c]scale={VID_W}:{VID_H},fps={FPS}[a]"
    else:  # zoom-in
        a = f"[c]zoompan=z='1+0.125*on/{zframes}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={zframes}:s={VID_W}x{VID_H}:fps=60[a]"
    e = "[a]noise=alls=12:allf=t[e]" if grain else "[a]null[e]"
    if has_credit:
        v = "[e][1:v]overlay=(W-w)/2:24,scale=out_range=limited,format=yuv420p[v]"
    else:
        v = "[e]scale=out_range=limited,format=yuv420p[v]"
    return f"{bg};{a};{e};{v}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--out", default="img2vid.mp4")
    ap.add_argument("--credit", default="", help="Texto do crédito; vazio = sem crédito (Pexels)")
    ap.add_argument("--credit-size", choices=list(CREDIT_SIZES), default="medium")
    ap.add_argument("--font", default=None, help="Caminho para Poppins-Regular.ttf")
    ap.add_argument("--anim", choices=["zoom-in", "zoom-out", "pan-down", "pan-up", "pan-left", "pan-right", "static"], default="zoom-in")
    ap.add_argument("--composition", choices=["single", "duo"], default="single")
    ap.add_argument("--grain", action="store_true", help="Ruído leve tipo VHS (alls=12)")
    ap.add_argument("--author", default="")
    ap.add_argument("--page", default="")
    ap.add_argument("--license", default="")
    ap.add_argument("--license-url", default="")
    ap.add_argument("--share-alike", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(args.image):
        sys.exit(f"Imagem não encontrada: {args.image}")

    tmp_strip = None
    inputs = ["-loop", "1", "-framerate", "60" if args.anim in ("zoom-in", "zoom-out") else str(FPS),
              "-t", str(DUR), "-i", args.image]
    if args.credit:
        tmp_strip = args.out.rsplit(".", 1)[0] + "-strip.png"
        make_credit_strip(args.credit, tmp_strip, args.credit_size, args.font)
        inputs += ["-i", tmp_strip]

    fc = build_filter(args.anim, args.composition, args.grain, bool(args.credit))
    crf = "26" if args.grain else "20"
    cmd = ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc,
           "-map", "[v]", "-r", str(FPS), "-t", str(DUR),
           "-c:v", "libx264", "-preset", "medium", "-crf", crf, "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", args.out]
    r = subprocess.run(cmd)
    if tmp_strip:
        try:
            os.unlink(tmp_strip)
        except OSError:
            pass
    if r.returncode != 0:
        sys.exit(f"ffmpeg saiu com código {r.returncode}")
    if args.credit:
        sidecar = args.out.rsplit(".", 1)[0] + ".license.txt"
        with open(sidecar, "w", encoding="utf-8") as f:
            f.write("broll — vídeo gerado a partir de imagem do Wikimedia Commons\n"
                    f"autor: {args.author}\n"
                    f"página: {args.page}\n"
                    f"licença: {args.license}\n"
                    f"url da licença: {args.license_url}\n"
                    f"share-alike (obra derivada sob a mesma licença): {'sim' if args.share_alike else 'não'}\n"
                    f"crédito aplicado no vídeo: {args.credit}\n"
                    f"composição: {args.composition} · animação: {args.anim} · filtro: {'grain' if args.grain else 'none'}\n")
        print(f"Sidecar de licença: {sidecar}")
    print(f"Pronto: {args.out} ({DUR}s, {VID_W}x{VID_H}, sem áudio)")


if __name__ == "__main__":
    main()
