"""Testa o ciclo do agente com um LLM falso, sem custo e sem rede."""

import json
from types import SimpleNamespace as NS

import pytest

from app import agente
from app.exemplos import NOTAS
from app.nfe import ler_nfe
from app.servico import importar


def uso(nome, **argumentos):
    return NS(type="tool_use", id=f"id_{nome}", name=nome, input=argumentos)


class LLMFalso:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = []
        self.messages = self

    def create(self, **kwargs):
        self.chamadas.append(kwargs | {"messages": list(kwargs["messages"])})
        return NS(content=self.respostas.pop(0))


@pytest.fixture
def nota(db):
    return importar(db, ler_nfe(NOTAS["02_preco_acima.xml"].encode()))


def test_usa_ferramentas_e_registra_passos(db, nota):
    llm = LLMFalso(
        [uso("buscar_pedido", numero="PC-1002"), uso("historico_precos", codigo_produto="TON-85")],
        [
            uso(
                "registrar_recomendacao",
                recomendacao="contestar",
                justificativa="Preço acima do combinado.",
                email_rascunho="Olá",
            )
        ],
    )
    execucao = agente.analisar(db, nota, llm)
    assert execucao.recomendacao == "contestar"
    assert [p["ferramenta"] for p in execucao.passos] == ["buscar_pedido", "historico_precos"]
    resultados = llm.chamadas[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in resultados] == ["id_buscar_pedido", "id_historico_precos"]
    precos = json.loads(resultados[1]["content"])["precos"]
    assert [p["preco_unitario"] for p in precos] == [99.5, 98.0]


def test_trava_impede_aprovar_com_divergencia(db, nota):
    llm = LLMFalso(
        [uso("registrar_recomendacao", recomendacao="aprovar", justificativa="Tudo certo.")]
    )
    execucao = agente.analisar(db, nota, llm)
    assert execucao.recomendacao == "escalar"
    assert execucao.passos[-1]["ferramenta"] == "trava_de_seguranca"


def test_nao_acessa_pedido_de_outro_fornecedor(db, nota):
    assert agente.Consultas(db, nota).executar("buscar_pedido", {"numero": "PC-1001"}) == {
        "encontrado": False
    }


@pytest.mark.parametrize(
    "nome,argumentos",
    [
        ("apagar_tudo", {}),
        ("buscar_pedido", {}),
        ("buscar_pedido", {"numero": 5}),
        ("executar", {"x": "y"}),
    ],
)
def test_chamada_invalida_vira_erro(db, nota, nome, argumentos):
    assert "erro" in agente.Consultas(db, nota).executar(nome, argumentos)


def test_desiste_sem_conclusao(db, nota):
    llm = LLMFalso(*[[NS(type="text", text="hum")] for _ in range(agente.MAX_RODADAS)])
    with pytest.raises(agente.FalhaDoAgente):
        agente.analisar(db, nota, llm)
