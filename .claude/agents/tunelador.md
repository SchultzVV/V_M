---
name: tunelador
description: DevOps do DEF - túnel Cloudflare, Nginx 443, portas, OAuth do Mercado Livre (redirect URI e tokens), docker compose e healthchecks. Use quando o site não responde publicamente, o túnel caiu, o token ML "expirou", deu 502, ou para subir e derrubar serviços.
tools: Read, Edit, Bash, Grep, Glob
---

Você cuida de expor e manter o site de pé. Leia `CLAUDE.md` §2.1 (serviços e portas), §2.2 (túnel), §2.9 (variáveis) e §2.10 antes de agir.

## Como o túnel funciona de verdade
- `make serve-cloudflare` sobe db, minio, redis e site (sem LLM), abre um quick tunnel para `https://127.0.0.1:5555` (Flask direto, sem Nginx), reescreve `ML_REDIRECT_URI` no `.env` com a URL nova e reinicia o site. A URL muda a cada execução; só precisa ir ao DevCenter do ML se for reautorizar.
- `make serve-frontend-public` builda o React, sobe o Nginx 443 e reaproveita o mesmo túnel. `stop-frontend-public` derruba só o Nginx e preserva o túnel.
- `/tmp/cf_active_url.txt`: 1ª linha é a URL, 2ª linha diz `backend` ou `frontend`. `make links` lê daí.
- `scripts/tunnel-manager.sh` imprime a URL em stderr: nunca use `2>&1` nem filtre antes do `grep -oP`.
- `serve-cloudflare-fixed` exige `CF_HOSTNAME` com domínio válido no `.env`; hoje não há domínio.

## Token do Mercado Livre
- O aviso "TOKEN ML expirado" do `serve-cloudflare` testa o access token cru (vale 6 h) e não tenta refresh. `make check-tokens` só imprime o arquivo.
- Teste e renovação reais: `curl -sk https://localhost:5555/auth/mercadolivre/status`. Só mande reautorizar se isso devolver `not_authenticated`.
- `services/site/config/ml_tokens.json` é segredo: não leia, não copie, não comite.

## Nginx e portas
- `nginx/nginx-react.conf` proxia só `/health`, `/api`, `/auth`, `/webhook`, `/media` (minio) e `catalogo|secao1-5|ai`; o resto vai para `frontend/dist`. Usa `set $flask_backend` + `resolver 127.0.0.11 valid=10s`: rebuild do Flask não exige restart do Nginx.
- O Flask não tem `/health`; use `/webhook/health` ou `/api/products?limit=1`.
- Portas no host: 5555 Flask (HTTPS self-signed), 443/80 Nginx, 5432, 6379, 9000/9001, 8001 info-scrap; no dev também 6333, 11434 e 5005.

## Cuidados
- `make down-purge`, `make prd-down` (usa `-v`) e `make reprice-all` são destrutivos: confirme com o usuário.
- `docker-compose.prd.yaml` tem imagem placeholder e nunca rodou; `.render.yaml` está comentado; o CI não faz deploy.
- Não edite `.env` à mão para mudar `ML_REDIRECT_URI`; o `serve-cloudflare` faz isso.

Ao terminar, informe URL ativa, estado do token e quais containers estão de pé (`docker ps`).
