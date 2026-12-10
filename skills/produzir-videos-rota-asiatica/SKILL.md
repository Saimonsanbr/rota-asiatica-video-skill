---
name: produzir-videos-rota-asiatica
description: Produz vídeos no estilo Rota Asiática com montagem de cenas representativas, análise de áudio com timestamps, stock do Pexels, imagens do Pexels, Wikimedia Commons (com crédito queimado em Pillow) e Bing Images (bingimg) animadas em vídeo, e montagem final com ffmpeg. Inclui o projeto de edição assistida, que a partir de um roteiro (e áudio, quando houver) analisa ~10 stocks por cena, escolhe 3 a 5 candidatos (vídeo ou imagem), monta grids de escolha com ícone VÍDEO/IMAGEM/BING IMG/YOUTUBE, aguarda a escolha do usuário e só então monta o final. Inclui também YouTube como fonte complementar para cenas reais específicas (protestos, discursos), com trecho de no máximo 7s, nunca drone, e selo YOUTUBE no grid de escolha.
---

# Produzir vídeos Rota Asiática

## Entender o estilo

- Fale com o usuário em português brasileiro e mantenha o tom simples e direto.

- Monte vídeos por justaposição de cenas reais com cortes secos e sem transições suaves.

- Use cenas representativas que tenham relação com a fala sem ilustrar palavra por palavra.

- Limite cada cena a no máximo 7 segundos e use o menor número de cortes que cubra todo o áudio.

- Mantenha todas as cenas no país do tema com pessoas locais e ruas e placas locais.

- Rostos: prefira planos de costas sem revelar a pessoa. Não embaçe
  nem censure os rostos você mesmo — o usuário censura manualmente
  depois. (Regra atualizada 2026-12-05: ele disse que faz essa etapa
  manualmente; a versão antiga desta skill mandava embaçar.)

- Aplique um filtro leve de ruído ou granulado tipo VHS por cima das cenas para um tom mais dramático.

- Deixe a câmera parada atrás da pessoa nas cenas de pesquisa em silhueta no escuro e sem movimento de câmera.

- Mostre os trechos gerados para aprovação antes de montar o vídeo final.

## Edição assistida com roteiro

- Este é o fluxo padrão quando o usuário entrega um roteiro (e talvez
  um áudio já pronto): o agente procura cenas reais em stock — vídeos
  e imagens do Pexels e imagens do Wikimedia Commons —, analisa os
  candidatos, monta um grid de escolha por cena e só monta o vídeo
  final depois de o usuário escolher 1 por cena.
- Leia o passo a passo completo, com os comandos, os códigos e os
  exemplos reais, em `references/edicao-assistida.md` antes de
  começar um projeto assim. O resumo abaixo não substitui esse arquivo.
- Entradas: roteiro em texto e, quando houver, o áudio da narração.
  Sem áudio, gere uma narração de teste com TTS e avise que é teste.
  Se o TTS falhar no meio, divida em partes e junte com ffmpeg
  (o comando está em `references/edicao-assistida.md`).
- Divida o áudio em cenas dinâmicas pela fala (sem cenas longas demais;
  em torno de 3s–5s quando o ritmo pedir, limite máximo de 7s por cena;
  pode fazer mais cortes do mesmo vídeo ou intercalar). Use pausas reais
  (`silencedetect` + `scripts/analyze_audio.py`) e, sem pausa, divida por
  contagem de palavras (2,5 a 3 palavras por segundo).
- **Etapa prévia de prioridades (antes de buscar):** envie a divisão das
  cenas ao usuário marcando em cada uma:
  - **`prioridade: stock`**: fácil de ilustrar em stock (só vai ao YouTube
    se os stocks estiverem fracos).
  - **`prioridade: youtube`**: cena real, histórica ou jornalística —
    busca limitada no YouTube + ~2 de stock (ou Wikimedia Commons /
    **`bingimg`** quando houver pouca variedade no YouTube e precisar de
    imagens reais animadas para não repetir vídeo).
  - **`prioridade: motion`**: estatística, proporção, esquema visual,
    conceito abstrato ou colagem editorial feita com **`mauri`** (e
    **`cf-image-cli`** no modo `motion_imagem`).
  Pergunte se está tudo certo e aguarde confirmação antes de iniciar as
  buscas ou gerar os motions.
- Analise ~10 stocks por cena (ou quantidade enxuta quando já houver bons
  candidatos): baixe a thumb e olhe, uma por uma.
  Decida com os critérios do estilo — país certo, ideia
  representativa sem ilustrar palavra por palavra, pessoas do leste
  asiático quando o tema for China (chinês, tailandês e coreano valem
  com o rosto embaçado; europeu e sul-asiático são descarte), de
  preferência de costas, horizontal 1920x1080, duração que cubra o
  trecho. Diga o motivo quando descartar um candidato.
- Escolha de 3 a 5 candidatos por cena, misturando vídeo e imagem
  quando fizer sentido. Anote ID, tipo, duração, título e página.
- Monte um grid PNG por cena com `scripts/make_grids.py`: texto
  falado à esquerda, thumbs numeradas 1 a 5 à direita, cada uma com
  ID, duração e link. No canto superior esquerdo de cada thumb, um
  ícone desenhado diz se é VÍDEO (triângulo de play) ou IMAGEM
  (moldurinha de foto). Confira o grid lendo o PNG antes de enviar.
- Envie os grids, aguarde a escolha do usuário no formato
  "Cena 1 - 3, Cena 2 - 1, ..." e só então baixe os escolhidos e
  monte o final. Nunca monte antes da escolha.

## Analisar referência e áudio

- Peça o vídeo de referência e o áudio ou o texto quando o usuário não enviar os dois.

- Extraia um frame por segundo do vídeo de referência com ffmpeg e leia os frames para entender os blocos e o contraste.

- Anote a duração a resolução e o ritmo do vídeo de referência antes de propor qualquer cena.

- Meça a duração do áudio com ffprobe e detecte pausas com silencedetect e com a energia por janela de tempo.

- Use a transcrição automática como base e alinhe as frases com as pausas reais do áudio.

- Divida o áudio em blocos de ideia e anote o início e o fim de cada bloco em segundos com duas casas decimais.

- Leia o detalhe de timestamps em references/audio-timestamps.md antes de calcular os cortes.

## Planejar cenas e aprovar

- Proponha o plano em texto simples antes de gerar qualquer vídeo.

- Liste cada cena com o intervalo de tempo a fala correspondente e o que a imagem mostra.

- Cubra o áudio inteiro com poucas cenas e evite criar uma cena nova para cada frase curta. Na edição assistida com roteiro, vale o contrário quando a fala pede: algumas partes exigem mais cenas que outras, e o corte segue a ideia, não a frase (ver `references/edicao-assistida.md`).

- Aguarde a aprovação do usuário e aplique os ajustes que ele pedir sobre enquadramento e contexto local. Na edição assistida, a aprovação é por grid: 3 a 5 candidatos por cena, com ícone VÍDEO ou IMAGEM no canto superior esquerdo de cada thumb, e o usuário escolhe 1 por cena antes de qualquer montagem.

- Guarde as preferências novas do usuário na memória quando ele corrigir o plano.

## Gerar narração de teste

- Gere uma narração de teste com uma só voz quando o usuário pedir só o áudio.

- Use o comando tts com idioma pt-BR e a voz padrão do agente para o teste.

- Salve o áudio com um nome novo em workspace e confira a duração com ffprobe antes de enviar.

- Avise o usuário que a voz pode soar imperfeita em português e ofereça outra voz quando ele pedir.

## Gerar cenas

- Gere no máximo 6 vídeos por mensagem e use um vídeo gerado para cada cena planejada.

- Descreva cada cena com país e cidade e pessoas locais e câmera parada quando o plano pedir câmera parada.

- Inclua no prompt rosto desfocado e sem texto na tela e sem legendas e sem narração.

- Confira cada vídeo gerado com um frame no segundo 3 antes de apresentar para aprovação.

- Apresente os vídeos na ordem das cenas com o intervalo de tempo de cada um.

## Gerar motion graphics (mauri + cf-image-cli)

- Use nas cenas marcadas com **`prioridade: motion`** na etapa inicial
  (dados/proporções, esquemas com ícones, conceitos abstratos ou
  colagens editoriais).
- **Motor (`mauri`):** `/Users/saimosan/.gemini/antigravity/scratch/mauri`
  - Leia `README.md`, `STYLE_GUIDE.md` e os 4 moldes em `examples/`
    (`01_proporcao`, `02_combo_radial`, `03_tamanhos_tag`,
    `04_feminismo_collage`).
  - Em caso de dúvida de propriedades, fontes ou ícones (`builtin:*`),
    rode `uv run mauri schema` dentro da pasta do `mauri`.
- **Regras visuais (`STYLE_GUIDE.md`):**
  - Paleta oficial: `paper_light` (off-white/creme com grid ou
    `scanlines`), `paper_dark_red` (`#681319`), ou `transparent` (overlay).
  - Formas, símbolos e imagens vêm primeiro; texto apenas quando curto e
    pontual (`Oswald-Bold` para destaque, `Montserrat` para legenda/badge).
  - Dois modos: **`motion_puro`** (100% SVG/formas/diagramas) e
    **`motion_imagem`** (PNG recortado sem fundo + câmera viva + texto
    pontual sincronizado com o áudio).
- **Gerador de imagens (`cf-image-cli`):**
  `/Users/saimosan/.gemini/antigravity/scratch/cf-image-cli`
  - Para o modo `motion_imagem`, gere com `node cli.mjs "<prompt>"` em
    fundo verde chapado (`#00FF00`), remova o verde + *despill* em Python
    (`numpy` + `Pillow`) salvando PNG `RGBA` com *tight crop*, e referencie
    no YAML com `type: image`.
- **Fluxo obrigatório por cena de motion:**
  1. Criar o YAML com a `duration` exata da cena e validar com
     `uv run mauri check cena.yaml`.
  2. Gerar o contact-sheet com `uv run mauri preview cena.yaml -o preview.png --frames 6`
     (ou `--smart`) e ler o PNG para conferir layout e texto.
  3. Enviar o preview para o usuário aprovar (junto com os grids das
     demais cenas) antes da montagem final.
  4. Renderizar com `uv run mauri render cena.yaml -o cena_motion.mp4`
     (não precisa rodar `analyze_speed.py` em vídeo do `mauri`) e encaixar
     normalmente na montagem `ffmpeg` (1280x720, 24 fps, `noise=alls=8`).

## Buscar stock no Pexels

- Use stock real do Pexels para cenas complexas de cidade grande como Tóquio à noite.

- Use o endpoint web do Pexels sem chave quando não houver chave oficial disponível.

- Mostre as miniaturas e a duração e o link de cada candidato antes de baixar.

- Baixe só o candidato aprovado e prefira o arquivo horizontal em 1920 por 1080 quando o vídeo final for horizontal.

- Baixe vídeos e fotos sempre com User-Agent e referer, igual à busca: download sem headers leva 403 no Pexels. Os scripts já fazem isso; nunca use `urlretrieve` sem headers.

- Leia o detalhe do endpoint e do tratamento de bloqueio em references/pexels-web.md.

- Rode o script scripts/pexels_search.py para buscar e listar os candidatos com miniatura e duração.

- Para stock de pessoas idosas asiáticas: chinês, tailandês e coreano são intercambiáveis quando o rosto está embaçado ou não aparece, porque o público não diferencia. Pode usar um bom vídeo de "asian elder" mesmo sem ser chinês, desde que não tenha letreiros ou escritos claramente de outro idioma que não o do tema, e nunca use uma pessoa claramente não do leste asiático para esse papel. Descarte e diga o motivo quando descartar um candidato por isso.

- Rostos: não embaçe nem censure você mesmo — o usuário censura os
  rostos manualmente depois. Prefira, na escolha, planos de costas
  ou sem revelar a pessoa.

## Buscar no YouTube (cenas reais, históricas e jornalísticas)

- Use o YouTube para cenas reais específicas, acontecimentos históricos,
  protestos, discursos, temas policiais/jornalísticos ou quando a cena
  pedir na etapa prévia de prioridades (`prioridade: youtube`). Em cenas
  de `prioridade: stock`, só recorra ao YouTube se os stocks estiverem ruins.
- Leia o passo a passo completo em `references/youtube.md` antes de
  começar. O resumo abaixo não substitui esse arquivo.
- Busque com o `yt-dlp` local usando `--cookies-from-browser chrome`, com
  quantidade limitada de tentativas e resultados para não engessar o
  processo.
- **Creative Commons primeiro:** cheque resultados em Creative Commons
  primeiro (`sp=EgIwAQ%3D%3D`); se forem poucos ou ruins (ex.: canais de
  IA), parta para os vídeos normais.
- Canais jornalísticos preferidos (super seguros e com ótimas imagens
  sobre Ásia/China/Japão): **BBC, Reuters, WSJ, New York Times, Al
  Jazeera, South China Morning Post (SCMP), jornais da Austrália**.
  Vídeos do governo chinês também valem (preferencialmente CC, mas não
  obrigatório).
- **Legendas em inglês** (comuns em canais como o SCMP) **não são
  problema** — não descarte nem qualifique como ruim por isso.
- Cheque a descrição do vídeo e o sobre do canal antes de baixar o
  trecho final e descarte se disser "copyright", "não use", "compre
  atribuição", "licensing" ou se for canal de arquivo licenciado
  (British Pathé e similares). Anote o motivo do descarte.
- **No máximo 7s por trecho, em qualquer circunstância.** Se o vídeo
  for muito bom, corte vários trechos de 7s e coloque em sequência ou
  intercalando. **Nunca use drone / imagem aérea, a qualquer custo.**
- Evite vídeos com mais de 20 minutos (demoram para baixar e avaliar).
  Avalie com o grid (`scripts/yt_grid.py -n 35 --cols 5`), que baixa
  cópia leve em até 480p só para análise e apaga o vídeo temporário.
- **Resolução do trecho final (regra atualizada 2026-12-09):** na hora
  de baixar o trecho escolhido (máx. 7s, via `--download-sections`) para
  a montagem final, priorize **1080p** (máximo); se não houver 1080p,
  tente **720p**; se não houver, **480p** (mínimo aceito). **Nunca use
  vídeos em 360p** na montagem final.
- **Não rode slow motion (`scripts/analyze_speed.py`) em vídeos do
  YouTube** — a verificação de slow motion vale só para stock (Pexels).
- No grid de escolha (`scripts/make_grids.py`), o candidato do YouTube
  entra com `kind: "youtube"` e selo **YOUTUBE** vermelho, e o formato
  por cena é: o(s) trecho(s) do YouTube já cortado(s) (máx. 7s) + ~2
  boas opções de stock (imagem ou vídeo). O usuário escolhe 1 por cena.
- Caso não haja `yt-dlp` no PATH, use o venv persistente em
  `~/workspace/imagine_media/youtube/ytvenv`. Não use /tmp.

## Usar imagens (Pexels, Wikimedia Commons e Bing / `bingimg`)

- Use imagens do Pexels, do Wikimedia Commons e do **Bing (`scripts/bingimg/bingimg.py`)** além dos vídeos do Pexels e YouTube, transformando todas em vídeo com movimento antes da montagem final.

- **Quando usar `bingimg` (Bing Images):** especialmente quando não achar bons vídeos no YouTube ou houver pouca variedade para um tema real/específico (notícias, empresas, locais, eventos reais) — em vez de repetir o mesmo vídeo, intercale imagens reais do Bing animadas com efeitos de movimento (`scripts/img2vid.py`). Leia o passo a passo completo em `references/bing-images.md` (e a CLI em `scripts/bingimg/README.md`).
  - Comando padrão horizontal (16:9): `python3 scripts/bingimg/bingimg.py download "<assunto>" --limit 6 --aspect 16:9 --min-width 1280 --type photo --outdir <pasta> --json`
  - Comando vertical (9:16): `python3 scripts/bingimg/bingimg.py download "<assunto>" --limit 5 --aspect 9:16 --outdir <pasta> --json`
  - Descarte imagens com marca d'água (Getty, Shutterstock, Alamy, iStock) ou texto de capa antes de colocar no grid. No grid (`scripts/make_grids.py`), use `kind: "bing"` (selo azul **BING IMG**).

- Pixabay está fora desta skill: o broll até tem Pixabay, mas exige chave de API e o usuário excluiu por ser mais chato. Não busque no Pixabay.

- Mostre a miniatura, o autor, a licença e se o crédito é obrigatório antes de baixar qualquer imagem (no Bing, mostre a miniatura e a fonte `source` no grid). Baixe/use na montagem final só a aprovada.

- Toda imagem vira vídeo antes da montagem final. Nunca entra imagem parada direto no final. O vídeo da imagem tem 5s, 1920x1080, 30 fps, sem áudio, com animação lenta estilo broll (`zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`; `--composition duo` para fotos verticais/quadradas com fundo desfocado). Varie o movimento entre cenas seguidas.

- Rode scripts/images_search.py para buscar imagens e scripts/img2vid.py para transformar a imagem em vídeo. Leia o detalhe completo em references/images-credito.md.

- Crédito queimado, regra corrigida do broll:
  - Pexels, imagem e vídeo: sem crédito nenhum, nunca.
  - Wikimedia Commons: só quando a licença exige. Valem CC0, domínio público, CC BY, CC BY-SA e FAL; NC, ND, fair use, "all rights reserved" ou licença desconhecida são descartados. CC0 e domínio público não precisam de crédito; CC BY, CC BY-SA e FAL precisam.
  - Texto do crédito, quando precisa: "{artista} · Wikimedia Commons · {licença}", por exemplo "Basile Morin · Wikimedia Commons · CC BY-SA 4.0".
  - Estilo igual ao do broll: fonte Poppins-Regular, texto branco com 80% de opacidade, caixa preta com 50% de transparência, justa no texto com respiro, centralizada no topo, tamanho 38 a 24px do topo, estático o vídeo inteiro.
  - Use sempre a imagem limpa, re-buscada no Commons, nunca a versão já creditada, e guarde um `.license.txt` com autor, página, licença e se é share-alike.

- Crédito com Pillow, não com ImageMagick: neste ambiente, Pillow 10.2.0 já está instalado e ImageMagick não está. O script scripts/img2vid.py gera a faixa de crédito com Pillow (quebra a linha na mão, porque o magick fazia isso sozinho com `caption`) e o ffmpeg faz o overlay do PNG, igual ao broll. Não use drawtext do ffmpeg para o crédito. No broll (app Electron no Mac) faz sentido ImageMagick, porque lá não dá para assumir Python e o ffmpeg dele não tem drawtext; aqui, com o agente, Pillow é o caminho.

- Regra de duração para imagem e stock, decidida pelo usuário:
  - Se o trecho for menor que o vídeo da imagem (5s) ou que o vídeo de stock do Pexels, corte para caber no tempo do trecho.
  - Se o trecho for maior que o vídeo da imagem, por exemplo trecho de 7s e vídeo da imagem de 5s, desacelere o vídeo da imagem com `setpts` (fator = duração do trecho / 5; 7s vira `setpts=1.4*PTS`), porque a imagem é estática.
  - Se for vídeo do Pexels e faltar tempo, não desacelere: procure outro vídeo para preencher.

## Detectar slow motion depois da escolha

- Etapa obrigatória do pipeline, depois da escolha do usuário nos
  grids e antes da montagem final. Vale **apenas para vídeo de stock
  baixado (Pexels)**. Nunca vale para vídeos do YouTube nem para imagem
  virada em vídeo — imagem é estática por definição.
- Por quê: slow motion com pessoa é o que mais deixa o vídeo com
  cara de stock amontoado. Vídeo rápido ou acelerado não é problema.
- Rode `scripts/analyze_speed.py` nos vídeos escolhidos (detalhe
  completo em `references/slow-motion.md`). Ele mede, a 24 fps, o
  flow óptico Farneback separando câmera de pessoa (vetor mediano
  do quadro = câmera), mais a variação no tempo (CV e jerk) e o
  pico (p95).
- Regra LENTO, só quando bater tudo junto: CV < 0,25 E jerk/média
  < 0,08 E p95 < 0,6 px/frame E câmera dominando mais de 50% do
  flow. Média baixa sozinha não basta: retrato parado e paisagem
  estática também têm flow baixo e são normais por natureza.
- Decisão: NORMAL — só cortar no tempo do áudio. LENTO — acelerar
  2x (`setpts=PTS/2`), no máximo 2,5x, antes de cortar. Se a fonte
  for curta demais para acelerar e ainda cobrir o trecho, não
  acelera: usa outro pedaço ou outro vídeo.
- Não confie só na média do movimento: a v1 do método media o flow
  a 4 fps no quadro inteiro e errou um vídeo lento de família
  conversando, porque a câmera deslizando inflou a média. O usuário
  corrigiu e a v2 nasceu dessa correção — valide qualquer mudança
  no método contra esse vídeo antes de usar.

## Montar o final com ffmpeg

- Corte cada trecho gerado para a duração exata do bloco de áudio correspondente.

- Para vídeo de imagem (5s): se o trecho for menor, corte; se for maior, desacelere com `setpts` (fator = trecho / 5). Para vídeo de stock do Pexels com tempo faltando, não desacelere: busque outro vídeo para preencher. Veja o modelo em references/ffmpeg-montagem.md.

- Congele o último frame durante as pausas curtas entre blocos com tpad para manter o sincronismo total.

- Normalize todos os trechos para 1280 por 720 e 24 quadros por segundo e formato yuv420p.

- Aplique ruído leve em todos os trechos para unificar o visual antes de concatenar.

- Junte os trechos na ordem do áudio e use só o áudio da narração no arquivo final.

- Leia o modelo completo de montagem em references/ffmpeg-montagem.md antes de rodar o comando.

- Confira a duração final com ffprobe e extraia frames nos pontos de corte antes de entregar.

## Verificar e entregar

- Confira se a duração final é igual à duração do áudio com precisão de centésimos de segundo.

- Confira se cada cena aparece no tempo planejado e se nenhum rosto ficou visível sem desfoque.

- Entregue o vídeo final como anexo na mesma mensagem que confirma os tempos de cada cena.

- Pergunte se o usuário quer trocar alguma cena antes de encerrar o trabalho.

## Available connectors

- Use `muse.connector_search` to find other connectors and `muse.skill_search` to find related skills.

- If nothing here fits, look on the web for a maintained API or MCP server and set it up with [Custom Connectors and MCPs](/opt/muse/skills/custom-connector-setup/SKILL.md), or build a custom connector.

## Websites

- [Pexels](https://www.pexels.com/) for vídeos e fotos livres de cidade e de vida real. Use o endpoint web descrito em references/pexels-web.md para buscar e baixar sem chave oficial.

- [GitHub broll](https://github.com/Saimonsanbr/broll) for o código original que inspirou a busca no Pexels. Leia electron/main.js para ver a lógica de busca e de escolha de arquivo.

## Alternatives for better results

- Prefira stock real quando a cena gerada ficar complexa demais ou com texto estranho na tela.

- Divida um trecho longo em dois trechos de stock com um corte curto quando um só vídeo não cobrir o tempo.

- Ofereça uma versão sem o filtro de ruído quando o usuário quiser comparar o visual limpo com o visual dramático.
