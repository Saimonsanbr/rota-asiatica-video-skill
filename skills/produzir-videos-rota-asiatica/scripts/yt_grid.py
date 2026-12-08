#!/usr/bin/env python3
"""
yt_grid.py - extrai N frames distribuidos de um video do YouTube e monta um grid PNG.

Adaptado do script original do Saimo (Mac) para este ambiente Linux:
- Fonte: tenta Poppins-Regular (broll), depois DejaVuSans-Bold do sistema.
- yt-dlp: usa o binario do PATH, ou o venv persistente em
  ~/workspace/imagine_media/youtube/ytvenv/bin/yt-dlp (crie com
  python3 -m venv ~/workspace/imagine_media/youtube/ytvenv &&
  ~/workspace/imagine_media/youtube/ytvenv/bin/pip install yt-dlp).
  Tambem respeita a variavel de ambiente YT_DLP.

Uso:
  python3 yt_grid.py "https://youtu.be/XXXX" -n 20 --cols 5
  python3 yt_grid.py "https://youtu.be/XXXX" -n 50 --cols 5 -o out

O video NAO e mantido: baixa uma copia leve (<= 360p por padrao), extrai os
frames, monta o grid e apaga o video temporario. Para videos muito longos use
--mode sections, que baixa so fatias de ~1s em volta de cada timestamp.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

__version__ = "1.1.0"

# Fonte do rotulo: Poppins (broll) > DejaVu Bold (sistema) > padrao do Pillow.
def _pick_font() -> str | None:
    candidates = [
        "/tmp/broll2/assets/fonts/Poppins-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None

FONT = _pick_font()

def _yt_dlp_bin() -> str:
    env = os.environ.get("YT_DLP")
    if env:
        return env
    found = shutil.which("yt-dlp")
    if found:
        return found
    venv_bin = Path.home() / "workspace/imagine_media/youtube/ytvenv/bin/yt-dlp"
    if venv_bin.exists():
        return str(venv_bin)
    return "yt-dlp"


class GridError(RuntimeError):
    """Falha em um video especifico (o lote continua)."""


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def die(msg: str, code: int = 1) -> None:
    print(f"ERRO: {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def run(cmd: list[str], capture: bool = False, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, capture_output=capture, timeout=timeout, check=False)


def yt_dlp_base(args: argparse.Namespace) -> list[str]:
    cmd = [_yt_dlp_bin(), "--no-warnings", "--no-playlist"]
    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]
    if args.cookies:
        cmd += ["--cookies", args.cookies]
    return cmd


def get_info(url: str, args: argparse.Namespace) -> dict:
    cmd = yt_dlp_base(args) + ["-J", "--skip-download", url]
    log("  consultando metadados...")
    p = run(cmd, capture=True)
    if p.returncode != 0:
        tail = "\n".join((p.stderr or "").strip().splitlines()[-6:])
        raise GridError(f"yt-dlp falhou ao ler o video:\n{tail}")
    try:
        info = json.loads(p.stdout)
    except json.JSONDecodeError as e:
        raise GridError(f"nao consegui interpretar o JSON do yt-dlp: {e}")
    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        if not entries:
            raise GridError("a URL e uma playlist/vazia; passe a URL de um video.")
        info = entries[0]
    if info.get("is_live"):
        raise GridError("video e uma live; duracao nao e fixa.")
    if not info.get("duration"):
        raise GridError("nao consegui obter a duracao do video.")
    return info


def pick_format(max_height: int) -> str:
    h = max_height
    return (
        f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/"
        f"b[height<={h}][ext=mp4]/"
        f"bv*[height<={h}]+ba/"
        f"b[height<={h}]/b"
    )


def download_video(url: str, dest: Path, args: argparse.Namespace) -> Path:
    cmd = yt_dlp_base(args) + [
        "-f", pick_format(args.max_height),
        "--remux-video", "mp4",
        "--concurrent-fragments", "4",
        "--no-part",
        "-o", str(dest / "video.%(ext)s"),
        url,
    ]
    log(f"  baixando copia leve (<= {args.max_height}p)...")
    p = run(cmd, capture=True)
    if p.returncode != 0:
        tail = "\n".join((p.stderr or "").strip().splitlines()[-8:])
        raise GridError(f"yt-dlp falhou no download:\n{tail}")
    video = dest / "video.mp4"
    if not video.exists():
        candidates = sorted(dest.glob("video.*"))
        if not candidates:
            raise GridError("download terminou mas nenhum arquivo de video apareceu.")
        video = candidates[0]
    return video


def fmt_ts(seconds: float) -> str:
    s = int(round(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}h{m:02d}m{sec:02d}s"
    if m:
        return f"{m}m{sec:02d}s"
    return f"{sec}s"


def frame_times(start: float, end: float, n: int) -> list[float]:
    return [start + (end - start) * (i + 0.5) / n for i in range(n)]


def probe_size(path: Path) -> tuple[int, int]:
    p = run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "json", str(path)],
        capture=True,
    )
    try:
        st = json.loads(p.stdout)["streams"][0]
        return int(st["width"]), int(st["height"])
    except Exception:
        return 16, 9


def tile_size(vw: int, vh: int, cols: int, rows: int,
              max_w: int = 1920, max_h: int = 1920) -> tuple[int, int]:
    scale = min(max_w / cols / vw, max_h / rows / vh)
    tw = max(2, int(round(vw * scale / 2)) * 2)
    th = max(2, int(round(vh * scale / 2)) * 2)
    return tw, th


def extract_frames_sections(url: str, times: list[float], frame_dir: Path,
                            args: argparse.Namespace) -> tuple[list[Path], tuple[int, int]]:
    frames: list[Path] = []
    size = (16, 9)
    for i, t in enumerate(times):
        start = max(0.0, t - 0.4)
        end = t + 0.8
        clip = frame_dir / f"clip_{i:03d}.mp4"
        cmd = yt_dlp_base(args) + [
            "-f", pick_format(args.max_height),
            "--download-sections", f"*{start:.2f}-{end:.2f}",
            "--force-keyframes-at-cuts",
            "--no-part",
            "-o", str(clip),
            url,
        ]
        p = run(cmd, capture=True)
        if p.returncode != 0 or not clip.exists():
            log(f"  aviso: falhou secao {i + 1} @ {t:.1f}s ({p.stderr.strip()[-160:]})")
            continue
        if i == 0:
            size = probe_size(clip)
        out = frame_dir / f"frame_{i:03d}.png"
        p = run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", "0.3", "-i", str(clip), "-frames:v", "1", "-an", "-sn",
             "-vf", f"scale={size[0]}:{size[1]}:flags=lanczos", str(out)],
            capture=True,
        )
        if p.returncode != 0 or not out.exists():
            log(f"  aviso: falhou frame {i + 1} @ {t:.1f}s")
            continue
        frames.append(out)
        log(f"    frame {i + 1}/{len(times)} @ {fmt_ts(t)}")
    return frames, size


def compose_grid(frames: list[Path], labels: list[str], cols: int, rows: int,
                tw: int, th: int, out_png: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    fontSize = max(12, int(round(min(tw, th) * 0.075)))
    try:
        font = ImageFont.truetype(FONT, fontSize) if FONT else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    pad, margin = 6, 6
    canvas_w = cols * tw + (cols - 1) * pad + 2 * margin
    canvas_h = rows * th + (rows - 1) * pad + 2 * margin
    canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))

    for i in range(cols * rows):
        col, row = i % cols, i // cols
        x = margin + col * (tw + pad)
        y = margin + row * (th + pad)
        if i < len(frames):
            img = Image.open(frames[i]).convert("RGB").resize((tw, th), Image.LANCZOS)
            draw = ImageDraw.Draw(img)
            text = labels[i]
            tb = draw.textbbox((0, 0), text, font=font)
            box_w = tb[2] - tb[0] + 16
            box_h = tb[3] - tb[1] + 12
            bx, by = 8, th - box_h - 8
            draw.rounded_rectangle((bx, by, bx + box_w, by + box_h), radius=5, fill=(0, 0, 0, 170))
            draw.text((bx + 8, by + 4), text, font=font, fill=(255, 255, 255))
            canvas.paste(img, (x, y))
        else:
            ImageDraw.Draw(canvas).rectangle((x, y, x + tw - 1, y + th - 1), fill=(235, 235, 235))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, "PNG", optimize=True)


def process(url: str, args: argparse.Namespace, index: int, multi: bool) -> dict:
    n = args.frames
    cols = args.cols
    rows = args.rows or math.ceil(n / cols)
    slots = cols * rows
    if n != slots:
        log(f"  ajustando {n} frames para {slots} ({cols}x{rows})")
        n = slots

    info = get_info(url, args)
    duration = float(info["duration"])
    vid = info.get("id", "video")
    title = info.get("title", "")
    log(f"  {vid} | {fmt_ts(duration)} | {title[:70]}")

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{vid}_{n}f_{cols}x{rows}"
    if multi:
        stem = f"{index + 1:02d}_{stem}"
    out_png = out_dir / f"{stem}.png"
    out_json = out_dir / f"{stem}.json"

    if out_png.exists() and not args.overwrite:
        log(f"  ja existe {out_png.name}, pulando (use --overwrite).")
        meta: dict = {}
        if out_json.exists():
            try:
                meta = json.loads(out_json.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
        meta.setdefault("url", url)
        meta.setdefault("id", vid)
        meta.setdefault("title", title)
        meta["image"] = str(out_png)
        meta["metadata"] = str(out_json)
        meta["skipped"] = True
        return meta

    start = max(0.0, args.start)
    end = args.end if args.end and args.end > 0 else duration
    if end <= start:
        raise GridError("--end precisa ser maior que --start")
    times = frame_times(start, min(end, duration), n)

    tmp = Path(tempfile.mkdtemp(prefix="ytgrid_"))
    video = None
    try:
        if args.mode == "sections":
            log(f"  modo sections: baixando {n} fatias curtas...")
            frames, (vw, vh) = extract_frames_sections(url, times, tmp, args)
            if not frames:
                raise GridError("nenhum frame extraido.")
            labels = [f"{i + 1}/{n}  {fmt_ts(times[i])}" for i in range(len(frames))]
        else:
            video = download_video(url, tmp, args)
            log(f"  video baixado: {video.stat().st_size / 1e6:.1f} MB")
            vw, vh = probe_size(video)
            log(f"  extraindo {n} frames...")
            frames = []
            for i, t in enumerate(times):
                out = tmp / f"raw_{i:03d}.png"
                p = run(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                     "-ss", f"{t:.3f}", "-i", str(video),
                     "-frames:v", "1", "-an", "-sn", str(out)],
                    capture=True,
                )
                if p.returncode == 0 and out.exists():
                    frames.append(out)
                else:
                    log(f"  aviso: falhou frame {i + 1} @ {t:.1f}s")
            if not frames:
                raise GridError("nenhum frame extraido.")
            labels = [f"{i + 1}/{n}  {fmt_ts(times[i])}" for i in range(len(frames))]

        tw, th = tile_size(vw, vh, cols, rows)
        log(f"  montando grid {cols}x{rows} ({tw}x{th} por tile)...")
        compose_grid(frames, labels, cols, rows, tw, th, out_png)

        if args.keep_video and video:
            kept = out_dir / f"{stem}_source.mp4"
            shutil.move(str(video), kept)
            log(f"  video mantido em {kept}")

        meta = {
            "url": url, "id": vid, "title": title, "duration_s": duration,
            "range_s": [round(start, 3), round(min(end, duration), 3)],
            "frames": len(frames), "grid": f"{cols}x{rows}", "tile_px": [tw, th],
            "timestamps_s": [round(t, 3) for t in times[:len(frames)]],
            "image": str(out_png), "metadata": str(out_json), "mode": args.mode,
        }
        sidecar = dict(meta)
        sidecar["image"] = out_png.name
        sidecar["metadata"] = out_json.name
        out_json.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"  ok -> {out_png}")
        return meta
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extrai N frames de um video do YouTube e monta um grid PNG.")
    ap.add_argument("urls", nargs="*", help="URL(s) do YouTube")
    ap.add_argument("--urls-file", default=None, help="arquivo com uma URL por linha (# comenta)")
    ap.add_argument("-n", "--frames", type=int, default=20, help="quantidade de frames (default 20)")
    ap.add_argument("--cols", type=int, default=5, help="colunas do grid (default 5)")
    ap.add_argument("--rows", type=int, default=0, help="linhas do grid (default: calculado de -n/--cols)")
    ap.add_argument("--max-height", type=int, default=360, help="altura max. da copia baixada (default 360)")
    ap.add_argument("--mode", choices=["download", "sections"], default="download",
                    help="download = baixa copia leve inteira; sections = baixa so fatias de ~1s (melhor p/ videos longos)")
    ap.add_argument("--cookies-from-browser", default=None, help="ex.: chrome, firefox, safari, edge")
    ap.add_argument("--cookies", default=None, help="arquivo cookies.txt")
    ap.add_argument("--start", type=float, default=0.0, help="inicio em segundos p/ amostragem (default 0)")
    ap.add_argument("--end", type=float, default=0.0, help="fim em segundos p/ amostragem (default: fim do video)")
    ap.add_argument("-o", "--out-dir", default="out", help="pasta de saida")
    ap.add_argument("--overwrite", action="store_true", help="sobrescrever saida")
    ap.add_argument("--keep-video", action="store_true", help="manter a copia baixada (so no modo download)")
    ap.add_argument("--print-json", action="store_true", help="imprime o resultado final em JSON no stdout (progresso continua no stderr)")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    urls = list(args.urls)
    if args.urls_file:
        p = Path(args.urls_file).expanduser()
        if not p.exists():
            die(f"arquivo de URLs nao encontrado: {p}")
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    if not urls:
        die("passe ao menos uma URL (ou use --urls-file).")
    if args.frames < 1:
        die("--frames deve ser >= 1")
    if args.cols < 1:
        die("--cols deve ser >= 1")
    if not shutil.which(_yt_dlp_bin()) and not os.path.exists(_yt_dlp_bin()):
        die("yt-dlp nao encontrado no PATH nem no venv persistente")
    if not shutil.which("ffmpeg"):
        die("ffmpeg nao encontrado no PATH")

    multi = len(urls) > 1
    results: list[dict] = []
    ok, fail = 0, 0
    for i, url in enumerate(urls):
        log(f"\n[{i + 1}/{len(urls)}] {url}")
        try:
            results.append(process(url, args, i, multi))
            ok += 1
        except GridError as e:
            fail += 1
            log(f"  ERRO: {e}")
            results.append({"url": url, "error": str(e)})
        except Exception as e:
            fail += 1
            log(f"  ERRO inesperado: {e}")
            results.append({"url": url, "error": f"inesperado: {e}"})

    log(f"\nconcluido: {ok} ok, {fail} falha(s).")
    if args.print_json:
        print(json.dumps({"ok": ok, "failed": fail, "results": results}, ensure_ascii=False))
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
