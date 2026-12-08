#!/usr/bin/env python3
"""Detectar slow motion em videos baixados (Pexels, YouTube no futuro).

Etapa do pipeline: DEPOIS da escolha do usuario nos grids, ANTES da
montagem final. So vale para video baixado, nunca para imagem virada
em video (imagem e estatica por definicao).

Por que nao basta a media do movimento (metodo v1, errado):
a v1 media o flow medio a 4 fps no quadro inteiro e classificou como
NORMAL um video lento de uma familia conversando, porque a camera
deslizando devagar inflou a media. O usuario corrigiu: o video era
lento. A v2 separa camera de pessoa e mede a variacao no tempo.

Metodo v2 (validado 2026-12-05 nos 7 videos da China + 2 testes):
1. Amostrar a 24 fps fixos (minimo entre o fps nativo e 24), 6
   primeiros segundos, frames 320x180 em cinza. A 4 fps um video
   lento ainda mostra deslocamento e esconde a lentidao; a 24 fps,
   frame a frame, o slow motion fica obvio.
2. Optical flow Farneback (OpenCV) entre frames consecutivos.
3. Separar camera de pessoa: o vetor mediano do flow do quadro
   inteiro e a camera. Subtrai-lo deixa o movimento do sujeito.
4. Medir a variacao no tempo, nao so a media: gente normal se move
   aos trancos (ri, vira a cabeca, para, recomeca); slow motion e
   liso, velocidade constante, sem tranco. Isso e o CV (desvio/media)
   e o jerk (quanto o flow muda de um frame pro outro).
5. Medir o pico, nao so a media: slow motion nao tem nenhuma parte
   rapida. Isso e o p95 do flow.

Regra LENTO (tem que bater tudo junto):
  CV < 0,25 E jerk/media < 0,08 E p95 < 0,6 px/frame
  E camera dominando mais de 50% do flow.
Media baixa sozinha NAO basta: retrato parado e paisagem estatica
tambem tem flow baixo, mas sao parados por natureza (camera nao
domina, ou nao ha pessoa andando que deveria se mover).

Decisao:
- NORMAL: so cortar no tempo do audio, sem acelerar.
- LENTO: acelerar 2x (setpts=PTS/2), no maximo 2,5x
  (setpts=PTS/2.5), antes de cortar no tempo do audio. Video
  rapido/acelerado nao mexe. Se a fonte for curta demais para
  acelerar e ainda cobrir o trecho, nao acelera: usa outro pedaco
  ou outro video.
- Duvida (ex.: retrato parado): nao acelerar; usar curto, 2 a 3s.

Sem OpenCV: cai para diferenca entre frames com numpy+ffmpeg, que
separa bem lentos de normais mas NAO separa camera de pessoa, entao
o veredito sai como SUSPEITO e pede confirmacao visual. Para
instalar o OpenCV (venv persistente, NAO em /tmp, que some ao
reiniciar): python3 -m venv ~/workspace/imagine_media/slowmo/cvvenv &&
~/workspace/imagine_media/slowmo/cvvenv/bin/pip install opencv-python-headless numpy
Venv ja criado em 2026-12-06 (cv2 5.1.0); para rodar, usar
~/workspace/imagine_media/slowmo/cvvenv/bin/python analyze_speed.py ...

Uso:
  python3 analyze_speed.py video1.mp4 video2.mp4 [--seconds 6]
  python3 analyze_speed.py --json video1.mp4
Saida por video: fps nativo, flow/frame, CV, jerk/media, p95,
camera %, veredito NORMAL/LENTO e a acao sugerida.
"""
import argparse, json, subprocess, sys

W, H = 320, 180
SAMPLE_FPS = 24
DEFAULT_SECONDS = 6

# Limites da regra LENTO, validados no corpus de 2026-12-05.
CV_MAX = 0.25
JERK_MAX = 0.08
P95_MAX = 0.6
CAMERA_MIN = 0.50


def ffprobe_fps(path):
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=r_frame_rate,duration",
             "-of", "json", path], text=True)
        d = json.loads(out)["streams"][0]
        num, den = d["r_frame_rate"].split("/")
        fps = float(num) / float(den) if float(den) else 0
        return fps, float(d.get("duration") or 0)
    except Exception:
        return 0.0, 0.0


def extract_frames(path, seconds):
    fps, _ = ffprobe_fps(path)
    sample = min(fps, SAMPLE_FPS) if fps else SAMPLE_FPS
    cmd = ["ffmpeg", "-v", "error", "-t", str(seconds), "-i", path,
           "-vf", f"fps={sample},scale={W}:{H},format=gray",
           "-f", "rawvideo", "-"]
    raw = subprocess.check_output(cmd)
    n = len(raw) // (W * H)
    if n < 3:
        return None, fps, sample
    import numpy as np
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(n, H, W)
    return frames, fps, sample


def analyze_cv2(frames):
    import cv2, numpy as np
    means, p95s, globals_, residuals = [], [], [], []
    for i in range(len(frames) - 1):
        flow = cv2.calcOpticalFlowFarneback(
            frames[i], frames[i + 1], None, 0.5, 3, 15, 3, 5, 1.2, 0)
        mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        means.append(float(mag.mean()))
        p95s.append(float(np.percentile(mag, 95)))
        gx = float(np.median(flow[..., 0]))
        gy = float(np.median(flow[..., 1]))
        globals_.append(float((gx * gx + gy * gy) ** 0.5))
        resid = flow - np.array([gx, gy], dtype=np.float32)
        rmag, _ = cv2.cartToPolar(resid[..., 0], resid[..., 1])
        residuals.append(float(rmag.mean()))
    means = np.array(means)
    p95s = np.array(p95s)
    flow_mean = float(means.mean())
    cv = float(means.std() / flow_mean) if flow_mean > 0 else 0.0
    jerk = float(np.abs(np.diff(means)).mean())
    jerk_ratio = jerk / flow_mean if flow_mean > 0 else 0.0
    camera_share = float(np.mean(globals_) / flow_mean) if flow_mean > 0 else 0.0
    return {
        "flow_frame": round(flow_mean, 3),
        "cv": round(cv, 2),
        "jerk_por_frame": round(jerk, 3),
        "jerk_media": round(jerk_ratio, 2),
        "p95": round(float(p95s.mean()), 2),
        "camera_pct": round(camera_share * 100),
        "residual_frame": round(float(np.mean(residuals)), 3),
        "method": "farneback",
    }


def analyze_fallback(frames):
    """Sem OpenCV: so diferenca entre frames. Nao separa camera."""
    import numpy as np
    diffs = np.abs(np.diff(frames.astype(np.float32), axis=0))
    mean_diff = float(diffs.mean() / 255.0)
    moving = float((diffs > 12).mean())
    return {
        "flow_frame": None, "cv": None, "jerk_por_frame": None,
        "jerk_media": None, "p95": None, "camera_pct": None,
        "residual_frame": None,
        "mean_diff_0.5s": round(mean_diff, 4),
        "moving_px": round(moving, 4),
        "method": "frame-diff (sem OpenCV, sem separar camera)",
    }


def verdict(m):
    if m["method"].startswith("frame-diff"):
        return "SUSPEITO" if (m["mean_diff_0.5s"] or 0) < 0.01 else "NORMAL?", \
            "sem OpenCV: confirme visualmente 3 frames com 1s de diferenca"
    lento = (m["cv"] < CV_MAX and m["jerk_media"] < JERK_MAX
             and m["p95"] < P95_MAX and m["camera_pct"] / 100 > CAMERA_MIN)
    if lento:
        return "LENTO", "acelerar 2x (max 2,5x) com setpts antes de cortar"
    return "NORMAL", "so cortar no tempo do audio, sem acelerar"


def analyze(path, seconds=DEFAULT_SECONDS):
    frames, fps, sample = extract_frames(path, seconds)
    if frames is None:
        return {"file": path, "error": "video curto demais ou sem frames"}
    try:
        import cv2  # noqa: F401
        m = analyze_cv2(frames)
    except ImportError:
        m = analyze_fallback(frames)
    v, action = verdict(m)
    m.update({"file": path, "fps_nativo": round(fps, 2) if fps else None,
              "fps_amostrado": sample, "pares": len(frames) - 1,
              "veredito": v, "acao": action})
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--seconds", type=float, default=DEFAULT_SECONDS)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    results = []
    for v in args.videos:
        try:
            results.append(analyze(v, args.seconds))
        except Exception as e:
            results.append({"file": v, "error": str(e)})
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return
    for r in results:
        if "error" in r:
            print(f"{r['file']}: ERRO {r['error']}")
            continue
        print(f"{r['file']}  ({r['fps_nativo']}fps nativo, "
              f"amostrado a {r['fps_amostrado']}fps, {r['pares']} pares)")
        if r["method"].startswith("frame-diff"):
            print(f"  diff media {r['mean_diff_0.5s']}  pixels em movimento "
                  f"{r['moving_px']}")
        else:
            print(f"  flow/frame {r['flow_frame']}  CV {r['cv']}  "
                  f"jerk/media {r['jerk_media']}  p95 {r['p95']}  "
                  f"camera {r['camera_pct']}%  residual {r['residual_frame']}")
        print(f"  -> {r['veredito']}: {r['acao']}")


if __name__ == "__main__":
    main()
