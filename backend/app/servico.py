"""Consultas ao banco que alimentam as regras."""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import config
from app.models import Divergencia, Fornecedor, NotaFiscal, NotaItem, Pedido
from app.nfe import NFe, NFeInvalida
from app.regras import Contexto, LinhaPedido, comparar


class NotaJaImportada(Exception):
    pass


def somar_recebido(pedido: Pedido) -> dict[str, Decimal]:
    total: dict[str, Decimal] = defaultdict(Decimal)
    for recebimento in pedido.recebimentos:
        for item in recebimento.itens:
            total[item.produto.codigo] += item.quantidade
    return dict(total)


def notas_anteriores(db: Session, nota: NotaFiscal) -> list[NotaFiscal]:
    """Notas do mesmo fornecedor e pedido lançadas antes, exceto as contestadas."""
    consulta = select(NotaFiscal).where(
        NotaFiscal.fornecedor_id == nota.fornecedor_id,
        NotaFiscal.pedido_id == nota.pedido_id
        if nota.pedido_id
        else NotaFiscal.pedido_id.is_(None),
        NotaFiscal.id < nota.id,
        NotaFiscal.status != "contestada",
    )
    return list(db.scalars(consulta.order_by(NotaFiscal.id)))


def _assinatura(nota: NotaFiscal) -> list[tuple]:
    return sorted((i.codigo, i.quantidade, i.preco_unitario) for i in nota.itens)


def nota_identica(nota: NotaFiscal, anteriores: list[NotaFiscal]) -> NotaFiscal | None:
    return next((a for a in anteriores if _assinatura(a) == _assinatura(nota)), None)


def montar_contexto(db: Session, nota: NotaFiscal) -> Contexto:
    anteriores = notas_anteriores(db, nota)
    identica = nota_identica(nota, anteriores)
    if nota.pedido is None:
        return Contexto(pedido=None, nota_identica=identica.numero if identica else None)
    faturado: dict[str, Decimal] = defaultdict(Decimal)
    for anterior in anteriores:
        for item in anterior.itens:
            faturado[item.codigo] += item.quantidade
    return Contexto(
        pedido={
            i.produto.codigo: LinhaPedido(i.quantidade, i.preco_unitario) for i in nota.pedido.itens
        },
        fornecedor_confere=nota.pedido.fornecedor_id == nota.fornecedor_id,
        recebido=somar_recebido(nota.pedido),
        ja_faturado=dict(faturado),
        nota_identica=identica.numero if identica else None,
    )


def importar(db: Session, nfe: NFe) -> NotaFiscal:
    if db.scalar(select(NotaFiscal.id).where(NotaFiscal.chave == nfe.chave)):
        raise NotaJaImportada
    # O bloqueio faz notas do mesmo fornecedor serem comparadas uma de cada vez.
    fornecedor = db.scalar(
        select(Fornecedor).where(Fornecedor.cnpj == nfe.cnpj_emitente).with_for_update()
    )
    if fornecedor is None:
        raise NFeInvalida(f"Fornecedor não cadastrado: CNPJ {nfe.cnpj_emitente}")
    pedido = db.scalar(select(Pedido).where(Pedido.numero == nfe.pedido)) if nfe.pedido else None
    nota = NotaFiscal(
        chave=nfe.chave,
        numero=nfe.numero,
        fornecedor=fornecedor,
        pedido=pedido,
        pedido_informado=nfe.pedido,
        data_emissao=nfe.data_emissao,
        valor_total=nfe.valor_total,
        status="pendente",
        itens=[
            NotaItem(
                codigo=i.codigo,
                descricao=i.descricao,
                quantidade=i.quantidade,
                preco_unitario=i.preco_unitario,
            )
            for i in nfe.itens
        ],
    )
    db.add(nota)
    db.flush()
    db.refresh(nota, ["itens"])  # relê com a precisão gravada no banco
    achados = comparar(
        nfe.itens, nfe.valor_total, montar_contexto(db, nota), config.tolerancia_preco
    )
    nota.divergencias = [
        Divergencia(tipo=a.tipo, descricao=a.descricao, valor_impacto=a.valor_impacto)
        for a in achados
    ]
    return nota
