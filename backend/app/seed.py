"""Dados fictícios de demonstração. Não use em um ambiente com dados reais."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.exemplos import CANETA, MOUSE, PAPEL, PAPEL_A4, TECH, TONER, gerar_chave
from app.models import (
    Fornecedor,
    NotaFiscal,
    NotaItem,
    Pedido,
    PedidoItem,
    Produto,
    Recebimento,
    RecebimentoItem,
    Usuario,
)
from app.seguranca import gerar_hash

SENHA_DEMO = "demo1234"


def popular(db: Session) -> bool:
    if db.scalar(select(Usuario.id).limit(1)):
        return False

    senha = gerar_hash(SENHA_DEMO)
    db.add_all(
        [
            Usuario(
                nome="Ana Analista", email="analista@demo.com", senha_hash=senha, perfil="analista"
            ),
            Usuario(nome="Gil Gestor", email="gestor@demo.com", senha_hash=senha, perfil="gestor"),
        ]
    )
    papel, tech = (Fornecedor(cnpj=c, razao_social=n) for c, n in (PAPEL, TECH))
    produtos = {
        codigo: Produto(codigo=codigo, descricao=descricao)
        for codigo, descricao in (PAPEL_A4, CANETA, TONER, MOUSE)
    }

    def pedido(numero, fornecedor, dia, itens):
        """Cada item é (código, pedido, preço, recebido)."""
        novo = Pedido(
            numero=numero,
            fornecedor=fornecedor,
            data_emissao=dia,
            itens=[
                PedidoItem(produto=produtos[c], quantidade=Decimal(q), preco_unitario=Decimal(p))
                for c, q, p, _ in itens
            ],
            recebimentos=[
                Recebimento(
                    data=date(dia.year, dia.month, dia.day + 5),
                    itens=[
                        RecebimentoItem(produto=produtos[c], quantidade=Decimal(r))
                        for c, _, _, r in itens
                    ],
                )
            ],
        )
        db.add(novo)
        return novo

    dezembro = date(2026, 12, 1)
    pedido("PC-1001", papel, dezembro, [("PAP-A4", 20, "250.00", 20), ("CAN-AZ", 10, "45.00", 10)])
    pedido("PC-1002", tech, dezembro, [("TON-85", 50, "100.00", 50)])
    pedido("PC-1003", tech, dezembro, [("MOU-USB", 100, "32.00", 80)])

    # Compras antigas, para o agente ter histórico de preços.
    for numero, mes, preco in ((150, 8, "98.00"), (171, 10, "99.50")):
        antigo = pedido(f"PC-0{numero}", tech, date(2026, mes, 3), [("TON-85", 30, preco, 30)])
        db.add(
            NotaFiscal(
                chave=gerar_chave(TECH[0], numero, f"26{mes:02d}"),
                numero=str(numero),
                fornecedor=tech,
                pedido=antigo,
                pedido_informado=antigo.numero,
                data_emissao=date(2026, mes, 9),
                valor_total=30 * Decimal(preco),
                status="aprovada",
                itens=[
                    NotaItem(
                        codigo=TONER[0],
                        descricao=TONER[1],
                        quantidade=30,
                        preco_unitario=Decimal(preco),
                    )
                ],
            )
        )
    db.commit()
    return True


if __name__ == "__main__":
    with SessionLocal() as sessao:
        print("Dados criados" if popular(sessao) else "O banco já tem dados, nada foi alterado")
