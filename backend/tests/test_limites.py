from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import config
from app.limites import FalhasDeLogin, LimiteExcedido, reservar_analise
from app.models import AgenteChamada


def tentar(cliente, senha, email="gestor@demo.com"):
    return cliente.post("/api/login", data={"username": email, "password": senha}).status_code


def test_bloqueia_login_apos_cinco_falhas(cliente):
    assert [tentar(cliente, "errada") for _ in range(6)] == [401] * 5 + [429]
    assert tentar(cliente, "demo1234") == 429
    assert tentar(cliente, "demo1234", "analista@demo.com") == 200


def test_login_correto_zera_as_falhas(cliente):
    for _ in range(2):
        assert [tentar(cliente, "errada") for _ in range(4)] == [401] * 4
        assert tentar(cliente, "demo1234") == 200


def test_falhas_expiram():
    falhas = FalhasDeLogin(maximo=1, janela=0)
    falhas.registrar("x")
    falhas.verificar("x")
    assert not falhas._falhas


def test_limite_por_usuario_e_por_dia(db, monkeypatch):
    monkeypatch.setattr(config, "limite_analises_usuario_hora", 2)
    monkeypatch.setattr(config, "limite_analises_dia", 3)
    reservar_analise(db, 1)
    reservar_analise(db, 1)
    with pytest.raises(LimiteExcedido, match="por hora"):
        reservar_analise(db, 1)
    reservar_analise(db, 2)
    with pytest.raises(LimiteExcedido, match="diário"):
        reservar_analise(db, 2)

    for chamada in db.scalars(select(AgenteChamada)):
        chamada.criado_em -= timedelta(days=1, minutes=1)
    db.commit()
    reservar_analise(db, 1)


def test_api_recusa_analise_acima_do_limite(cliente, enviar, entrar, monkeypatch):
    nota = enviar("01_tudo_confere.xml").json()
    monkeypatch.setattr(config, "anthropic_api_key", "falsa")
    monkeypatch.setattr(config, "limite_analises_dia", 0)
    resposta = cliente.post(f"/api/notas/{nota['id']}/analise", headers=entrar())
    assert resposta.status_code == 429
