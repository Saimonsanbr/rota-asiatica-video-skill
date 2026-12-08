# Cloudflare Workers AI — Image Generator CLI (`cf-image-cli`)

Sistema leve de geração de imagens via CLI usando **Cloudflare Workers** + **Workers AI** (zero dependências de runtime no `cli.mjs`), usado pela skill **Produzir Vídeos Rota Asiática** no modo `motion_imagem` (geração de assets em fundo verde `#00FF00` para recorte e composição no `mauri`).

> **Importante — Configuração local obrigatória:**
> Este repositório **não** inclui URL de Worker nem credenciais da Cloudflare. Cada usuário ou agente deve autenticar na própria conta Cloudflare usando `wrangler`, fazer o deploy do Worker e configurar `CF_IMAGE_WORKER_URL` localmente.

---

## 1. Arquitetura e Fluxo

```text
[CLI local: cli.mjs]
   │  POST $CF_IMAGE_WORKER_URL
   │  Body JSON: { prompt, model?, width?, height?, steps?, seed? }
   ▼
[Cloudflare Worker: rota-asiatica-image-gen (src/worker.js)]
   │  Binding: env.AI.run(modelId, input)
   ▼
[Workers AI]
   ├─ @cf/black-forest-labs/flux-1-schnell  (1024x1024, retorna { image: "<base64>" })
   └─ @cf/leonardo/lucid-origin             (LxA customizado, até 2500x2500)
   │
   ▼  Resposta binária (image/jpeg ou image/png) + header X-Model-Used
[CLI local: cli.mjs]
   ├─ Converte jpg <-> png localmente se necessário (`sips` no macOS ou `ffmpeg` no Linux/Windows)
   └─ Salva em ./output/<timestamp>-<slug>.<jpg|png>
```

---

## 2. Configuração e Deploy Local (Wrangler)

Pré-requisitos:
- **Node.js 18+**
- Conta na [Cloudflare](https://dash.cloudflare.com/) com **Workers AI** habilitado

Passo a passo (o agente ou o usuário deve executar dentro de `tools/cf-image-cli`):

```bash
cd tools/cf-image-cli

# 1. Autenticar no Wrangler (abre o navegador para login na sua conta Cloudflare)
npx wrangler login

# 2. (Opcional) Ajuste o campo "name" em wrangler.jsonc se desejar outro nome para o Worker

# 3. Fazer deploy do Worker na sua conta Cloudflare
npx wrangler deploy
# Anote a URL retornada, ex.: https://rota-asiatica-image-gen.<seu-subdominio>.workers.dev

# 4. (Altamente recomendado) Proteger o endpoint com uma chave secreta
npx wrangler secret put API_KEY
# Digite um segredo forte quando solicitado

# 5. Criar o arquivo .env local a partir do modelo
cp .env.example .env
```

Edite `tools/cf-image-cli/.env` e preencha:

```env
CF_IMAGE_WORKER_URL=https://rota-asiatica-image-gen.<seu-subdominio>.workers.dev
CF_IMAGE_API_KEY=seu_segredo_aqui
```

> **Dica de segurança:** Nunca versione o arquivo `.env` nem exponha sua `CF_IMAGE_WORKER_URL` sem `API_KEY` em repositórios públicos.

---

## 3. Modelos Suportados pelo Worker

1. **`flux-1-schnell`** (`@cf/black-forest-labs/flux-1-schnell`) — **padrão**
   - Plano gratuito do Workers AI (cota diária de Neurons).
   - Aceita `prompt` (máx. 2048 chars) e `steps` (`1` a `8`, padrão `4`).
   - Gera imagens **`1024x1024`**.
2. **`lucid-origin`** (`@cf/leonardo/lucid-origin`)
   - Selecionado explicitamente via `--model lucid-origin` **ou automaticamente** quando `width` ou `height` forem diferentes de `1024`.
   - Aceita `width` e `height` (`256` a `2500` px), `steps` (`1` a `40`, padrão `15`) e `seed`.
   - Modelo *partner* (verifique o consumo/tarifação na sua conta Cloudflare).

---

## 4. Como Usar a CLI (`cli.mjs`)

### Modo interativo
```bash
node cli.mjs
```

### Modo comando único (usado pelo agente)
```bash
# Quadrada 1:1 em JPG (usa flux-1-schnell)
node cli.mjs "a cozy coffee shop in rain, digital art"

# Asset em fundo verde para recorte no mauri (modo motion_imagem)
node cli.mjs "editorial illustration of a traditional lantern, centered, solid #00FF00 green screen background, no green on subject" --format png --out ./lantern_raw.png

# Vertical 9:16 em PNG (usa lucid-origin automaticamente -> 768x1344)
node cli.mjs "tall cyberpunk neon alley in rain" --ratio 9:16 --format png --steps 10

# Horizontal 16:9 (1344x768)
node cli.mjs "mountain landscape" --ratio 16:9 --out ./paisagem.jpg
```

### Flags disponíveis
- `--ratio`, `--aspect`: `1:1` (`square`), `9:16` (`vertical`), `16:9` (`horizontal`), `4:5`, `3:2`, `2:3`
- `--width`, `--height`: dimensões customizadas em pixels (`256–2500`)
- `--model`: `flux-1-schnell` ou `lucid-origin`
- `--format`: `jpg` (padrão) ou `png`
- `--steps`: passos de difusão (`1–8` no `flux-1-schnell`, `1–40` no `lucid-origin`)
- `--seed`: semente numérica (`lucid-origin`)
- `--out`: caminho do arquivo de saída

---

## 5. Contrato da API do Worker

- **`GET /`** (sem `prompt`): retorna status JSON sem consumir Neurons.
- **`POST /`** (ou `GET /?prompt=...`): envia `{ prompt, model?, width?, height?, steps?, seed? }` e retorna binário `image/jpeg` ou `image/png` + header `X-Model-Used`.
- Se `API_KEY` estiver definida como secret no Worker, o header `Authorization: Bearer <API_KEY>` é obrigatório.
