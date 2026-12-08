# Detectar slow motion (scripts/analyze_speed.py)

Etapa do pipeline: DEPOIS da escolha do usuário nos grids, ANTES da
montagem final. Só vale para vídeo baixado (Pexels agora, YouTube no
futuro, quando implementado). Nunca vale para imagem virada em vídeo.

## Por que existe

Slow motion com pessoa é o que mais deixa o vídeo com cara de stock
amontoado, na palavra do usuário. Vídeo rápido ou acelerado não é
problema — só o lento precisa de correção.

## A lição da v1 (o erro que gerou a v2)

A primeira versão media só a média do movimento a 4 fps, no quadro
inteiro. Um vídeo de uma família conversando à mesa foi classificado
como NORMAL, mas o usuário disse: "ta errado. Esse ultimo é lento."
O motivo: a câmera deslizava devagar o tempo todo e esse movimento
uniforme da câmera inflou a média. Parecia "normal" porque tinha
movimento, mas era movimento de câmera, não de gente.

## Método v2

1. **Medir a 24 fps fixos** (mínimo entre o fps nativo e 24), 6
   primeiros segundos, frames 320x180 em cinza. A 4 fps, um vídeo
   lento ainda mostra algum deslocamento em 0,25s e esconde a
   lentidão. A 24 fps, frame a frame, o slow motion fica óbvio:
   quase nada muda de um frame pro outro.
2. **Separar câmera de pessoa.** Calcula o vetor mediano de flow do
   quadro inteiro — isso é a câmera. Subtrai ele; o que sobra é o
   movimento do sujeito. No vídeo da família, 79% do flow era
   câmera. Num vídeo normal de rua, é 15 a 20%.
3. **Medir a variação no tempo, não só a média.** Gente normal se
   move aos trancos: ri, vira a cabeça, para, recomeça. Slow motion
   é liso, velocidade constante, sem tranco. Isso se mede com CV
   (desvio / média) e com jerk (quanto o flow muda de um frame pro
   outro).
4. **Medir o pico, não só a média.** Slow motion não tem nenhuma
   parte rápida. Isso é o p95 do flow.

## Regra LENTO (tem que bater tudo junto)

- CV < 0,25 e jerk/média < 0,08 — movimento liso demais
- p95 < 0,6 px/frame — sem nenhuma parte rápida
- câmera dominando mais de 50% do flow — sujeito parado

Se for só a média baixa, não basta: retrato parado e templo com
drone lento também têm flow baixo e são normais por natureza.

## Decisão

- **NORMAL:** só cortar no tempo do áudio, sem acelerar.
- **LENTO:** acelerar 2x (`setpts=PTS/2`), no máximo 2,5x
  (`setpts=PTS/2.5`), antes de cortar no tempo do áudio.
  Acelerar encurta o vídeo: se o trecho precisa de 3,8s e a fonte
  tem 9,7s, acelerar 2x ainda sobra 4,8s, dá. Se a fonte for curta
  demais para acelerar e ainda cobrir o trecho, não acelera — usa
  outro pedaço ou outro vídeo.
- **Dúvida** (ex.: retrato parado, flow baixo mas com picos de
  expressão): não acelerar. Usar curto, 2 a 3s como reação.

## Uso

```bash
# Com OpenCV (recomendado): venv com opencv-python-headless
# Venv persistente em ~/workspace/imagine_media/slowmo/cvvenv (criado
# em 2026-12-06, cv2 5.1.0). NÃO usar /tmp: o venv some ao reiniciar
# e o script volta a cair no fallback sem OpenCV.
python3 -m venv ~/workspace/imagine_media/slowmo/cvvenv
~/workspace/imagine_media/slowmo/cvvenv/bin/pip install opencv-python-headless numpy
~/workspace/imagine_media/slowmo/cvvenv/bin/python scripts/analyze_speed.py video1.mp4 video2.mp4

# Sem OpenCV: cai para diferença entre frames (numpy + ffmpeg),
# que separa bem lentos de normais mas NÃO separa câmera de pessoa.
# O veredito sai como SUSPEITO e pede confirmação visual.
python3 scripts/analyze_speed.py video1.mp4 video2.mp4
python3 scripts/analyze_speed.py --json video1.mp4
```

## Validação (2026-12-05, 9 vídeos)

Rodado com o script final nos 7 vídeos escolhidos da China
(`workspace/imagine_media/pexels_china_final/s1..s7.mp4`) e nos 2
vídeos de teste enviados pelo usuário:

| Vídeo | Flow/frame | CV | Jerk/média | p95 | Câmera | Veredito |
|---|---|---|---|---|---|---|
| s1 Shanghai à noite (skyline parado) | 0,06 | 0,49 | 0,57 | 0,12 | 88% | NORMAL |
| s2 Wuhan rua à noite | 0,18 | 0,32 | 0,13 | 0,95 | 20% | NORMAL |
| s3 templo na montanha (drone lento) | 0,07 | 0,56 | 0,14 | 0,17 | 57% | NORMAL |
| s4 mercado Confúcio (multidão) | 0,25 | 0,30 | 0,14 | 1,37 | 15% | NORMAL |
| s5 Yangshuo campo (paisagem parada) | 0,05 | 0,39 | 0,39 | 0,12 | 70% | NORMAL |
| s6 velhinha no arrozal | 0,05 | 0,40 | 0,37 | 0,16 | 9% | NORMAL |
| s7 colhendo arroz | 0,17 | 0,43 | 0,38 | 0,42 | 53% | NORMAL |
| Teste 1: retrato de mulher, parado | 0,12 | 0,57 | 0,16 | 0,37 | 12% | NORMAL |
| Teste 2: família à mesa (o que a v1 errou) | 0,23 | **0,22** | **0,04** | **0,47** | **78%** | **LENTO** |

O teste 2 é o único com CV baixo, jerk quase zero e p95 baixo ao
mesmo tempo — e é o vídeo que o usuário confirmou ser lento. Todos
os outros, incluindo as cenas estáticas (s1, s5) e o retrato parado,
ficam NORMAL.

Dois refinamentos que a validação trouxe:
- A s6 (velhinha no arrozal) tinha sido marcada como "suspeita de
  lenta" pela v1, só pela média baixa. A v2 a libera: CV 0,40 e jerk
  0,37 mostram movimento em rajadas, não liso — é a ação dela que é
  lenta, não o vídeo. Não acelerar.
- A s1 tem câmera dominando 88%, mas CV 0,49 e jerk 0,57 a salvam:
  é skyline parado, sem pessoa andando que deveria se mover.

## Evolução possível (não implementada)

Rastrear pontos na pessoa em vez do quadro inteiro: pegar pontos
bons na face e nas mãos com Lucas-Kanade, ou landmarks com
MediaPipe, e medir a velocidade só deles. Aí a câmera não contamina
nada. Dá para fazer com Python e OpenCV, sem modelo pesado.
