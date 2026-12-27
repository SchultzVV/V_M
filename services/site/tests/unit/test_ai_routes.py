"""Testes do blueprint ai_bp (GET /ai/ e POST /ai/ask), sem banco e sem OpenAI.

Rodam dentro do container `site` (make test-unit) ou com as deps de
requirements-dev.txt instaladas (CI). `_search_products` e `_openai` são
substituídos com monkeypatch para não tocar Postgres nem rede.
"""
import sys
import types
from pathlib import Path

import pytest
from flask import Flask

SITE_DIR = Path(__file__).resolve().parents[2]  # services/site
sys.path.insert(0, str(SITE_DIR))

from routes import ai_routes  # noqa: E402

PRODUTOS = [
    {"title": "Smartphone Galaxy A15", "price": "R$ 999,00", "oldPrice": "R$ 1.199,00"},
    {"title": "Fone Bluetooth", "price": "R$ 99,00", "oldPrice": ""},
]


@pytest.fixture
def client():
    app = Flask(__name__, template_folder=str(SITE_DIR / "templates"))
    app.register_blueprint(ai_routes.ai_bp)
    return app.test_client()


def _fake_openai(answer=None, error=None):
    """Objeto mínimo com a forma de OpenAI().chat.completions.create()."""
    def create(**kwargs):
        if error:
            raise error
        msg = types.SimpleNamespace(content=answer)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])
    completions = types.SimpleNamespace(create=create)
    return types.SimpleNamespace(chat=types.SimpleNamespace(completions=completions))


def test_ask_sem_pergunta_retorna_400(client):
    resp = client.post("/ai/ask", json={})
    assert resp.status_code == 400
    assert "question" in resp.get_json()["error"]


def test_ask_responde_com_produtos_e_resposta_do_llm(client, monkeypatch):
    monkeypatch.setattr(ai_routes, "_search_products", lambda q, limit=6: PRODUTOS)
    monkeypatch.setattr(ai_routes, "_openai", _fake_openai(answer="Temos o Galaxy A15 por R$ 999,00."))
    resp = client.post("/ai/ask", json={"question": "tem smartphone?"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["answer"].startswith("Temos o Galaxy")
    assert [p["title"] for p in body["products"]] == [p["title"] for p in PRODUTOS]


def test_ask_cai_no_fallback_quando_openai_falha(client, monkeypatch):
    monkeypatch.setattr(ai_routes, "_search_products", lambda q, limit=6: PRODUTOS)
    monkeypatch.setattr(ai_routes, "_openai", _fake_openai(error=RuntimeError("sem chave")))
    resp = client.post("/ai/ask", json={"question": "tem smartphone?"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert "Encontrei 2 produto(s)" in body["answer"]
    assert "Smartphone Galaxy A15" in body["answer"]


def test_ask_sem_produtos_diz_que_nao_encontrou(client, monkeypatch):
    monkeypatch.setattr(ai_routes, "_search_products", lambda q, limit=6: [])
    monkeypatch.setattr(ai_routes, "_openai", _fake_openai(error=RuntimeError("sem chave")))
    resp = client.post("/ai/ask", json={"question": "trator agrícola"})
    assert resp.status_code == 200
    assert resp.get_json()["answer"].startswith("Não encontrei")


@pytest.mark.parametrize("pergunta,tag", [
    ("quero um celular barato", "E"),
    ("tem sofá para sala?", "CD"),
    ("vestido de festa", "ME"),
    ("ração para gato", "PET"),
    ("qualquer coisa aleatória", None),
])
def test_detect_tag(pergunta, tag):
    assert ai_routes._detect_tag(pergunta) == tag


def test_build_prompt_lista_produtos_e_preco_antigo():
    prompt = ai_routes._build_prompt("tem smartphone?", PRODUTOS)
    assert "1. Smartphone Galaxy A15 — R$ 999,00 (era R$ 1.199,00)" in prompt
    assert "2. Fone Bluetooth — R$ 99,00" in prompt
    assert "tem smartphone?" in prompt


def test_pagina_do_assistente_renderiza_com_a_nav(client):
    resp = client.get("/ai/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'id="navMenuBtn"' in html
    assert 'class="nav-btn active" href="/ai/"' in html
