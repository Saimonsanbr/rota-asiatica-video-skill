# Pexels web sem chave oficial

## Origem

A lógica vem do projeto `broll` do usuário, em https://github.com/Saimonsanbr/broll, arquivo `electron/main.js`, linhas 131 a 168, e `electron/images.js` para fotos. A Pexels pausou a emissão de chaves novas, por isso o app usa o endpoint interno do próprio site.

## Endpoint de vídeos

```
GET https://www.pexels.com/api/v3/search/videos?query=<termo>&page=<pagina>&per_page=<quantidade>&seo_tags=true
```

Exemplo: `query=Tokyo%20night%20city&page=1&per_page=8&seo_tags=true`

## Headers obrigatórios

```
accept: application/json
pexels-client-id: 4faffa81915014bbd90c420f22898950
x-client-type: react
referer: https://www.pexels.com/search/videos/<termo>/
user-agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36
```

Timeout sugerido: 15 segundos.

## Endpoint de fotos

```
GET https://www.pexels.com/api/v3/search/photos?query=<termo>&page=<pagina>&per_page=<quantidade>&seo_tags=true
```

Mesmos headers, com `referer` apontando para `/search/photos/<termo>/`.

## Resposta

A resposta é JSON com `data` como lista. Cada item tem `attributes`:

- `attributes.id` — id do vídeo
- `attributes.duration` — duração em segundos
- `attributes.title` — título
- `attributes.user.first_name` e `last_name` — autor
- `attributes.video.thumbnail.medium` ou `.small` — miniatura para aprovar antes de baixar
- `attributes.video.preview_src` — prévia leve para tocar no hover
- `attributes.video.video_files` — lista de arquivos com `width`, `height`, `file_type` e `link`

## Escolha do arquivo

Função `pickPexelsFile` do `broll`:

- Filtre só `mp4` com `width`, `height` e `link`.
- Qualidade é a menor dimensão, `min(width, height)`.
- Prefira arquivos com menor dimensão entre 360 e 1080, o maior dentro dessa faixa.
- Se nenhum estiver na faixa, pegue o menor acima de 1080.
- Se ainda não houver, pegue o maior disponível.

Para vídeo final horizontal, prefira arquivos com `width > height`, por exemplo 1920x1080.

## Bloqueio e pausa

Se a resposta for 429 ou 403, pare por 90 segundos. O `broll` guarda `pexelsWebCooldownUntil = Date.now() + 90000` e mostra aviso de pausa anti-bloqueio. Não tente de novo em loop.

Entre buscas de providers diferentes, espere 250 ms. Entre downloads em lote, espere 700 ms.

## Download

Baixe com `curl -L -o arquivo.mp4 "<downloadUrl>"` ou com `axios` com `responseType: stream` e timeout de 60 segundos.

A licença Pexels libera uso gratuito comercial e não comercial sem atribuição obrigatória. Mostre autor e link da página original no card de aprovação. Evite b-roll com pessoa reconhecível em contexto sensível ou marca em destaque em vídeo comercial.

## Teste verificado

Em 2026-12-05, com `query=Tokyo night city`, o endpoint retornou HTTP 200 com 3 vídeos na primeira página, incluindo:

- 35291926, 7s, Shibuya Crossing à noite, thumb `https://images.pexels.com/videos/35291926/pexels-photo-35291926.jpeg`
- 18662635, 5s, rua lotada em Tóquio, arquivo HD 1920x1080
- 3619865, 6s, trânsito em Tóquio em timelapse, arquivo HD 1920x1080

Os dois últimos foram usados no projeto Japão, cena 5, com um corte curto no meio.
