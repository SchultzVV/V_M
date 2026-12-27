"""Verificação do catálogo Jinja do DEF, executada DENTRO do container `site`.

Uso (no host):
    docker exec -i site python - [opções] < .claude/skills/verificar-site/scripts/verificar_site.py

Opções:
    --pages /catalogo,/secao3   páginas a renderizar pelo test_client
                                (default: /catalogo, /secao1..5, /ai/ e o 1º produto)
    --shots /secao3,/produto    páginas para screenshot via Playwright (default: nenhuma)
    --mobile                    também fotografa em 390 px de largura
    --click SELETOR             clica no seletor antes do screenshot (ex.: "#navMenuBtn")
    --out PASTA                 pasta dos PNGs no container (default: /tmp/verificar-site)

Saída: uma linha por página; exit 1 se alguma falhar.
"""
import argparse
import os
import re
import sys

DEFAULT_PAGES = ["/catalogo", "/secao1", "/secao2", "/secao3", "/secao4", "/secao5", "/ai/", "/produto"]
BASE_URL = "https://localhost:5000"


def parse_args():
    p = argparse.ArgumentParser(description="Verifica páginas Jinja do DEF no container site")
    p.add_argument("--pages", default=",".join(DEFAULT_PAGES))
    p.add_argument("--shots", default="")
    p.add_argument("--mobile", action="store_true")
    p.add_argument("--click", default="")
    p.add_argument("--out", default="/tmp/verificar-site")
    return p.parse_args()


def split(csv):
    return [x.strip() for x in csv.split(",") if x.strip()]


def main():
    args = parse_args()
    sys.path.insert(0, "/app")
    from main import app  # conecta no banco; por isso roda no container

    client = app.test_client()
    produto_id = None
    r = client.get("/api/products?limit=1")
    if r.status_code == 200:
        items = (r.get_json() or {}).get("items") or []
        if items:
            produto_id = items[0]["id"]

    def resolve(path):
        if path.rstrip("/") == "/produto":
            return f"/produto/{produto_id}" if produto_id else None
        return path

    falhas = 0
    print(f"{'página':40} {'status':>6} {'bytes':>7}  checks")
    for page in split(args.pages):
        path = resolve(page)
        if path is None:
            print(f"{page:40} {'--':>6} {'':>7}  sem produto no banco")
            continue
        r = client.get(path)
        html = r.get_data(as_text=True)
        nav = 'id="navMenuBtn"' in html
        trace = "Traceback (most recent call last)" in html or r.status_code >= 500
        ok = r.status_code == 200 and not trace
        falhas += 0 if ok else 1
        checks = f"nav={'sim' if nav else 'NÃO'} trace={'SIM' if trace else 'não'}"
        print(f"{path[:40]:40} {r.status_code:>6} {len(html):>7}  {checks}{'' if ok else '  <-- FALHOU'}")

    shots = split(args.shots)
    if shots:
        from playwright.sync_api import sync_playwright
        os.makedirs(args.out, exist_ok=True)
        viewports = [("desktop", 1340, 640)] + ([("mobile", 390, 760)] if args.mobile else [])
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for page in shots:
                path = resolve(page)
                if path is None:
                    print(f"screenshot {page}: sem produto no banco")
                    continue
                for nome, w, h in viewports:
                    pg = browser.new_page(viewport={"width": w, "height": h}, ignore_https_errors=True)
                    pg.goto(BASE_URL + path, wait_until="load", timeout=30000)
                    pg.wait_for_timeout(800)
                    if args.click:
                        pg.click(args.click)
                        pg.wait_for_timeout(400)
                    slug = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") or "raiz"
                    out = os.path.join(args.out, f"{slug}-{nome}.png")
                    pg.screenshot(path=out)
                    pg.close()
                    print(f"screenshot {path} ({nome}): {out}")
            browser.close()
        print(f"\ncopie com: docker cp site:{args.out} <pasta-no-host>")

    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
