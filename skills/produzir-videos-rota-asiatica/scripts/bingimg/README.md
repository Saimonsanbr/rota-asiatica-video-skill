# bingimg

Busca e baixa imagens do Bing em um único arquivo Python, **sem nenhuma dependência**
(só a biblioteca padrão do Python 3.8+). Feito para ser chamado por um agente de IA:
saída JSON no stdout, logs no stderr, caminhos absolutos, códigos de saída claros.

```
bingimg/
├── bingimg.py   # a ferramenta (CLI + API importável)
├── tests.py     # testes offline (+ --live)
└── README.md
```

## Por que não usar as libs prontas

A mais popular (`bing_image_downloader`) fixa um User-Agent de 2012 e hoje o Bing
responde com uma página vazia para ele — a lib baixa 0 imagens. Aqui o UA é moderno,
o parser é validado contra o HTML atual e as imagens são **verificadas de verdade**
(formato e dimensões reais lidas dos bytes, não do nome do arquivo).

---

## Uso rápido

```bash
# listar candidatos (não baixa nada)
python3 bingimg.py search "golden retriever" --limit 10

# baixar 8 fotos boas
python3 bingimg.py download "golden retriever" --limit 8 --outdir images

# 16:9 em Full HD, para vídeo
python3 bingimg.py download "city at night" --limit 6 --aspect 16:9 --min-width 1920 --min-height 1080

# vertical 9:16 (Shorts / Reels / TikTok)
python3 bingimg.py download "coffee shop" --limit 5 --aspect 9:16 --min-height 1600

# várias buscas de uma vez, tudo na mesma pasta
python3 bingimg.py download "sunset" "mountains" "ocean" --limit 4 --flat --outdir assets

# modo máquina (JSON puro no stdout)
python3 bingimg.py download "aurora" --limit 3 --json
```

Saída humana vai para **stderr**; com `--json`, o **stdout** contém só JSON.
Códigos de saída: `0` sucesso, `2` erro de uso/rede, `3` nenhuma imagem encontrada.

---

## Para o seu agente (prompt sugerido)

> Para conseguir imagens, rode:
> `python3 /caminho/bingimg/bingimg.py download "<assunto>" --limit N --aspect 16:9 --outdir <pasta> --json`
> e leia o JSON: `images[].path` são caminhos absolutos já prontos para usar.
> Use `search` antes se quiser escolher manualmente; `aspect` aceita `16:9`, `9:16`,
> `square`, `landscape`, `portrait`.

### Formato do JSON de `download`

```json
{
  "ok": true,
  "outdir": "/Users/você/images",
  "queries": {
    "aurora": {"query": "aurora", "dir": "/Users/você/images/aurora",
                "downloaded": 3, "candidates_checked": 5}
  },
  "requested": 3,
  "downloaded": 3,
  "images": [
    {
      "path": "/Users/você/images/aurora/img_001.jpg",
      "url": "https://.../aurora.jpg",
      "source": "https://site-de-origem/artigo",
      "title": "Aurora Boreal ...",
      "query": "aurora",
      "width": 3840, "height": 2160,
      "format": "jpeg", "bytes": 1843200
    }
  ],
  "rejected": {"low_resolution": 3, "duplicate": 1, "fetch_failed": 2},
  "errors": ["HTTP Error 403: Forbidden"]
}
```

`rejected` explica o que foi descartado (`low_resolution`, `aspect`, `not_an_image`,
`too_big`, `too_small`, `duplicate`, `unsupported_format`, `fetch_failed`, `unsafe_url`).

### API Python

```python
from bingimg import search_images, download_images

hits = search_images("aurora", limit=10)          # [{"url","title","source","md5"}, ...]

result = download_images(
    "aurora",
    outdir="assets/aurora",
    limit=5,
    aspect="16:9",          # ou "9:16", "square", "landscape", "portrait"
    min_width=1920,
    min_height=1080,
    adult="strict",
    workers=6,
)
for img in result["images"]:
    print(img["path"], img["width"], img["height"])
```

---

## Opções

| Opção | Padrão | Para que serve |
|---|---|---|
| `--limit N` | 10 | imagens por busca |
| `--outdir DIR` | `images` | pasta raiz; cada busca vira uma subpasta |
| `--flat` | — | joga todas as buscas direto em `--outdir` |
| `--min-width` / `--min-height` | 0 | descarta imagens pequenas (medidas reais) |
| `--aspect` | — | `16:9`, `9:16`, `4:3`, `square`, `landscape`, `portrait` |
| `--aspect-tolerance` | 0.15 | tolerância relativa do aspecto (0.15 = ±15%) |
| `--type` | — | `photo`, `clipart`, `line`, `transparent`, `gif` |
| `--size` | — | `small`, `medium`, `large` (filtro do próprio Bing) |
| `--bing-aspect` | — | `wide`, `tall`, `square` (filtro do próprio Bing) |
| `--safe` | desligado | filtro adulto estrito do Bing |
| `--max-mb` | 20 | tamanho máximo por imagem |
| `--min-kb` | 2 | descarta arquivos minúsculos (ícones, pixels de rastreio) |
| `--timeout` | 15 | timeout por requisição (s) |
| `--workers` | 6 | downloads em paralelo |
| `--json` | — | JSON no stdout |
| `--quiet` | — | sem logs de progresso |

---

## Como ele evita lixo

1. **Formato e tamanho reais** — lê o cabeçalho binário (JPEG/PNG/GIF/WebP/BMP) e
   obtém largura/altura verdadeiras; HTML ou página de erro nunca é salvo.
2. **Orientação EXIF** — fotos com rotação EXIF 5–8 têm largura/altura corrigidas,
   então o filtro `9:16` não é enganado.
3. **Não entrega AVIF/HEIC** — formatos que muitos editores de vídeo não abrem;
   nem chegam a ser pedidos ao servidor.
4. **Deduplicação dupla** — por `md5` informado pelo Bing e por `sha256` do conteúdo.
   Reruns na mesma pasta não baixam a mesma imagem de novo.
5. **Nunca sobrescreve** — a numeração continua a partir do maior índice existente.
6. **URLs e headers saneados** — caracteres não-ASCII e emojis em URLs/Referer
   (que quebram o `urllib`) são percent-encoded.

## Segurança

- Sem dependências, sem `eval`/`exec`/`subprocess`, sem telemetria.
- Só faz requisições ao `bing.com` (busca) e às URLs de imagem encontradas.
- Recusa links para `localhost`, IPs privados e redirecionamentos para `file://`.
- Limite de tamanho por imagem evita estouro de memória.
- Nomes de arquivo são gerados por você (`img_001.jpg`), nunca vindos da URL —
  sem path traversal.
- `--outdir` é criado se não existir; nada fora dele é apagado.

> Uso responsável: respeite os direitos autorais das imagens e os termos do Bing.
> Para vídeos, prefira conteúdo com licença livre (Wikimedia, Pexels, Unsplash) e
> use `--type photo` para reduzir resultados de baixa qualidade.

## Testes

```bash
python3 tests.py          # offline: parsers, filtros, paths, encoding
python3 tests.py --live   # + uma busca e um download reais
```

## Se parar de funcionar um dia

O Bing pode mudar o HTML. Dois pontos de ajuste:

1. `USER_AGENT` — se a busca voltar 0 resultados, atualize para um Chrome recente
   (ou defina `BINGIMG_UA` no ambiente).
2. `_parse_page()` — o JSON dos resultados fica no atributo `m="..."` de elementos
   `class="iusc"`; se o Bing mudar, é só ajustar o regex e o mapeamento
   (`murl`, `purl`, `t`, `md5`).

Rode `python3 bingimg.py search "teste" --limit 3` para checar rapidamente.
