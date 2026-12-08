# Guia de Instalação para Agentes de IA (`SETUP_AGENT.md`)

Este documento descreve o passo a passo exato que um agente de IA deve executar para instalar e validar a skill **`produzir-videos-rota-asiatica`** e todas as ferramentas auxiliares (`scripts/`, `mauri` e `cf-image-cli`) na máquina local.

---

## 1. Verificar pré-requisitos

Execute no terminal para checar o que já está instalado:

```bash
python3 --version   # necessário >= 3.12
uv --version        # necessário para tools/mauri
ffmpeg -version     # necessário para montagem e conversão
ffprobe -version    # necessário para análise de áudio/duração
node --version      # necessário >= 18 para tools/cf-image-cli e wrangler
```

Se algum estiver ausente, informe o usuário ou instale pelo gerenciador de pacotes do sistema (`brew` no macOS, `apt` no Ubuntu/Debian).

---

## 2. Instalar a skill no diretório de skills do agente

Copie `skills/produzir-videos-rota-asiatica` para o diretório de skills lido pelo agente. Exemplos comuns:

- **Antigravity / Gemini CLI:** `~/.gemini/config/skills/produzir-videos-rota-asiatica`
- **Outro agente com pasta custom-skills:** `<pasta-de-skills>/produzir-videos-rota-asiatica`

```bash
mkdir -p ~/.gemini/config/skills
cp -R skills/produzir-videos-rota-asiatica ~/.gemini/config/skills/produzir-videos-rota-asiatica
```

> **Dica:** Após instalar, ajuste (se necessário) os caminhos locais em `~/.gemini/config/skills/produzir-videos-rota-asiatica/SKILL.md` apontando para o caminho absoluto onde você clonou `tools/mauri` e `tools/cf-image-cli`, para que em futuras sessões o agente encontre ambas as ferramentas imediatamente.

---

## 3. Instalar o ambiente Python dos scripts da skill

Na raiz do repositório:

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

Validação rápida dos imports:

```bash
.venv/bin/python -c "import PIL, numpy, cv2, yt_dlp; print('OK:', PIL.__version__, numpy.__version__, cv2.__version__)"
```

> **Nota sobre `yt-dlp`:** O script `scripts/yt_grid.py` usa `yt-dlp` do PATH (ou do venv ativo). Ao executar `scripts/yt_grid.py`, rode com `.venv/bin/python` ou adicione `.venv/bin` ao `PATH`.

---

## 4. Instalar e validar o motor de motion graphics (`tools/mauri`)

```bash
cd tools/mauri
uv sync
uv run mauri check examples/01_proporcao.yaml
uv run mauri preview examples/01_proporcao.yaml -o out/test_preview.png --frames 4
```

Se `mauri check` passar sem erros e `out/test_preview.png` for gerado, o `mauri` está pronto.

---

## 5. Configurar e fazer deploy do gerador de imagens (`tools/cf-image-cli`) com Wrangler

> **IMPORTANTE:** Esta etapa precisa ser feita **localmente na conta Cloudflare do usuário**. Nunca reaproveite URLs ou credenciais de terceiros.

```bash
cd tools/cf-image-cli

# 1. Autenticar no Cloudflare (peça ao usuário para concluir o login no navegador se necessário)
npx wrangler login

# 2. Conferir conta ativa
npx wrangler whoami

# 3. Fazer deploy do Worker (usa o binding Workers AI definido em wrangler.jsonc)
npx wrangler deploy
```

Anote a URL publicada retornada pelo `wrangler deploy` (ex.: `https://rota-asiatica-image-gen.<subdominio>.workers.dev`).

Em seguida, proteja o Worker com uma chave secreta (recomendado):

```bash
# Gere uma chave aleatória e configure como secret no Worker
npx wrangler secret put API_KEY
```

Crie `tools/cf-image-cli/.env` (arquivo ignorado pelo git):

```bash
cp .env.example .env
```

Preencha em `tools/cf-image-cli/.env`:

```env
CF_IMAGE_WORKER_URL=https://rota-asiatica-image-gen.<subdominio>.workers.dev
CF_IMAGE_API_KEY=<mesma-chave-configurada-no-wrangler-secret>
```

Teste de verificação (sem consumir Neurons):

```bash
curl -s "$(grep CF_IMAGE_WORKER_URL .env | cut -d= -f2)" \
  -H "Authorization: Bearer $(grep CF_IMAGE_API_KEY .env | cut -d= -f2)"
```

Esperado: JSON com `"status": "ok"` e `"models": ["flux-1-schnell", "lucid-origin"]`.

Teste de geração real (opcional):

```bash
node cli.mjs "minimalist red lantern on solid #00FF00 green screen background" --format png --out ./output/test_lantern.png
```

---

## 6. Checklist final para reportar ao usuário

Antes de encerrar a instalação, confirme todos os itens abaixo:

- [ ] Skill copiada para o diretório de skills do agente e visível como `produzir-videos-rota-asiatica`.
- [ ] `.venv` criado com `Pillow`, `numpy`, `opencv-python-headless` e `yt-dlp` validados.
- [ ] `ffmpeg` e `ffprobe` disponíveis no `PATH`.
- [ ] `tools/mauri` sincronizado com `uv sync` e validado com `uv run mauri check` + `uv run mauri preview`.
- [ ] `tools/cf-image-cli` publicado na conta Cloudflare do usuário via `wrangler deploy`, com `.env` local preenchido e endpoint respondendo `"status": "ok"`.
