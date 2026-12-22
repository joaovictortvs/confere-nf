"""Gera as notas fictícias. Rode `python -m app.exemplos` para recriar ../exemplos."""

from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from app.nfe import digito_verificador

PAPEL = ("11222333000181", "Papelaria Horizonte Ltda (fictícia)")
TECH = ("44555666000172", "Tecno Norte Suprimentos Ltda (fictícia)")


def gerar_chave(cnpj: str, numero: int, ano_mes: str = "2612") -> str:
    base = f"23{ano_mes}{cnpj}55001{numero:09d}1{numero:08d}"
    return base + digito_verificador(base)


def gerar_xml(
    fornecedor: tuple[str, str],
    numero: int,
    itens: list[tuple[str, str, str, str]],
    pedido: str | None,
    total: str | None = None,
    data: str = "2026-12-10",
) -> str:
    """Cada item é (código, descrição, quantidade, preço unitário)."""
    cnpj, nome = fornecedor
    detalhes, soma = [], Decimal(0)
    for n, (codigo, descricao, qtd, preco) in enumerate(itens, 1):
        valor = (Decimal(qtd) * Decimal(preco)).quantize(Decimal("0.01"))
        soma += valor
        x_ped = f"<xPed>{escape(pedido)}</xPed>" if pedido else ""
        detalhes.append(
            f'      <det nItem="{n}"><prod><cProd>{escape(codigo)}</cProd>'
            f"<xProd>{escape(descricao)}</xProd><uCom>UN</uCom><qCom>{qtd}</qCom>"
            f"<vUnCom>{preco}</vUnCom><vProd>{valor}</vProd>{x_ped}</prod></det>"
        )
    corpo = "\n".join(detalhes)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!-- Nota fictícia, sem assinatura e sem valor fiscal. -->
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe>
    <infNFe Id="NFe{gerar_chave(cnpj, numero)}" versao="4.00">
      <ide><mod>55</mod><serie>1</serie><nNF>{numero}</nNF>\
<dhEmi>{data}T09:00:00-03:00</dhEmi><tpAmb>2</tpAmb></ide>
      <emit><CNPJ>{cnpj}</CNPJ><xNome>{escape(nome)}</xNome></emit>
{corpo}
      <total><ICMSTot><vProd>{soma}</vProd><vNF>{total or soma}</vNF></ICMSTot></total>
    </infNFe>
  </NFe>
</nfeProc>
"""


PAPEL_A4 = ("PAP-A4", "Papel A4 75g, caixa com 10 resmas")
CANETA = ("CAN-AZ", "Caneta azul, caixa com 50")
TONER = ("TON-85", "Toner preto 85A")
MOUSE = ("MOU-USB", "Mouse óptico USB")
COMPRA_OK = [(*PAPEL_A4, "20", "250.00"), (*CANETA, "10", "45.00")]

NOTAS = {
    "01_tudo_confere.xml": gerar_xml(PAPEL, 101, COMPRA_OK, "PC-1001"),
    "02_preco_acima.xml": gerar_xml(TECH, 202, [(*TONER, "50", "112.00")], "PC-1002"),
    "03_quantidade_a_mais.xml": gerar_xml(TECH, 203, [(*MOUSE, "100", "32.00")], "PC-1003"),
    "04_duplicada.xml": gerar_xml(PAPEL, 104, COMPRA_OK, "PC-1001", data="2026-12-14"),
    "05_sem_pedido.xml": gerar_xml(PAPEL, 105, [(*CANETA, "30", "45.00")], None),
}


if __name__ == "__main__":
    destino = Path(__file__).resolve().parents[2] / "exemplos"
    destino.mkdir(exist_ok=True)
    for nome_arquivo, xml in NOTAS.items():
        (destino / nome_arquivo).write_text(xml, encoding="utf-8")
        print(nome_arquivo)
