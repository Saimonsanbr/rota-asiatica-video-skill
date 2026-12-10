# YouTube como fonte de cenas reais (2026-12-06)

Quando usar: só para cenas muito específicas de algo real que aconteceu —
um caso, protesto, discurso de presidente/político, evento histórico, etc. —
quando o Pexels não tem aquela imagem real. Não é a fonte padrão; Pexels
e Wikimedia continuam primeiro. É um teste, validado com um exemplo real
abaixo.

## Regras duras

- **No máximo 7s de vídeo do YouTube por trecho, em qualquer circunstância.**
  Se um vídeo for muito bom, pode cortar vários trechos dele, cada um com
  no máximo 7s, e colocar em sequência ou intercalando com stock.
- **Nunca usar gravação de drone / imagem aérea.** A qualquer custo.
  Checar nos frames: vista de cima, cidade de cima, multidão vista do céu
  = descarte, mesmo que o título seja perfeito.
- **Evitar vídeos com mais de 20 minutos** — o grid de avaliação baixa
  uma cópia leve e 20 min já pesa demais para isso.
- **Creative Commons primeiro, mas sem travar:** busque primeiro com
  filtro CC (`sp=EgIwAQ%3D%3D`); se os resultados forem poucos ou ruins
  (ex.: canais de IA), parta para os vídeos normais.
- **Canais jornalísticos confiáveis:** BBC, Reuters, WSJ, New York
  Times, Al Jazeera, South China Morning Post (SCMP), jornais da
  Austrália. Vídeos do governo chinês também valem (preferencialmente CC,
  mas não obrigatório).
- **Legendas em inglês** (comuns em canais como o SCMP) **não são
  problema** — não descarte por causa disso.
- **Use `--cookies-from-browser chrome`** com o `yt-dlp` local e limite
  a quantidade de buscas e alternativas para manter o fluxo ágil.
- **Não rode slow motion (`analyze_speed.py`) em trechos do YouTube** —
  essa etapa vale apenas para vídeos de stock (Pexels).
- **Verificar licença / proibição antes de baixar o trecho final:**
  ler a descrição do vídeo e o sobre do canal e descartar se disser
  claramente "copyright", "não use", "compre atribuição", "licensing",
  "licencie o uso", ou se o canal for de arquivo licenciado
  (ex.: British Pathé e similares).
- **Resolução do trecho final (regra atualizada 2026-12-09):** baixe o
  trecho escolhido (máx. 7s, só o corte via `--download-sections`)
  priorizando **1080p** (teto máximo) → fallback **720p** → fallback
  **480p** (piso mínimo). **Nunca use 360p** no vídeo final. Para o
  grid de avaliação (`yt_grid.py`), uma cópia leve em até **480p**
  basta só para analisar (e é apagada logo depois).

## Ferramentas e ambiente

- `yt-dlp` NÃO vem instalado no sistema. Venv persistente (não usar /tmp,
  que some no reinício):
  ```
  python3 -m venv ~/workspace/imagine_media/youtube/ytvenv
  ~/workspace/imagine_media/youtube/ytvenv/bin/pip install yt-dlp
  ~/workspace/imagine_media/youtube/ytvenv/bin/yt-dlp --version
  # 2026.12.06 (testado 2026-12-06)
  ```
- O script `scripts/yt_grid.py` já resolve o yt-dlp sozinho: usa o do
  PATH, ou o venv acima, ou a variável `YT_DLP`.
- `ffmpeg` 8.x e Pillow 10.x já estão no ambiente. No Mac do usuário a
  fonte do `yt_grid.py` original era Arial Bold do sistema; aqui o script
  adaptado tenta Poppins-Regular (broll) e depois DejaVuSans-Bold.

## Passo 1 — Buscar (yt-dlp search)

```
~/workspace/imagine_media/youtube/ytvenv/bin/yt-dlp --no-warnings \
  --flat-playlist -J "ytsearch10:<termos da busca>"
```

Isso devolve JSON com `entries[]`: `id`, `title`, `duration`, `channel`.
Listar os bons resultados numerados, com título, duração e canal.
Descartar na hora: duração > 20 min, live, e títulos que já denunciam
drone ("imagens aéreas", "aerial", "drone", "vista aérea").

Teste real 2026-12-06, busca `ytsearch5:protesto avenida paulista`:
- `lblyn04YdNE` | Lula na Avenida Paulista: imagens aéreas... | 36s | UOL
- `GEf_Dr-E7ug` | Fim da escala 6x1: Manifestantes ocupam a Avenida Paulista... | 38s
- `9BNkMy1JijE` | Prefeitura de SP limpa pichação após manifestação... | 325s
- `cQYVbeW95go` | Protestos na avenida Paulista terminam em confusão... | 170s
- `ik3KwTrVAZo` | Manifestantes picham e quebram estações de metrô... | 202s

O primeiro já seria descarte pelo título: "imagens aéreas" = drone.

## Passo 2 — Checar descrição, licença e sobre do canal

Metadados de um vídeo:
```
yt-dlp --no-warnings -J --skip-download "https://youtu.be/<ID>"
```
Campos que importam: `title`, `channel`, `uploader`, `duration`,
`license`, `description`. Licença Creative Commons aparece como
`license: "Creative Commons Attribution license (reuse allowed)"`;
licença padrão do YouTube aparece como `license: null` — não é CC,
mas também não é, por si só, uma proibição escrita; a decisão passa
pela descrição e pelo sobre do canal.

Sobre do canal (o comando que o usuário usa no Mac dele):
```
yt-dlp --flat-playlist --dump-single-json "https://youtube.com/@<canal>" \
  | python3 -c "import sys, json; print(json.load(sys.stdin).get('description', ''))"
```

Teste real 2026-12-06, `@RotaAsiatica`:
> Bem vindo ao canal ROTA ASIÁTICA. Nesse canal falamos sobre os países
> asiáticos, bem como sua cultura e questões importantes sobre esses países.
> E-mail para contato: oficial.rotaasiatica@gmail.com

Sinais de descarte na descrição/sobre: "copyright", "não use",
"do not use", "compre atribuição", "licensing", "licence", "todos os
direitos reservados" com aviso de uso, canal de arquivo licenciado
(British Pathé etc.). Anotar o motivo quando descartar, como já se faz
no Pexels.

## Passo 3 — Grid de avaliação (~50 frames)

Script: `scripts/yt_grid.py` (adaptado do `yt_grid.py` original do usuário).

```
python3 scripts/yt_grid.py "https://youtu.be/<ID>" -n 50 --cols 5 -o out/yt
```

- `-n 50 --cols 5` = grid 5x10, 50 frames distribuídos no vídeo todo,
  cada tile com número e timestamp (ex.: `7/50  1m12s`).
- Padrão: baixa cópia leve <= 360p, extrai os frames, monta o grid PNG
  e **apaga o vídeo temporário**. `--keep-video` mantém a cópia.
- Vídeo muito longo: `--mode sections` baixa só fatias de ~1s em volta
  de cada timestamp, em vez do vídeo inteiro.
- `--start` / `--end` restringem a amostragem a um intervalo.
- Saída: `<id>_<n>f_<cols>x<rows>.png` + `.json` com url, título,
  duração, timestamps e caminho do grid.

Teste real 2026-12-06: `lblyn04YdNE`, 36s, `-n 12 --cols 4`:
download 360p de 1,9 MB, grid 4x3, 12 frames. Leitura do grid: os 11
primeiros frames são todos vista aérea da Paulista — drone do início
ao fim — então o vídeo foi descartado pela regra anti-drone, mesmo
sendo o primeiro resultado da busca. É exatamente para isso que o grid
existe: o título já avisava, o grid confirmou.

## Passo 4 — Escolher o trecho (máx. 7s) e montar o grid de escolha

Depois de olhar o grid de ~50 frames, escolher o trecho útil:
anotar início e fim em segundos (ex.: 72s–79s), com o que acontece
nele (quem fala, o que se vê, se tem drone em algum segundo do trecho
— se tiver, encurtar ou descartar).

Baixar só o trecho escolhido, priorizando 1080p → 720p → 480p (nunca 360p), com `download-sections`:
```
yt-dlp -f "bv*[height<=1080][height>=480][ext=mp4]+ba[ext=m4a]/bv*[height<=1080][height>=480]+ba/b[height<=1080][height>=480]" \
  --merge-output-format mp4 \
  --download-sections "*72-79" --force-keyframes-at-cuts \
  -o "trecho.mp4" "https://youtu.be/<ID>"
```

Não é necessário rodar o slow-motion v2 (`scripts/analyze_speed.py`)
em trechos do YouTube — essa verificação vale apenas para vídeos de
stock (Pexels).

## Passo 5 — Grid de escolha para o usuário

O grid de escolha por cena é o mesmo `scripts/make_grids.py` da edição
assistida, com uma diferença: o candidato do YouTube entra com
`kind: "youtube"` e ganha o selo **YOUTUBE** vermelho no canto
superior esquerdo da thumb (play + "YOUTUBE"), ao lado dos selos
VÍDEO (Pexels) e IMAGEM.

Formato por cena: **o trecho do YouTube já cortado (máx. 7s) + 2
melhores opções de stock** (imagem ou vídeo do Pexels/Wikimedia).
O usuário escolhe 1 por cena, como sempre. No JSON do grid:
```json
{"id": "lblyn04YdNE", "dur": "7s @ 1m12s",
 "title": "Protesto na Paulista, multidão no chão",
 "kind": "youtube", "thumb": "s3_yt.jpg",
 "page": "https://youtu.be/lblyn04YdNE?t=72"}
```
(O `dur` fica curto de propósito — `7s @ 1m12s` — porque o cabeçalho
do grid corta textos com mais de 32 caracteres para não invadir a
thumb vizinha. O intervalo completo, 72s–79s, vai no passo 4 e no link
com timestamp.)

## O que NÃO fazer

- Não baixar o vídeo inteiro em 1080p/4K para avaliar — até 480p basta
  para o grid de avaliação (apagado depois); no trecho final (máx. 7s),
  baixe só o recorte priorizando 1080p → 720p → 480p (nunca 360p).
- Não usar mais de 7s por trecho, nem "só mais um pouquinho porque
  o vídeo é bom" — se precisar de mais, corta outro trecho de 7s.
- Não usar drone/aéreo em nenhuma hipótese, nem 1 segundo.
- Não pular a checagem de descrição/sobre do canal.
- Não colocar imagem do YouTube direto no final sem passar pelo
  grid de escolha e pela análise de slow motion.

## Complexidade: vale a pena?

É mais trabalhoso que o Pexels — busca, checagem de licença, grid de
50 frames, corte de trecho, slow motion — e o rendimento é menor:
muito resultado é drone, licenciado ou longo demais. Mas para o caso
de uso dele (acontecimento real específico, discurso, protesto) não
há substituto: o Pexels simplesmente não tem aquela imagem. Então
vale como fonte complementar, só quando a cena pede o real, e com
o funil acima para descartar rápido (título/duração primeiro, grid
depois). O teste do usuário vai dizer se o funil está bom: ele manda
um trecho/caso, a gente roda os passos 1–5 e ele valida.
