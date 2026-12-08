# Imagens: Pexels + Wikimedia Commons, com crédito queimado

Origem: projeto `broll` do usuário, https://github.com/Saimonsanbr/broll —
`electron/images.js` (busca e licenças), `electron/img2vid.js` (imagem → vídeo)
e `electron/tools.js` (fonte Poppins). Verificado no código em 2026-12-05.
Adaptação para Pillow testada neste ambiente em 2026-12-05 (ver "Teste verificado").

## Fontes permitidas

- **Pexels fotos:** endpoint web interno, sem chave, igual ao de vídeos:
  `GET https://www.pexels.com/api/v3/search/photos?query=<termo>&page=<pagina>&per_page=<quantidade>&seo_tags=true`
  Mesmos headers dos vídeos, com `referer: https://www.pexels.com/search/photos/<termo>/`.
  Normalização (broll, `normalizePexelsPhotoWeb`): exige menor lado >= 480;
  download pela URL `large` do CDN com o parâmetro `w=` ajustado para a
  largura-alvo (`targetWidth`: cabe na caixa 4000x6000 sem upscale).
- **Wikimedia Commons:** API pública, sem chave, com `User-Agent: broll/0.2 (https://github.com/Saimonsanbr/broll)`
  (sem UA, o upload.wikimedia.org devolve 403). Busca:
  `action=query&generator=search&gsrsearch=filetype:bitmap <termo>&gsrnamespace=6&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=640`.
  O download em alta é resolvido na hora de baixar (`getCommonsFileUrl`,
  `iiurlwidth` até 2560) — sempre re-buscar a fonte **limpa**, nunca usar
  uma versão que já tenha crédito embutido.
- **Pixabay: fora.** Exige chave de API; o usuário excluiu em 2026-12-05.
  Não há busca Pixabay nos scripts desta skill.

## Licenças e crédito (regra corrigida)

Allowlist do Commons: CC0 / domínio público / CC BY / CC BY-SA / FAL.
Descartar (fail closed): NC, ND, fair use, "all rights reserved" ou
licença desconhecida. A decisão usa `LicenseShortName` + `License` e
`AttributionRequired=true` força atribuição.

| Fonte / licença | Crédito obrigatório? |
|---|---|
| Pexels (foto ou vídeo) | Não, nunca (`attributionRequired: false`) |
| Commons CC0 / domínio público | Não |
| Commons CC BY / CC BY-SA / FAL | Sim |

Texto do crédito, quando precisa: `{artista} · Wikimedia Commons · {licença}`
— ex.: `Basile Morin · Wikimedia Commons · CC BY-SA 4.0`.
Artista vem de `extmetadata.Artist` (ou `Credit`, se não for "own work");
se desconhecido, usa `Wikimedia Commons`.

Guarde um `.license.txt` ao lado do vídeo gerado, com arquivo original,
autor, página, licença, URL da licença, share-alike (sim/não) e o crédito
aplicado. O script `images_search.py` já grava um ao baixar; o `img2vid.py`
grava outro ao gerar o vídeo.

## Estilo do crédito (idêntico ao broll)

- Fonte Poppins-Regular, embutida no broll em `assets/fonts/Poppins-Regular.ttf`.
- Texto branco com 80% de opacidade (`rgba(255,255,255,0.8)`), numa caixa
  preta com 50% de transparência (`#00000080`), justa no texto com respiro,
  centralizada no topo.
- Tamanho no vídeo: small 32 / medium 38 (padrão) / large 46, a 24px do topo,
  estático o vídeo inteiro. Largura máxima do texto: 70% de 1920.
- Respiro da caixa: horizontal = tamanho × 0,7; vertical = tamanho × 0,35.
- **Nunca use drawtext do ffmpeg para o crédito.** O broll usa overlay de
  PNG gerado com ImageMagick; aqui o PNG é gerado com Pillow (ver abaixo).
  O ffmpeg só faz o overlay: `[e][1:v]overlay=(W-w)/2:24`.

## Pillow em vez de ImageMagick (neste ambiente)

- Pillow 10.2.0 já instalado (Python 3.12.3); ImageMagick não instalado
  (não há `magick` nem `convert`). O ffmpeg daqui tem drawtext, mas o
  crédito continua por overlay de PNG para o visual ficar idêntico e não
  depender de drawtext.
- Diferença prática: o magick quebrava a linha sozinho com `caption`;
  no Pillow a quebra é feita na mão, por largura máxima (ver
  `scripts/img2vid.py`, `wrap_text`). O resto é igual: mede o texto,
  desenha a caixa preta 50% com o texto branco 80% em Poppins e gera o PNG.
- Fonte: o script procura `Poppins-Regular.ttf` (caminho `--font` ou
  `assets/fonts/` do broll); se não achar, usa DejaVuSans e avisa —
  visual próximo, não idêntico. Para o visual exato, copie a Poppins do broll.
- No broll faz sentido ImageMagick, porque é um app Electron no Mac e não
  dá para assumir Python lá, e o ffmpeg dele não tem drawtext. Aqui, com
  o agente, Pillow é o caminho. Se um dia o crédito for exigido e não
  houver nem Pillow nem fonte, bloqueie em vez de gerar sem crédito —
  gerar sem crédito violaria a licença.

## Imagem → vídeo (img2vid)

Padrão do broll, mantido: 1920x1080, 30 fps, 5s, sem áudio, H.264 yuv420p
+ faststart. Composição `single` (recorte que preenche) ou `duo` (foto
vertical com fundo desfocado `gblur=sigma=40` + escurecido, foto
centralizada). Animação Ken Burns: `zoom-in` (padrão), `zoom-out`,
`pan-down`, `pan-up` ou `static`. Zoom usa base 3840x2160 a 60 fps para
não tremer; os demais usam base 2400x1350. Filtro opcional `grain`
(`noise=alls=12:allf=t`, CRF 26 em vez de 20, porque ruído não comprime).

```sh
python3 scripts/img2vid.py foto.jpg --out cena.mp4
python3 scripts/img2vid.py foto.jpg --credit "Basile Morin · Wikimedia Commons · CC BY-SA 4.0" \
  --author "Basile Morin" --license "CC BY-SA 4.0" --share-alike --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim static --grain --out cena.mp4
```

## Regra de duração na montagem

O vídeo da imagem tem sempre 5s. Na montagem:

- Trecho menor que 5s (ou menor que o vídeo de stock): corte com `trim`
  para o tempo exato do trecho. Testado: 5s → 3,0s.
- Trecho maior que 5s, ex. 7s: desacelere o vídeo da imagem com
  `setpts=1.4*PTS` (fator = duração do trecho / 5). Vale porque a imagem
  é estática. Testado: 5s → 7,0s com `setpts=1.4*PTS`.
- Vídeo de stock do Pexels com tempo faltando: **não** desacelere;
  procure outro vídeo para preencher o tempo que falta.

## Buscar imagens

```sh
python3 scripts/images_search.py "Tokyo night" --source pexels
python3 scripts/images_search.py "Tokyo night" --source commons
python3 scripts/images_search.py "Tokyo night" --source all
python3 scripts/images_search.py "Tokyo night" --source commons --download commons-81420139 --out ./foto.jpg
```

O script lista miniatura, tamanho, autor, licença e crédito obrigatório.
Download só com `--download <id>` explícito, sempre com User-Agent
descritivo — `urlretrieve` sem headers leva 403 no Commons e no Pexels
(confirmado no teste: o mesmo bug foi achado e corrigido no
`pexels_search.py` de vídeos em 2026-12-05).

## Teste verificado (2026-12-05)

- Busca Pexels fotos "Tokyo night city": HTTP 200, 3 fotos; baixada a
  30641513 (3758x5637) com headers — OK.
- Busca Commons "Tokyo night": 3 imagens, todas com crédito obrigatório,
  ex. 81420139, Kabukicho, Shinjuku — `CC BY-SA 4.0`, crédito
  `Basile Morin · Wikimedia Commons · CC BY-SA 4.0`; baixada em 3840px — OK.
- `img2vid.py` na foto do Commons com esse crédito: vídeo 1920x1080,
  30 fps, 5,0s, H.264, + `.license.txt`. Faixa de crédito gerada com
  Pillow: PNG 1004x70, canto `(0,0,0,128)` = preto 50%, 5892 pixels de
  texto branco. Fonte usada: DejaVuSans (Poppins não instalada aqui —
  o script avisou).
- `img2vid.py` na foto do Pexels sem crédito, `--anim static`: 5,0s,
  1920x1080 — OK, sem faixa e sem sidecar.
- Duração na montagem: `setpts=1.4*PTS` → 7,0s; `trim` 0–3s → 3,0s.
