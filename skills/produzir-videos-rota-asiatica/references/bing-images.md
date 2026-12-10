# Imagens reais via Bing (`bingimg`)

Ferramenta: `scripts/bingimg/bingimg.py` (Python 3.8+ puro, sem dependências).
Documentação completa da CLI: `scripts/bingimg/README.md`.

## Quando usar

Use o `bingimg` como **fonte complementar para cenas reais e específicas**, principalmente quando:

- O **YouTube** tiver poucos resultados bons ou pouca variedade para um assunto real (notícias, locais específicos, tecnologia, empresas, acontecimentos recentes, figuras públicas ou objetos reais) — evitando repetir o mesmo vídeo várias vezes.
- O **Pexels** for genérico demais e o **Wikimedia Commons** não tiver fotos atualizadas ou variadas o suficiente.

## Como buscar e baixar

Para vídeos horizontais do Rota Asiática (16:9):

```sh
# 1. Listar candidatos sem baixar (para checar URLs e fontes)
python3 scripts/bingimg/bingimg.py search "termo em ingles" --limit 10 --type photo --json

# 2. Baixar candidatos horizontais já filtrados por proporção e resolução real
python3 scripts/bingimg/bingimg.py download "termo em ingles" \
  --limit 6 --aspect 16:9 --min-width 1280 --type photo --outdir ./bing_cands --json
```

Para vídeos verticais (Shorts/Reels):

```sh
python3 scripts/bingimg/bingimg.py download "termo em ingles" \
  --limit 5 --aspect 9:16 --outdir ./bing_cands --json
```

- A ferramenta valida o cabeçalho binário real (JPEG/PNG/WebP/GIF/BMP), respeita rotação EXIF, ignora AVIF/HEIC e deduplica automaticamente.
- Leia o JSON do stdout: `images[].path` traz os caminhos absolutos prontos para inspecionar e jogar no grid.

## Curadoria antes de colocar no grid

Olhe as imagens baixadas (igual aos outros stocks) e **descarte**:

- Imagens com marca d'água (Getty, Shutterstock, Alamy, iStock, Dreamstime, 123RF, etc.).
- Imagens com texto grande de capa de notícia / thumbnail de YouTube / banner promocional.
- Imagens fora do país/contexto do tema ou borradas/baixa qualidade.

## No grid de escolha (`scripts/make_grids.py`)

Use `"kind": "bing"` (gera selo azul **BING IMG** no canto superior esquerdo da thumb) e `"dur": "foto"`.
No campo `"page"`, coloque o `source` retornado pelo JSON do `bingimg`.

## Transformar em vídeo com movimento (`scripts/img2vid.py`)

Toda imagem do Bing **vira vídeo antes da montagem final** (nunca entra estática direto):

```sh
# Foto horizontal: recorte single + movimento Ken Burns ou pan
python3 scripts/img2vid.py foto.jpg --anim zoom-in --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim zoom-out --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim pan-left --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim pan-right --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim pan-up --out cena.mp4
python3 scripts/img2vid.py foto.jpg --anim pan-down --out cena.mp4

# Foto vertical/quadrada num vídeo 16:9: composição duo (fundo desfocado estilo broll)
python3 scripts/img2vid.py foto.jpg --composition duo --anim zoom-in --out cena.mp4
```

- Varie a animação entre cenas seguidas (`zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`) para dar dinamismo e não ficar repetitivo.
- Regra de duração na montagem (mesma das outras imagens): o clipe sai com **5s**; se a cena for menor, corte (`trim`); se for maior (até 7s), desacelere com `setpts` (fator = duração / 5).
- Não rode `scripts/analyze_speed.py` (slow motion) em vídeos gerados a partir de imagem.
