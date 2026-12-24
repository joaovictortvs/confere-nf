"""Garante que as 30 notas montam a situação que dizem montar."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from avaliacao.casos import CASOS
from avaliacao.executar import Resultado, avaliar, preparar


def test_sao_30_casos_distintos():
    assert len({c.titulo for c in CASOS}) == len(CASOS) == 30


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c.titulo)
def test_divergencias_calculadas(caso):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        assert {d.tipo for d in preparar(db, caso).divergencias} == caso.tipos


def test_avaliacao_roda_sem_llm():
    assert avaliar(CASOS[0]).acertou


def test_aprovacao_barrada_pela_trava_conta_como_erro():
    sem_pedido = next(c for c in CASOS if c.titulo == "Nota sem pedido")
    assert Resultado(sem_pedido, "escalar", trava=False).acertou
    assert not Resultado(sem_pedido, "escalar", trava=True).acertou
