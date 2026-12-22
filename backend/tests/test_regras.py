from decimal import Decimal as D

import pytest

from app.exemplos import NOTAS, PAPEL, gerar_xml
from app.nfe import ItemNota, NFeInvalida, ler_nfe
from app.regras import Contexto, LinhaPedido, comparar


def rodar(qtd="10", preco="100", total=None, **ctx):
    base = {"pedido": {"A": LinhaPedido(D(10), D(100))}, "recebido": {"A": D(10)}}
    itens = [ItemNota("A", "Item", D(qtd), D(preco))]
    valor = D(total) if total else D(qtd) * D(preco)
    achados = comparar(itens, valor, Contexto(**(base | ctx)), D("0.01"))
    return [(a.tipo, a.valor_impacto) for a in achados]


def test_tudo_confere():
    assert rodar() == []


def test_preco_no_limite_da_tolerancia():
    assert rodar(preco="101") == []
    assert rodar(preco="101.01") == [("preco", D("10.10"))]


def test_preco_menor_nao_e_divergencia():
    assert rodar(preco="90") == []


def test_quantidade_acima_do_recebido():
    assert rodar(recebido={"A": D(8)}) == [("quantidade", D("200.00"))]


def test_quantidade_acima_do_pedido_mesmo_que_recebida():
    assert rodar(qtd="12", recebido={"A": D(12)}) == [("quantidade", D("200.00"))]


def test_parcelas_somam_o_que_ja_foi_faturado():
    assert rodar(qtd="5", ja_faturado={"A": D(5)}) == []
    assert rodar(qtd="6", ja_faturado={"A": D(5)}) == [("quantidade", D("100.00"))]


def test_entregas_parciais_iguais_nao_sao_duplicidade():
    assert rodar(qtd="5", ja_faturado={"A": D(5)}, nota_identica="1") == []


def test_duplicidade():
    assert rodar(ja_faturado={"A": D(10)}, nota_identica="1") == [("duplicidade", D("1000.00"))]


def test_total_maior_que_os_itens():
    assert rodar(total="1300") == [("valor_total", D("300.00"))]


def test_situacoes_sem_base_de_comparacao():
    assert rodar(pedido=None)[0][0] == "sem_pedido"
    assert rodar(recebido={})[0][0] == "sem_recebimento"
    assert rodar(fornecedor_confere=False)[0][0] == "fornecedor_divergente"
    assert rodar(pedido={"B": LinhaPedido(D(1), D(1))})[0][0] == "item_fora_do_pedido"


def test_le_xml():
    nota = ler_nfe(NOTAS["01_tudo_confere.xml"].encode())
    assert (nota.numero, nota.pedido, nota.valor_total) == ("101", "PC-1001", D("5450.00"))
    assert len(nota.itens) == 2


@pytest.mark.parametrize(
    "conteudo",
    [
        b"nada",
        b"<a/>",
        b'<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>',
        NOTAS["01_tudo_confere.xml"].replace("<qCom>20</qCom>", "<qCom>-20</qCom>").encode(),
        NOTAS["01_tudo_confere.xml"].replace("<qCom>20</qCom>", "<qCom>NaN</qCom>").encode(),
        NOTAS["01_tudo_confere.xml"].replace('Id="NFe23', 'Id="NFe24').encode(),
        gerar_xml(PAPEL, 1, [], None).encode(),
    ],
)
def test_recusa_xml_invalido(conteudo):
    with pytest.raises(NFeInvalida):
        ler_nfe(conteudo)
