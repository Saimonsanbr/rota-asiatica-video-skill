# Edição assistida com roteiro — o projeto

## O que é

O usuário entrega um roteiro (texto) e, quando já tiver, o áudio da
narração. O agente não gera vídeo por IA nessa etapa: ele procura
cenas reais em stock — vídeos e imagens do Pexels e imagens do
Wikimedia Commons —, analisa os candidatos, monta um grid de escolha
por cena e só depois de o usuário escolher 1 por cena é que monta o
vídeo final. É o fluxo que foi testado e validado no projeto China
(2026-12-05) e é o fluxo padrão desta skill para roteiro.

## Entradas

- Roteiro em texto, em português. Pode vir em um bloco só.
- Áudio da narração, quando o usuário já tiver. Se não tiver, gere
  uma narração de teste com TTS (`/opt/hatch/bin/tts speak --language
  pt_BR --output narracao.mp3 --text-stdin`, uma voz, salvar em
  `workspace/` com nome novo) e avise que é voz de teste.
- Se o TTS falhar no meio ("backend stopped partway", áudio cortado):
  não repita o mesmo texto inteiro. Divida em 2 partes (por
  parágrafo), gere cada uma num arquivo separado e junte com ffmpeg,
  com 0,5s de silêncio entre as partes:

```sh
ffmpeg -y -v error -f lavfi -t 0.5 -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -i parte1.mp3 -i parte2.mp3 \
  -filter_complex "[1:a][0:a][2:a]concat=n=3:v=0:a=1[a]" -map "[a]" -c:a libmp3lame -q:a 2 narracao.mp3
```

## Passo 1 — Analisar o áudio, dividir em cenas e propor prioridades

Nunca estime os tempos só pelo texto. Meça o arquivo real.

Antes de sair buscando ou gerando qualquer mídia, envie a tabela de
cenas ao usuário com uma prioridade por cena e aguarde o "ok":

- `prioridade: stock` — fácil de ilustrar com vídeo/foto real (Pexels /
  Wikimedia); só vai ao YouTube se os stocks estiverem ruins.
- `prioridade: youtube` — cena real, histórica ou jornalística (busca
  enxuta no YouTube + ~2 de stock, ou Wikimedia Commons).
- `prioridade: motion` — estatística, proporção, esquema visual ou
  colagem editorial usando `mauri` (+ `cf-image-cli` com chroma-key no
  modo `motion_imagem`). Nesse caso, gere o `preview --smart` do `mauri`
  para aprovação do usuário antes de renderizar/montar o final.

```sh
ffprobe -v error -show_entries format=duration -of csv=p=0 narracao.mp3
ffmpeg -i narracao.mp3 -af silencedetect=noise=-35dB:d=0.4 -f null - 2>&1 | grep -E "silence_(start|end)"
python3 scripts/analyze_audio.py narracao.mp3 --window 0.5
```

Detalhe completo em `references/audio-timestamps.md`.

### Como dividir — em linguagem natural

Olhe a transcrição e as pausas juntas. Cada silêncio maior que
0,35s é uma fronteira provável de cena. Fala em pt-BR fica perto de
2,5 a 3 palavras por segundo.

Não é "uma frase, uma cena". Algumas partes do áudio pedem mais
cortes que outras: uma frase longa e cheia de ideias vira 2 ou 3
cenas; duas frases curtas e ligadas viram 1 cena só. O limite é
7 segundos por cena, e o ideal é cobrir o áudio inteiro com o menor
número de cortes que faça sentido — mas, quando a fala muda de
ideia no meio, corte mesmo que a cena fique com 2 ou 3 segundos.

Quando duas frases estão num trecho contínuo sem pausa, divida no
meio pela contagem de palavras. Exemplo real: trecho de 6,39s com
18 palavras, primeira frase com 8 palavras → 8/18 × 6,39 ≈ 2,84s,
segunda frase com 10 palavras → 3,55s. Anote que esse corte é
estimado por palavras, não por pausa.

Anote cada cena como `início - fim (duração)` com duas casas
decimais, com a fala exata daquele trecho.

### Exemplo real — China, narração 26,94s

Pausas detectadas: 3,02-3,52 / 9,91-10,46 / 13,28-13,99 /
19,69-20,12 / 23,91-24,49.

| Cena | Tempo | Fala |
|---|---|---|
| 1 | 0,00-3,52 (3,52s) | A China é um dos países mais fascinantes do mundo. |
| 2 | 3,52-6,36 (2,84s) | Desde as ruas cheias à noite de pessoas, |
| 3 | 6,36-10,46 (4,10s) | até os mais vazios templos budistas ao longo das florestas, |
| 4 | 10,46-13,99 (3,53s) | a China sempre tem alguma coisa para você encontrar. |
| 5 | 13,99-20,12 (6,13s) | Mas o que ninguém te mostra, é que existe uma diferença brutal entre viver no campo, |
| 6 | 20,12-24,49 (4,37s) | onde existem mais velhinhos e crianças do que jovens trabalhando. |
| 7 | 24,49-26,94 (2,45s) | E a vida deles não é nada fácil. |

A cena 2 e a 3 dividem um trecho sem pausa, corte em 6,36s por
contagem de palavras. As pausas no fim de cada cena viram freeze
na montagem (ver Passo 6).

## Passo 2 — Buscar stocks e analisar ~10 por cena

### Busca

Vídeos, 10 por cena:

```sh
python3 scripts/pexels_search.py "China street night crowd" --per-page 10
python3 scripts/pexels_search.py "Buddhist temple forest" --per-page 10
```

Imagens, quando a cena pede foto (ou quando o vídeo/YouTube não tem variedade para algo real):

```sh
python3 scripts/images_search.py "Tokyo night" --source pexels --per-page 10
python3 scripts/images_search.py "Tokyo night" --source commons --per-page 10
python3 scripts/bingimg/bingimg.py download "termo real em ingles" --limit 6 --aspect 16:9 --min-width 1280 --type photo --outdir ./bing_cands --json
```

Ver `references/bing-images.md` para curadoria de imagens do Bing (`kind: "bing"` no grid, selo azul **BING IMG**) e animação com `scripts/img2vid.py`.

Use 1 ou 2 termos de busca por cena, em inglês, com o país ou a
cidade no termo quando importar ("China", "Shanghai", "Wuhan",
"Yangshuo"). Timeout de busca: 3 a 5 segundos por tentativa costuma
resolver; se der timeout, espere e tente de novo com paciência, não
aumente o timeout para minutos. Se a resposta for 429 ou 403, pare
por 90 segundos (regra do broll) e não tente em loop.

Detalhe do endpoint em `references/pexels-web.md` e de imagens e
licenças em `references/images-credito.md`.

### Análise — em linguagem natural

Baixe a thumb de cada candidato (a thumb vem no resultado da busca)
e olhe, uma por uma. Não escolha só pelo título. Olhe e observe:

1. **É o país certo?** Rua, placa, arquitetura, vegetação e luz
   batem com o tema? Descarte se a placa ou o letreiro for
   claramente de outro idioma que não o do tema.
2. **É a ideia certa?** Cena representativa, relacionada com a fala,
   sem ilustrar palavra por palavra. Uma rua cheia à noite serve
   para "ruas cheias à noite de pessoas"; um templo vazio na
   floresta serve para "templos budistas vazios ao longo das
   florestas".
3. **Tem gente? Quem?** Para o tema China: chinês, tailandês e
   coreano são intercambiáveis quando o rosto está embaçado ou não
   aparece, porque o público não diferencia. Nunca use uma pessoa
   claramente não do leste asiático para esse papel — europeu,
   sul-asiático (indiano, bengali) e latino são distinguíveis e
   quebram o tema. Descarte e diga o motivo.
4. **Rosto:** prefira de costas, de longe ou com o rosto escondido.
   O usuário censura os rostos manualmente depois; não bloqueie a
   escolha por isso, mas prefira o plano que já esconde.
5. **É horizontal?** Para vídeo final horizontal, só vale
   `width > height`, de preferência 1920x1080. Descarte vertical.
6. **Duração:** o vídeo precisa cobrir o trecho (ou ser maior, para
   cortar). Se for menor que o trecho, não serve sozinho — ou
   busque outro, ou, se for imagem, desacelere (ver Passo 6).
7. **Imagem:** mesma análise, mais licença. Pexels nunca precisa de
   crédito. Commons só entra se a licença for CC0, domínio público,
   CC BY, CC BY-SA ou FAL; NC, ND, fair use ou desconhecida é
   descarte. Se precisar de crédito, anote o texto
   "{artista} · Wikimedia Commons · {licença}".

Escolha 3 a 5 candidatos por cena, misturando vídeo e imagem quando
fizer sentido. Não precisa ser 5 sempre; 3 bons valem mais que 5 com
2 fracos. Anote para cada um: ID, tipo (vídeo ou imagem), duração
do vídeo ou "foto", título, página e caminho da thumb.

Exemplo de descartes reais no teste China: uma senhora europeia de
lenço roxo para "vida nada fácil" (descartada por ser europeia);
um senhor no arrozal claramente sul-asiático (descartado); crianças
brincando claramente sul-asiáticas (descartadas); um templo
vietnamita e um templo tailandês ficaram de fora da cena 3 porque
havia opções sem texto e mais neutras.

## Passo 3 — Montar os grids de escolha

Um PNG por cena, grande para o usuário analisar (2400px de largura
no teste China). À esquerda, no começo: número da cena, intervalo
de tempo e o textinho do que será falado na cena. À direita: as
thumbs dos candidatos, numeradas 1, 2, 3 (até 5), cada uma com ID,
duração e link da página.

**Ícone de tipo:** no canto superior esquerdo de cada thumb, um
íconezinho que diferencia vídeo de imagem — vídeo leva um triângulo
de play com o texto "VÍDEO"; imagem leva uma moldurinha de foto
com o texto "IMAGEM". É desenhado com formas no Pillow, não com
emoji, para não depender de fonte.

Script: `scripts/make_grids.py`. Ele lê um JSON com as cenas e
gera os PNGs:

```sh
python3 scripts/make_grids.py --config cenas.json --thumbs ./thumbs --out ./grids
```

Formato do JSON (ver o docstring do script): cada cena tem `n`,
`time`, `text` e `candidates`, cada candidato tem `id`, `dur`,
`title`, `kind` ("video" ou "image"), `thumb` (arquivo na pasta
de thumbs) e `page`.

Baixe as thumbs antes com curl, sempre com User-Agent e referer —
download sem headers leva 403 no Pexels:

```sh
curl -s -L -A "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36" \
  -e "https://www.pexels.com/" -o thumbs/s2_1.jpg "https://images.pexels.com/videos/35600425/...jpeg?auto=compress&cs=tinysrgb&w=750"
```

Confira cada grid gerado lendo o PNG antes de enviar. O texto da
esquerda tem que estar legível, os números 1..5 têm que bater com
a ordem das thumbs, e o ícone VÍDEO/IMAGEM tem que estar visível
no canto superior esquerdo de cada thumb.

Envie os grids ao usuário e peça a escolha no formato simples:
"Cena 1 - 3, Cena 2 - 1, ..." ou "1-3, 2-1, 3-2, ...".
Não monte nada antes da escolha.

## Passo 4 — Baixar os escolhidos

Vídeo escolhido: baixe o arquivo horizontal 1920x1080 com o
script (que já baixa com headers) ou com curl com User-Agent e
referer. Confira a duração com ffprobe — tem que ser maior ou
igual ao trecho, para cortar.

```sh
python3 scripts/pexels_search.py "China street night crowd" --per-page 10 --download 41131455 --out s2.mp4
ffprobe -v error -show_entries format=duration -of csv=p=0 s2.mp4
```

Imagem escolhida: baixe a foto, depois transforme em vídeo de 5s
antes da montagem, com `scripts/img2vid.py` (1920x1080, 30 fps,
sem áudio, Ken Burns por padrão). Se a licença exigir crédito,
o script queima a faixa com Pillow no estilo do broll; Pexels
nunca precisa de crédito. Detalhe em
`references/images-credito.md`.

```sh
python3 scripts/img2vid.py foto.jpg --out cena-imagem.mp4
python3 scripts/img2vid.py foto.jpg --credit "Basile Morin · Wikimedia Commons · CC BY-SA 4.0" --out cena-imagem.mp4
```

## Passo 5 — Sincronizar e montar o final

Detalhe completo em `references/ffmpeg-montagem.md`. Resumo:

- Cada trecho é cortado para a duração exata da fala da cena
  com `trim=start=0:end=<duração da fala>`.
- Pausa no fim da cena vira freeze do último frame com
  `tpad=stop_mode=clone:stop_duration=<duração da pausa>`.
  Pausa no meio da cena não congela: o vídeo continua.
- Normalizar tudo para 1280x720, 24 fps, yuv420p, com ruído leve
  `noise=alls=8:allf=t` para unificar o visual.
- Concatenar na ordem do áudio e usar só o áudio da narração.
  O áudio dos stocks é descartado.

Regra de duração:

- Trecho menor que o vídeo (imagem 5s ou stock): corte com `trim`.
- Trecho maior que o vídeo da imagem (ex. 7s, imagem 5s):
  desacelere com `setpts`, fator = trecho / 5 (7s vira
  `setpts=1.4*PTS`), porque a imagem é estática.
- Stock do Pexels com tempo faltando: não desacelere; procure
  outro vídeo para preencher.

Modelo de comando (7 cenas, narração na entrada 7):

```sh
ffmpeg -y -v error \
  -i s1.mp4 -i s2.mp4 -i s3.mp4 -i s4.mp4 -i s5.mp4 -i s6.mp4 -i s7.mp4 \
  -i narracao.mp3 \
  -filter_complex "[0:v]trim=start=0:end=3.02,setpts=PTS-STARTPTS,scale=1280:720,fps=24,noise=alls=8:allf=t,format=yuv420p,tpad=stop_mode=clone:stop_duration=0.50[v0];[1:v]trim=start=0:end=2.84,setpts=PTS-STARTPTS,scale=1280:720,fps=24,noise=alls=8:allf=t,format=yuv420p[v1];...;[v0][v1][v2][v3][v4][v5][v6]concat=n=7:v=1:a=0[vout]" \
  -map "[vout]" -map 7:a -c:v libx264 -preset veryfast -crf 23 \
  -c:a aac -b:a 192k -shortest -movflags +faststart final.mp4
```

CRF 23 no teste China (26,94s) deu 19 MB; CRF 20 no Japão
(45,44s) deu 96 MB. Prefira CRF 23 para postar, salvo se o
usuário pedir o master com mais grão.

## Passo 6 — Verificar e entregar

```sh
ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_type,codec_name,width,height -of default=noprint_wrappers=1 final.mp4
for t in 1 5 8 12 17 22 25; do ffmpeg -y -v error -ss $t -i final.mp4 -frames:v 1 frame-$t.jpg; done
```

A duração final tem que ser igual à do áudio com precisão de
centésimos. Leia os frames nos tempos de corte e confira que a
cena certa está no tempo certo, na ordem escolhida pelo usuário.
Entregue o vídeo como anexo na mesma mensagem que lista as
escolhas e os tempos, e pergunte se ele quer trocar alguma cena.

## Ferramentas e códigos usados, por etapa

| Etapa | Ferramenta / código |
|---|---|
| Áudio: duração e pausas | `ffprobe`, `ffmpeg silencedetect`, `scripts/analyze_audio.py` |
| Narração de teste | `/opt/hatch/bin/tts speak --language pt_BR` (dividir em partes se falhar) |
| Busca de vídeos | `scripts/pexels_search.py "<termo>" --per-page 10` |
| Busca de imagens | `scripts/images_search.py "<termo>" --source pexels/commons/all` |
| Thumb | `curl -L -A <UA> -e https://www.pexels.com/ -o thumb.jpg <url>` |
| Grid de escolha | `scripts/make_grids.py --config cenas.json --thumbs ./thumbs --out ./grids` |
| Imagem → vídeo 5s | `scripts/img2vid.py foto.jpg --out cena.mp4 [--credit "..."]` |
| Montagem final | `ffmpeg` com `trim`, `tpad`, `scale=1280:720`, `fps=24`, `noise=alls=8`, `concat` |
| Verificação | `ffprobe` + frames com `ffmpeg -ss <t> -frames:v 1` |

Pré-requisitos no ambiente: ffmpeg 8.x com ffprobe, Python 3.12
com Pillow 10.x, curl. ImageMagick não é necessário (Pillow faz
o crédito e os grids).

## Exemplos reais que validaram este fluxo

### China, 26,94s, 7 cenas, só stock

Roteiro China, narração TTS em 2 partes. 10 stocks analisados
por cena, 3 candidatos por cena, grids em
`workspace/imagine_media/china_grid/grids/`. Escolhas do usuário:
1-3, 2-3, 3-2, 4-3, 5-2, 6-2, 7-2. Final
`workspace/imagine_media/final_china_7cenas.mp4`, 26,94s,
1280x720, 19 MB, CRF 23.

### China, 11,11s, 3 cenas, vídeo gerado

Áudio do usuário sobre tecnologia/IA versus campo rural.
3 cenas geradas e aprovadas antes da montagem. Final 11,11s.

### Japão, 45,44s, 7 cenas, gerado + stock

Narração TTS 45,44s. 6 cenas geradas, 2 stocks Pexels Tóquio
à noite na cena 5. Final 45,44s, 96 MB em CRF 20, com versões
leve (6,8 MB, CRF 28) e intermediária (13,8 MB, CRF 25).
