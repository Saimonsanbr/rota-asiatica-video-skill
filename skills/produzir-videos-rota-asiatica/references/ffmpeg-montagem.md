# Montagem final com ffmpeg

## Princípio

Cada trecho gerado tem cerca de 10 segundos. Corte cada um para a duração exata do bloco de áudio. Congele o último frame nas pausas entre blocos. Normalize tudo para o mesmo tamanho e quadro por segundo antes de concatenar. Use só o áudio da narração no final.

## Preparação

Confira cada entrada antes de montar:

```sh
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate -show_entries format=duration -of default=noprint_wrappers=1 "trecho.mp4"
```

Trechos gerados costumam ser 1280x720, 24 fps, 10s, h264 com AAC. Stock Pexels costuma ser 1920x1080, 30 ou 60 fps. Normalize tudo para 1280x720 e 24 fps.

## Modelo de filtro

Para cada trecho, use este padrão dentro de `filter_complex`:

```
[0:v]trim=start=0:end=7.03,setpts=PTS-STARTPTS,scale=1280:720,fps=24,noise=alls=8:allf=t,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.57[v0]
```

- `trim` corta para a duração da fala do bloco.
- `scale` e `fps` normalizam o tamanho e o ritmo.
- `noise=alls=8:allf=t` aplica o ruído leve tipo VHS que unifica o visual.
- `tpad=stop_mode=clone:stop_duration=0.57` congela o último frame durante a pausa de 0.57s.
- Sem pausa no fim do bloco, omita o `tpad`.

Para stock com dois cortes curtos, crie dois segmentos e concatene antes do `tpad`:

```
[4:v]trim=start=0:end=2.65,setpts=PTS-STARTPTS,scale=1280:720,fps=24,noise=alls=8:allf=t,format=yuv420p[v5a]
[5:v]trim=start=0:end=2.66,setpts=PTS-STARTPTS,scale=1280:720,fps=24,noise=alls=8:allf=t,format=yuv420p[v5b]
[v5a][v5b]concat=n=2:v=1:a=0,tpad=stop_mode=clone:stop_duration=0.61[v5]
```

Depois concatene todos os blocos na ordem:

```
[v0][v1][v2][v3][v5][v6][v7]concat=n=7:v=1:a=0[vout]
```

## Comando final

```sh
ffmpeg -y -v error \
-i "cena1.mp4" -i "cena2.mp4" -i "cena3.mp4" -i "cena4.mp4" \
-i "stock-a.mp4" -i "stock-b.mp4" -i "cena6.mp4" -i "cena7.mp4" \
-i "narracao.mp3" \
-filter_complex "[filtros acima]" \
-map "[vout]" -map 8:a -c:v libx264 -preset veryfast -crf 20 \
-c:a aac -b:a 192k -shortest -movflags +faststart "final.mp4"
```

Ajuste o índice do áudio em `-map 8:a` para o número real da entrada de narração. O áudio dos trechos gerados e do stock é descartado. Só a narração entra.

O arquivo final pode ficar grande por causa do ruído. Para o teste Japão de 45.44s, o final ficou com 96 MB em CRF 20. Se precisar reduzir, suba o CRF para 23 e rode de novo.

## Vídeo de imagem (5s): cortar ou desacelerar

O vídeo gerado a partir de imagem tem sempre 5s (ver references/images-credito.md).
Na montagem, para um trecho de duração `D`:

- Se `D < 5`: corte com `trim=start=0:end=D` (testado: 5s → 3,0s).
- Se `D > 5`, ex. 7s: desacelere com `setpts`, fator `D/5` — 7s vira
  `setpts=1.4*PTS` (testado: 5s → 7,0s). Só vale para vídeo de imagem,
  porque a imagem é estática.
- Se for vídeo de stock do Pexels e faltar tempo: não desacelere;
  procure outro vídeo para preencher.

```sh
# trecho de 7s a partir de um vídeo de imagem de 5s
ffmpeg -y -v error -i cena-imagem.mp4 -vf "setpts=1.4*PTS" -t 7 -an cena-7s.mp4
```

## Verificação

```sh
ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_type,codec_name,width,height -of default=noprint_wrappers=1 "final.mp4"
```

A duração final deve ser igual à duração da narração. Extraia frames nos tempos de corte para confirmar:

```sh
for t in 3 10 17 22 30 36 43; do ffmpeg -y -v error -ss $t -i final.mp4 -frames:v 1 frame-$t.jpg; done
```

## Exemplo real

Projeto China, 11.11s, 3 cenas: 0.00-4.81 robôs em Shenzhen, pausa 4.81-5.20 com freeze, 5.20-8.00 campo seco, 8.00-11.11 crianças em trilha remota. Final 1280x720, 11.11s, 8.2 MB.

Projeto Japão, 45.44s, 7 cenas: 0.00-7.60, 7.60-14.26, 14.26-19.85, 19.85-27.39, 27.39-33.31 com dois stocks, 33.31-40.29, 40.29-45.44. Final 1280x720, 45.44s.
