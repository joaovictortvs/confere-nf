"""Leitura do XML da NF-e. Não valida a assinatura digital nem consulta a SEFAZ."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import ParseError, fromstring

NS = {"n": "http://www.portalfiscal.inf.br/nfe"}


class NFeInvalida(ValueError):
    pass


@dataclass(frozen=True)
class ItemNota:
    codigo: str
    descricao: str
    quantidade: Decimal
    preco_unitario: Decimal


@dataclass(frozen=True)
class NFe:
    chave: str
    numero: str
    cnpj_emitente: str
    data_emissao: date
    valor_total: Decimal
    pedido: str | None
    itens: list[ItemNota]


def digito_verificador(chave43: str) -> str:
    """Módulo 11 com pesos de 2 a 9, da direita para a esquerda."""
    soma = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(chave43)))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


def _texto(no, caminho: str, limite: int) -> str:
    valor = (no.findtext(caminho, namespaces=NS) or "").strip()
    if not valor:
        raise NFeInvalida(f"Campo ausente no XML: {caminho.replace('n:', '')}")
    if len(valor) > limite:
        raise NFeInvalida(f"Campo longo demais no XML: {caminho.replace('n:', '')}")
    return valor


def _decimal(no, caminho: str) -> Decimal:
    try:
        valor = Decimal(_texto(no, caminho, 25))
    except InvalidOperation:
        raise NFeInvalida(f"Número inválido em {caminho.replace('n:', '')}") from None
    if not valor.is_finite() or valor < 0 or valor >= Decimal("1e10"):
        raise NFeInvalida(f"Valor fora do intervalo em {caminho.replace('n:', '')}")
    return valor


def ler_nfe(conteudo: bytes) -> NFe:
    try:
        raiz = fromstring(conteudo)
    except (ParseError, DefusedXmlException, ValueError, LookupError):
        raise NFeInvalida("O arquivo não é um XML válido") from None

    inf = raiz.find(".//n:infNFe", NS)
    if inf is None:
        raise NFeInvalida("O XML não contém uma NF-e")

    chave = inf.get("Id", "").removeprefix("NFe")
    if len(chave) != 44 or not (chave.isascii() and chave.isdigit()):
        raise NFeInvalida("Chave de acesso inválida")
    if digito_verificador(chave[:43]) != chave[43]:
        raise NFeInvalida("Dígito verificador da chave não confere")

    itens, pedidos = [], set()
    for prod in inf.findall("n:det/n:prod", NS):
        quantidade = _decimal(prod, "n:qCom")
        if quantidade == 0:
            raise NFeInvalida("Item com quantidade zero")
        itens.append(
            ItemNota(
                codigo=_texto(prod, "n:cProd", 60),
                descricao=_texto(prod, "n:xProd", 160),
                quantidade=quantidade,
                preco_unitario=_decimal(prod, "n:vUnCom"),
            )
        )
        pedido = (prod.findtext("n:xPed", namespaces=NS) or "").strip()
        if pedido:
            pedidos.add(pedido[:60])
    if not itens:
        raise NFeInvalida("A nota não tem itens")
    if len(pedidos) > 1:
        raise NFeInvalida("Notas com mais de um pedido ainda não são aceitas")

    try:
        emissao = date.fromisoformat(_texto(inf, "n:ide/n:dhEmi", 35)[:10])
    except ValueError as erro:
        if isinstance(erro, NFeInvalida):
            raise
        raise NFeInvalida("Data de emissão inválida") from None

    return NFe(
        chave=chave,
        numero=_texto(inf, "n:ide/n:nNF", 9),
        cnpj_emitente=_texto(inf, "n:emit/n:CNPJ", 14),
        data_emissao=emissao,
        valor_total=_decimal(inf, "n:total/n:ICMSTot/n:vNF"),
        pedido=pedidos.pop() if pedidos else None,
        itens=itens,
    )
