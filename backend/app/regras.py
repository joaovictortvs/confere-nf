"""Comparação entre nota, pedido e recebimento.

Funções puras, sem banco e sem IA: todo cálculo de dinheiro acontece aqui.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.nfe import ItemNota

ZERO = Decimal(0)
CENTAVO = Decimal("0.01")
EXIGEM_GESTOR = {"sem_pedido", "sem_recebimento", "fornecedor_divergente"}


@dataclass(frozen=True)
class LinhaPedido:
    quantidade: Decimal
    preco_unitario: Decimal


@dataclass(frozen=True)
class Contexto:
    """O que já se sabe sobre a compra. `pedido=None` significa nota sem pedido."""

    pedido: dict[str, LinhaPedido] | None
    fornecedor_confere: bool = True
    recebido: dict[str, Decimal] = field(default_factory=dict)
    ja_faturado: dict[str, Decimal] = field(default_factory=dict)
    nota_identica: str | None = None


@dataclass(frozen=True)
class Achado:
    tipo: str
    descricao: str
    valor_impacto: Decimal


def moeda(valor: Decimal) -> str:
    texto = f"{valor.quantize(CENTAVO, ROUND_HALF_UP):,.2f}"
    return "R$ " + texto.replace(",", "_").replace(".", ",").replace("_", ".")


def numero(valor: Decimal) -> str:
    return f"{valor.normalize():f}".replace(".", ",")


def comparar(
    itens: list[ItemNota], valor_total: Decimal, ctx: Contexto, tolerancia: Decimal
) -> list[Achado]:
    achados: list[Achado] = []

    def registrar(tipo: str, descricao: str, impacto: Decimal) -> None:
        achados.append(Achado(tipo, descricao, impacto.quantize(CENTAVO, ROUND_HALF_UP)))

    duplicada = (
        f"Mesmos itens, quantidades e preços da nota {ctx.nota_identica}, já lançada"
        if ctx.nota_identica
        else None
    )

    if ctx.pedido is None:
        registrar("sem_pedido", "Nenhum pedido de compra correspondente", valor_total)
        if duplicada:
            registrar("duplicidade", duplicada, valor_total)
        return achados

    if not ctx.fornecedor_confere:
        registrar("fornecedor_divergente", "O pedido pertence a outro fornecedor", valor_total)
        return achados

    soma_itens = sum((i.quantidade * i.preco_unitario for i in itens), ZERO)
    diferenca = valor_total - soma_itens
    if abs(diferenca) > CENTAVO * len(itens):
        registrar(
            "valor_total",
            f"Total da nota ({moeda(valor_total)}) difere da soma dos itens "
            f"({moeda(soma_itens)}). Verifique frete, impostos e descontos",
            max(diferenca, ZERO),
        )

    cobrado: dict[str, Decimal] = defaultdict(lambda: ZERO)
    preco_maximo: dict[str, Decimal] = {}
    for item in itens:
        linha = ctx.pedido.get(item.codigo)
        if linha is None:
            registrar(
                "item_fora_do_pedido",
                f"{item.codigo} não consta no pedido",
                item.quantidade * item.preco_unitario,
            )
            continue
        cobrado[item.codigo] += item.quantidade
        preco_maximo[item.codigo] = max(preco_maximo.get(item.codigo, ZERO), item.preco_unitario)
        if item.preco_unitario > linha.preco_unitario * (1 + tolerancia):
            acrescimo = item.preco_unitario - linha.preco_unitario
            percentual = (
                f" ({numero((acrescimo / linha.preco_unitario * 100).quantize(Decimal('0.1')))}%)"
                if linha.preco_unitario
                else ""
            )
            registrar(
                "preco",
                f"{item.codigo}: cobrado {moeda(item.preco_unitario)}, "
                f"combinado {moeda(linha.preco_unitario)}{percentual}",
                acrescimo * item.quantidade,
            )

    if not ctx.recebido:
        registrar("sem_recebimento", "Nenhum recebimento registrado para o pedido", valor_total)
        return achados

    excessos: list[tuple[str, str, Decimal]] = []
    for codigo, quantidade in cobrado.items():
        recebido = ctx.recebido.get(codigo, ZERO)
        faturado = ctx.ja_faturado.get(codigo, ZERO)
        limite = min(recebido, ctx.pedido[codigo].quantidade)
        disponivel = max(limite - faturado, ZERO)
        if quantidade > disponivel:
            excesso = quantidade - disponivel
            excessos.append(
                (
                    "quantidade",
                    (
                        f"{codigo}: cobradas {numero(quantidade)}, pedidas "
                        f"{numero(ctx.pedido[codigo].quantidade)}, recebidas {numero(recebido)}, "
                        f"já faturadas {numero(faturado)}. Excesso de {numero(excesso)}"
                    ),
                    excesso * preco_maximo[codigo],
                )
            )

    # Notas iguais são legítimas em entregas parciais. Só há duplicidade quando
    # a cobrança também passa do que ainda poderia ser faturado.
    if duplicada and excessos:
        registrar("duplicidade", duplicada, valor_total)
    else:
        for excesso in excessos:
            registrar(*excesso)
    return achados


def recomendar(tipos: set[str]) -> str:
    if not tipos:
        return "aprovar"
    return "escalar" if tipos & EXIGEM_GESTOR else "contestar"
