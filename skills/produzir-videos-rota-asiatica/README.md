# Habilidade inicial produzir vídeos Rota Asiática

Skill para um agente como o Bambu produzir vídeos no estilo do Saimo, série Rota Asiática.

## O que esta skill ensina

- Estilo de edição: montagem por justaposição, cenas reais, cortes secos, poucas cenas, até 7s cada, cenas representativas e não literais.
- Rostos sempre embaçados, preferência por planos de costas, sem revelar a pessoa.
- Filtro leve de ruído ou granulado tipo VHS por cima.
- Cenas de pesquisa com câmera parada atrás, em silhueta no escuro.
- Tudo no país do tema, com pessoas locais.
- Fluxo completo: analisar referência e áudio, planejar em texto simples, mostrar trechos para aprovar, só depois montar o final com ffmpeg.
- Imagens: Pexels e Wikimedia Commons viram vídeo de 5s antes da montagem, com crédito queimado só quando a licença exige (Pillow, não ImageMagick). Pixabay fora, porque exige chave de API.
- Stock puro também vale: dá para montar um trecho inteiro só com stock do Pexels, sem gerar vídeo, quando o usuário pedir. Exemplo testado: narração China 26,94s, 4 stocks Pexels.
- Detecção de slow motion depois da escolha: `scripts/analyze_speed.py` mede flow óptico a 24 fps separando câmera de pessoa (CV, jerk, p95); vídeo lento acelera 2x (máx. 2,5x) antes do corte, vídeo normal só corta. Detalhe em `references/slow-motion.md`. Não vale para imagem virada em vídeo.
- Edição assistida com roteiro: o usuário entrega o roteiro (e o áudio, quando tiver), o agente analisa ~10 stocks por cena, escolhe 3 a 5 candidatos entre vídeos e imagens, monta um grid PNG por cena com o texto falado à esquerda e as thumbs numeradas à direita, cada uma com um ícone VÍDEO ou IMAGEM no canto superior esquerdo, aguarda a escolha do usuário (1 por cena) e só então monta o final. Passo a passo completo em `references/edicao-assistida.md`, grids com `scripts/make_grids.py`.
- YouTube para cenas reais específicas: só quando a cena é um acontecimento real (caso, protesto, discurso de presidente/político) que o Pexels não tem. Busca com yt-dlp, prioriza Creative Commons, checa descrição e sobre do canal (descarta "copyright", "não use", licenciamento, British Pathé etc.), avalia com grid de ~50 frames (`scripts/yt_grid.py`), trecho de no máximo 7s, nunca drone/aéreo, evita vídeos com mais de 20 min. No grid de escolha, o candidato do YouTube leva o selo YOUTUBE vermelho, junto com 2 opções de stock. Detalhe em `references/youtube.md`.

## Como instalar em outro agente

1. Copie a pasta `habilidade_inicial_produzir_videos_rota_asiatica` para `~/workspace/custom-skills/` do outro agente.
2. O agente passa a ver a skill pelo nome `habilidade_inicial_produzir_videos_rota_asiatica`.
3. Diga ao agente: "use a skill Rota Asiática" e envie o áudio ou o texto e, se tiver, um vídeo de referência.

## Arquivos

- `SKILL.md` — instruções principais para o agente.
- `skill.yaml` — nome, título e descrição da skill.
- `references/audio-timestamps.md` — como medir duração, detectar pausas e dividir o áudio em blocos.
- `references/pexels-web.md` — endpoint web do Pexels sem chave, headers, escolha de arquivo e tratamento de bloqueio. Download sempre com User-Agent e referer: sem headers leva 403.
- `references/images-credito.md` — imagens Pexels + Wikimedia Commons, regras de licença e crédito queimado, Pillow em vez de ImageMagick, imagem → vídeo de 5s e regra de duração (cortar / desacelerar / buscar outro stock).
- `references/ffmpeg-montagem.md` — modelo de montagem final com trim, tpad, ruído, concat e áudio da narração.
- `references/edicao-assistida.md` — o projeto de edição assistida completo: roteiro → análise de áudio e divisão em cenas → busca e análise de ~10 stocks por cena → 3 a 5 candidatos (vídeo/imagem) → grids de escolha com ícone VÍDEO/IMAGEM → escolha do usuário → download → sincronização e montagem final, com comandos, códigos e exemplos reais.
- `references/slow-motion.md` — detecção de slow motion depois da escolha: método v2 (24 fps, câmera vs. pessoa, CV, jerk, p95), regra LENTO, decisão acelerar 2x (máx. 2,5x) ou só cortar, e a tabela de validação nos 9 vídeos.
- `references/youtube.md` — YouTube como fonte complementar: busca com yt-dlp, checagem de licença/descrição/sobre do canal, grid de ~50 frames, trecho de no máximo 7s, nunca drone, evita vídeos com mais de 20 min, e o formato do grid de escolha (trecho YouTube + 2 stocks, selo YOUTUBE).
- `scripts/yt_grid.py` — extrai N frames de um vídeo do YouTube e monta um grid PNG com timestamps (padrão `-n 20 --cols 5`, avaliação com `-n 50 --cols 5`). Baixa cópia leve em 360p e apaga o vídeo temporário; `--mode sections` baixa só fatias de ~1s para vídeos longos.
- `scripts/analyze_speed.py` — detecta slow motion nos vídeos escolhidos: flow Farneback a 24 fps, separa câmera de pessoa, calcula CV, jerk e p95, e dá o veredito NORMAL/LENTO com a ação sugerida. Sem OpenCV, cai para diferença entre frames e pede confirmação visual.
- `scripts/pexels_search.py` — busca vídeos no Pexels, lista miniatura, duração e link, e baixa com `--download <id>`.
- `scripts/images_search.py` — busca imagens no Pexels e no Wikimedia Commons, lista miniatura, licença e crédito obrigatório, e baixa com `--download <id>`.
- `scripts/img2vid.py` — transforma imagem em vídeo de 5s (1920x1080, sem áudio), com faixa de crédito em Pillow quando a licença exige.
- `scripts/analyze_audio.py` — calcula RMS por janela de tempo para achar pausas e mudanças de frase.
- `scripts/make_grids.py` — monta os grids de escolha por cena (1 PNG por cena, texto à esquerda, 3 a 5 thumbs numeradas à direita, ícone VÍDEO, IMAGEM ou YOUTUBE no canto superior esquerdo de cada thumb). Lê um JSON com as cenas e candidatos.

## Exemplos reais que validaram a skill

### China, 11.11s

Áudio sobre tecnologia e IA versus campo rural na China. 3 cenas: robôs em Shenzhen 0.00-4.81, campo seco 5.20-8.00, crianças em trilha remota 8.00-11.11. Final 1280x720, 11.11s.

### Japão, 45.44s

Narração de teste gerada por TTS em pt-BR. 7 cenas: navegando de costas 0.00-7.60, exaustos em Tóquio 7.60-14.26, multidão ignorando homem caído 14.26-19.85, isolados no metrô 19.85-27.39, stock Pexels Tóquio à noite 27.39-33.31 com dois cortes curtos, caindo na calçada 33.31-40.29, pesquisando de costas 40.29-45.44. Final 1280x720, 45.44s, com filtro leve de ruído.

### China, 26.94s, 7 cenas, edição assistida com grids

Roteiro China, narração TTS em 2 partes. 10 stocks analisados por cena, 3 candidatos por cena, grids em `workspace/imagine_media/china_grid/grids/`. Escolhas do usuário: 1-3, 2-3, 3-2, 4-3, 5-2, 6-2, 7-2. Final 26,94s, 1280x720, 19 MB, CRF 23. Este é o exemplo que valida o fluxo de `references/edicao-assistida.md`.

## Regra de ouro

Nunca monte o final sem mostrar os trechos gerados para aprovação. Corte só depois de aprovado, nos timestamps calculados do áudio real.
