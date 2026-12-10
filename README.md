# Rota Asiática — Skill & Ferramentas de Edição de Vídeo para Agentes de IA

Pacote completo, autossuficiente e pronto para instalação em agentes de IA com toda a **skill de edição de vídeos no estilo Rota Asiática**, seus **scripts Python**, o motor nativo de motion graphics (**`mauri`**) e o gerador de imagens via **Cloudflare Workers AI + Wrangler (`cf-image-cli`)**.

> **Quer que um agente instale tudo automaticamente?**
> Leia [`SETUP_AGENT.md`](SETUP_AGENT.md) ou dê ao seu agente o prompt pronto na seção [Instruções para Agente de IA](#instruções-para-agente-de-ia).

---

## O que está incluído neste repositório

```text
rota-asiatica-video-skill/
├── README.md                                # Documentação geral e instalação
├── SETUP_AGENT.md                           # Passo a passo objetivo para agentes de IA instalarem tudo
├── requirements.txt                         # Dependências Python dos scripts da skill
├── install.sh                               # Script de instalação rápida (macOS / Linux)
├── skills/
│   └── produzir-videos-rota-asiatica/       # A skill completa
│       ├── SKILL.md                         # Instruções principais para o agente
│       ├── skill.yaml                       # Metadados da skill
│       ├── README.md                        # Resumo e histórico de validação
│       ├── references/                      # Guias detalhados de cada etapa do pipeline
│       │   ├── audio-timestamps.md          # Análise de áudio, pausas e divisão em blocos
│       │   ├── bing-images.md               # Busca e curadoria de imagens reais via Bing (bingimg)
│       │   ├── edicao-assistida.md          # Fluxo completo de edição assistida com grids
│       │   ├── ffmpeg-montagem.md           # Montagem final (1280x720, 24fps, tpad, noise, concat)
│       │   ├── images-credito.md            # Pexels + Wikimedia Commons e crédito queimado em Pillow
│       │   ├── pexels-web.md                # Busca e download no Pexels sem chave de API
│       │   ├── slow-motion.md               # Detecção de slow motion v2 (flow óptico Farneback)
│       │   └── youtube.md                   # Busca no YouTube com yt-dlp, CC, grid e regras de corte
│       └── scripts/                         # Ferramentas Python da skill
│           ├── analyze_audio.py             # RMS por janela de tempo para achar pausas
│           ├── analyze_speed.py             # Detector de slow motion (OpenCV + NumPy)
│           ├── bingimg/                     # Busca e download de imagens reais no Bing (Python puro)
│           ├── images_search.py             # Busca de imagens no Pexels e Wikimedia Commons
│           ├── img2vid.py                   # Converte imagem em vídeo 5s (Ken Burns / pan) + crédito Pillow
│           ├── make_grids.py                # Monta grids PNG de escolha com selos VÍDEO/IMAGEM/BING IMG/YOUTUBE
│           ├── pexels_search.py             # Busca e download de vídeos do Pexels
│           └── yt_grid.py                   # Extrai frames do YouTube em grid PNG com timestamps
└── tools/
    ├── mauri/                               # Motor Python de motion graphics (Skia + FFmpeg + uv)
    │   ├── README.md
    │   ├── STYLE_GUIDE.md
    │   ├── pyproject.toml / uv.lock
    │   ├── src/mauri/                       # Código-fonte + fontes Oswald/Montserrat + ícones SVG
    │   ├── examples/                        # Moldes YAML (motion_puro e motion_imagem)
    │   └── assets/                          # Logo, ícones e GIFs de demonstração
    └── cf-image-cli/                        # Gerador de imagens com Cloudflare Workers AI + Wrangler
        ├── README.md                        # Guia de deploy local via Wrangler
        ├── .env.example                     # Modelo de variáveis (CF_IMAGE_WORKER_URL e CF_IMAGE_API_KEY)
        ├── cli.mjs                          # CLI Node.js (zero dependências de runtime)
        ├── wrangler.jsonc                   # Configuração do Worker com binding AI
        └── src/worker.js                    # Código do Worker (flux-1-schnell e lucid-origin)
```

---

## Pré-requisitos do sistema

Instale antes de rodar o setup:

- **Python 3.12+**
- **[`uv`](https://docs.astral.sh/uv/)** (usado pelo motor `mauri`)
- **FFmpeg / ffprobe** (ex.: `brew install ffmpeg` no macOS ou `sudo apt install ffmpeg` no Ubuntu/Debian)
- **Node.js 18+** e `npx` (para o `cf-image-cli` e `wrangler`)
- **Google Chrome** (opcional, usado por `yt-dlp --cookies-from-browser chrome` quando precisar buscar cenas no YouTube)
- **Conta na Cloudflare** com Workers AI habilitado (apenas se for usar `cf-image-cli` para gerar imagens no modo `motion_imagem`)

---

## Instalação Rápida

### 1. Clonar o repositório e rodar o script de setup

```bash
git clone https://github.com/Saimonsanbr/rota-asiatica-video-skill.git
cd rota-asiatica-video-skill
chmod +x install.sh
./install.sh
```

O `install.sh` faz automaticamente:
1. Copia `skills/produzir-videos-rota-asiatica/` para `~/.gemini/config/skills/produzir-videos-rota-asiatica/` (você pode sobrescrever o destino com `SKILL_DEST=/caminho/desejado ./install.sh`).
2. Cria um ambiente virtual `.venv` na raiz do repositório com `Pillow`, `numpy`, `opencv-python-headless` e `yt-dlp`.
3. Executa `uv sync` em `tools/mauri/` para instalar o motor de motion graphics (`skia-python`, `pydantic`, `pyyaml`, etc.).
4. Verifica se `ffmpeg`, `ffprobe`, `node` e `npx` estão disponíveis no sistema.

### 2. Configurar o gerador de imagens (`tools/cf-image-cli`) — **Obrigatório configurar localmente**

> **Atenção:** Por segurança, este repositório **não** contém URL de Worker, Account ID nem chaves de API. O agente ou usuário precisa fazer o deploy do Worker na própria conta Cloudflare usando Wrangler.

```bash
cd tools/cf-image-cli

# 1. Login na sua conta Cloudflare
npx wrangler login

# 2. Deploy do Worker com binding Workers AI
npx wrangler deploy
# Copie a URL publicada (ex.: https://rota-asiatica-image-gen.<seu-subdominio>.workers.dev)

# 3. (Altamente recomendado) Proteger o Worker com uma chave
npx wrangler secret put API_KEY

# 4. Configurar o .env local
cp .env.example .env
# Edite .env e preencha CF_IMAGE_WORKER_URL e CF_IMAGE_API_KEY
```

Teste se está funcionando:

```bash
node cli.mjs "editorial illustration of a red paper lantern, centered, solid #00FF00 green screen background" --format png
```

Mais detalhes em [`tools/cf-image-cli/README.md`](tools/cf-image-cli/README.md).

---

## Como usar cada ferramenta

### Scripts Python da skill (usando o `.venv` criado)

```bash
# Buscar vídeos no Pexels (sem chave de API)
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/pexels_search.py "tokyo street night" -n 10

# Buscar imagens no Pexels e Wikimedia Commons
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/images_search.py "shanghai skyline" --source all

# Converter imagem em vídeo 5s com Ken Burns (e crédito em Pillow quando exigido)
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/img2vid.py foto.jpg saida.mp4 --credit "Autor · Wikimedia Commons · CC BY-SA 4.0"

# Analisar pausas do áudio
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/analyze_audio.py narracao.mp3

# Montar grids PNG de escolha por cena
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/make_grids.py cenas.json --out-dir ./grids

# Detectar slow motion em vídeos de stock escolhidos
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/analyze_speed.py cena1.mp4 cena2.mp4

# Gerar grid de frames de um vídeo do YouTube
.venv/bin/python skills/produzir-videos-rota-asiatica/scripts/yt_grid.py "https://www.youtube.com/watch?v=..." -o yt_grid.png -n 35 --cols 5
```

### Motor de Motion Graphics (`mauri`)

```bash
cd tools/mauri
uv run mauri check examples/01_proporcao.yaml
uv run mauri preview examples/01_proporcao.yaml -o out/preview.png --frames 6
uv run mauri render examples/01_proporcao.yaml -o out/01_proporcao.mp4
uv run mauri schema
```

---

## Instruções para Agente de IA

Você pode copiar e enviar o prompt abaixo para qualquer agente (Antigravity, Claude Code, Codex, etc.) instalar e deixar a skill pronta para uso:

> Clone o repositório `https://github.com/Saimonsanbr/rota-asiatica-video-skill` localmente e siga integralmente o checklist do arquivo `SETUP_AGENT.md` para instalar a skill `produzir-videos-rota-asiatica`, o ambiente Python dos scripts, o motor `mauri` e configurar o `cf-image-cli` com Wrangler na minha conta Cloudflare (me avise quando precisar que eu conclua o login no navegador). Ao final, rode os testes de verificação e me confirme que está tudo pronto para produzir vídeos no estilo Rota Asiática.

---

## Segurança e Dados Sensíveis

- Nenhum segredo, token, Account ID, URL privada de Worker ou arquivo `.env` está incluído neste repositório.
- O `.gitignore` bloqueia automaticamente `.env`, `.dev.vars`, `.wrangler/`, `node_modules/`, `.venv/`, `tools/mauri/out/` e `tools/cf-image-cli/output/`.
- A busca de vídeos/imagens no Pexels e no Wikimedia Commons funciona sem chaves de API. Apenas o `cf-image-cli` requer deploy local na sua conta Cloudflare via Wrangler.
