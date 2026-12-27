---
name: verificar-site
description: Verifica o catálogo Jinja do DEF de dentro do container site - renderiza páginas pelo test_client do Flask (status, barra de navegação, tracebacks) e tira screenshots com o Playwright da imagem, desktop e mobile. Use depois de qualquer mudança em templates, CSS, rotas que renderizam HTML ou na página de produto, e sempre que o usuário pedir para "ver como ficou", "conferir o site" ou validar visualmente, mesmo sem citar screenshot.
---

# verificar-site

O site Jinja roda no container `site`, com `services/site` montado em `/app` e Playwright + Chromium já instalados. O host não tem as dependências, então a verificação inteira acontece dentro do container e você só copia os PNGs de volta.

## Passos

1. Confira que o container está de pé: `docker ps --format '{{.Names}}' | grep -x site`. Se não estiver, `make serve-cloudflare` (ou peça ao usuário).
2. Rode o script pelo stdin do container (o `-i` é obrigatório, senão o stdin não chega):

```bash
docker exec -i site python - --shots /secao3,/produto --mobile \
  < .claude/skills/verificar-site/scripts/verificar_site.py
```

   Opções:
   - `--pages /catalogo,/secao3` páginas a renderizar (default: `/catalogo`, `/secao1..5`, `/ai/` e o primeiro produto do banco).
   - `--shots /secao3,/produto` páginas para screenshot (default: nenhuma; `/produto` resolve para um id real).
   - `--mobile` fotografa também em 390 px.
   - `--click "#navMenuBtn"` clica no seletor antes de fotografar (abre o painel lateral, por exemplo).
   - `--out /tmp/verificar-site` pasta dos PNGs no container.

3. Leia a saída: uma linha por página com status HTTP, tamanho e checks (`nav` = barra presente, `trace` = traceback no HTML). Exit code 1 se alguma página falhou.
4. Se tirou screenshots, copie para o scratchpad da sessão e abra cada PNG com a ferramenta Read:

```bash
docker cp site:/tmp/verificar-site <scratchpad>/verificar-site
```

5. Conte ao usuário o que viu de fato: o que bateu com o esperado e o que não bateu.

## Como interpretar
- Emojis aparecem como quadrados nos screenshots por falta de fonte no Chromium do container. Não é bug do site.
- `status=500` com `trace=SIM`: o traceback completo está em `docker logs site --since 5m`.
- Produto sem `old_price` não mostra preço riscado; é o esperado.
- A home React (`/` pelo Nginx) não é coberta aqui; ela exige build e Nginx.

## Quando precisar de mais
Para uma interação além de um clique (digitar na busca, navegar por link do painel, conferir um atributo), escreva um script Playwright ad hoc nos mesmos moldes (`ignore_https_errors=True`, base `https://localhost:5000`) e rode do mesmo jeito via stdin.
