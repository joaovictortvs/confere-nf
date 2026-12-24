import os

# Precisa vir antes de importar a aplicação. A chave vazia garante que os testes
# nunca chamem a API paga, mesmo que exista um .env.
os.environ["JWT_SECRET"] = "segredo-apenas-para-os-testes-automatizados"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.exemplos import NOTAS
from app.limites import falhas_de_login
from app.main import app
from app.seed import SENHA_DEMO, popular

url = os.environ["DATABASE_URL"]
opcoes = (
    {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
    if url.startswith("sqlite")
    else {}
)
engine = create_engine(url, **opcoes)
Sessao = sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def db():
    # Apaga as tabelas: aponte TEST_DATABASE_URL só para um banco de testes.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Sessao() as sessao:
        popular(sessao)
        yield sessao


@pytest.fixture
def cliente(db):
    def sessao_de_teste():
        with Sessao() as sessao:
            yield sessao

    falhas_de_login._falhas.clear()
    app.dependency_overrides[get_db] = sessao_de_teste
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def entrar(cliente):
    def _entrar(perfil="gestor"):
        resposta = cliente.post(
            "/api/login", data={"username": f"{perfil}@demo.com", "password": SENHA_DEMO}
        )
        assert resposta.status_code == 200
        return {"Authorization": f"Bearer {resposta.json()['access_token']}"}

    return _entrar


@pytest.fixture
def enviar(cliente, entrar):
    def _enviar(xml):
        return cliente.post(
            "/api/notas",
            files={"arquivo": ("nota.xml", NOTAS.get(xml, xml), "text/xml")},
            headers=entrar(),
        )

    return _enviar
