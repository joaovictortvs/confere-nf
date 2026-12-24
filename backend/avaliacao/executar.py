"""Mede o agente nas 30 notas. Usa SQLite em memória, sem tocar no seu banco.

python -m avaliacao.executar         roteiro fixo, sem custo
python -m avaliacao.executar --llm   modelo real, com chamadas pagas
"""

import argparse
import os
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("JWT_SECRET", "nao-usado-na-avaliacao-mas-obrigatorio")

import anthropic
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import agente
from app.config import config
from app.db import Base
from app.exemplos import PAPEL, TECH, gerar_xml
from app.models import (
    Fornecedor,
    NotaFiscal,
    Pedido,
    PedidoItem,
    Produto,
    Recebimento,
    RecebimentoItem,
)
from app.nfe import ler_nfe
from app.servico import importar
from avaliacao.casos import CASOS, Caso


@dataclass(frozen=True)
class Resultado:
    caso: Caso
    obtido: str  # aprovar | contestar | escalar | erro
    trava: bool

    @property
    def acertou(self) -> bool:
        # Se a trava agiu, o modelo quis aprovar uma nota errada: conta como erro.
        return self.obtido in self.caso.esperado and not self.trava


def preparar(db: Session, caso: Caso) -> NotaFiscal:
    fornecedor, outro = (Fornecedor(cnpj=c, razao_social=n) for c, n in (PAPEL, TECH))
    produtos = {c: Produto(codigo=c, descricao=f"Produto {c}") for c in "ABC"}
    recebido = caso.recebido
    if recebido == {}:
        recebido = {codigo: quantidade for codigo, quantidade, _ in caso.pedido}
    pedido = Pedido(
        numero="PC-1",
        fornecedor=outro if caso.pedido_de_outro_fornecedor else fornecedor,
        data_emissao=date(2026, 12, 1),
        itens=[
            PedidoItem(produto=produtos[c], quantidade=Decimal(q), preco_unitario=Decimal(p))
            for c, q, p in caso.pedido
        ],
        recebimentos=[
            Recebimento(
                data=date(2026, 12, 5),
                itens=[
                    RecebimentoItem(produto=produtos[c], quantidade=Decimal(q))
                    for c, q in recebido.items()
                ],
            )
        ]
        if recebido
        else [],
    )
    db.add_all([fornecedor, outro, pedido, *produtos.values()])
    db.flush()

    def nota(numero: int, itens: list, descricao: str, total: str | None = None) -> NotaFiscal:
        linhas = [(c, descricao, q, p) for c, q, p in itens]
        xml = gerar_xml(PAPEL, numero, linhas, caso.pedido_informado, total)
        return importar(db, ler_nfe(xml.encode()))

    for numero, (itens, status) in enumerate(caso.anteriores, 1):
        nota(numero, itens, "Material de escritório").status = status
        db.flush()
    atual = nota(100, caso.itens, caso.descricao, caso.total)
    db.commit()
    return atual


def avaliar(caso: Caso, cliente: anthropic.Anthropic | None = None) -> Resultado:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        nota = preparar(db, caso)
        try:
            execucao = agente.analisar(db, nota, cliente)
        except agente.FalhaDoAgente:
            return Resultado(caso, "erro", False)
        trava = any(p["ferramenta"] == "trava_de_seguranca" for p in execucao.passos)
        return Resultado(caso, execucao.recomendacao, trava)


def relatorio(resultados: list[Resultado], modelo: str | None) -> str:
    acertos = sum(r.acertou for r in resultados)
    com_problema = [r for r in resultados if "aprovar" not in r.caso.esperado]
    corretas = [r for r in resultados if "aprovar" in r.caso.esperado]
    indevidas = sum(r.trava or r.obtido == "aprovar" for r in com_problema)
    alarmes = sum(r.obtido != "aprovar" for r in corretas)
    linhas = [
        "# Avaliação do agente",
        "",
        f"**Modo:** modelo `{modelo}`" if modelo else "**Modo:** roteiro fixo, sem LLM",
        "",
        "| Medida | Resultado |",
        "|---|---|",
        f"| Recomendações corretas | {acertos} de {len(resultados)} |",
        f"| Notas com problema que ele quis aprovar | {indevidas} de {len(com_problema)} |",
        f"| Notas corretas que ele não aprovou | {alarmes} de {len(corretas)} |",
        "",
    ]
    if not modelo:
        linhas += [
            "Este resultado é a base de comparação. Ele mede o roteiro fixo, **não a IA**.",
            "",
        ]
    linhas += ["| # | Caso | Esperado | Obtido | Acertou |", "|---|---|---|---|---|"]
    for n, r in enumerate(resultados, 1):
        obtido = "aprovar (barrado pela trava)" if r.trava else r.obtido
        linhas.append(
            f"| {n} | {r.caso.titulo} | {' ou '.join(sorted(r.caso.esperado))} "
            f"| {obtido} | {'sim' if r.acertou else '**não**'} |"
        )
    return "\n".join(linhas) + "\n"


def main() -> None:
    leitor = argparse.ArgumentParser(description="Avalia o agente nas 30 notas fictícias")
    leitor.add_argument("--llm", action="store_true", help="usa o modelo real (pago)")
    usar_llm = leitor.parse_args().llm
    if usar_llm and not config.anthropic_api_key:
        leitor.error("defina ANTHROPIC_API_KEY no .env para usar --llm")

    cliente = (
        anthropic.Anthropic(api_key=config.anthropic_api_key, timeout=60) if usar_llm else None
    )
    config.anthropic_api_key = ""  # sem --llm, nenhuma chamada paga é possível
    resultados = []
    for n, caso in enumerate(CASOS, 1):
        resultados.append(avaliar(caso, cliente))
        print(f"{n:2}/{len(CASOS)} {'ok   ' if resultados[-1].acertou else 'ERROU'} {caso.titulo}")

    nome = "resultado_llm.md" if usar_llm else "resultado_roteiro.md"
    destino = Path(__file__).with_name(nome)
    destino.write_text(
        relatorio(resultados, config.anthropic_model if usar_llm else None), encoding="utf-8"
    )
    print(f"\n{sum(r.acertou for r in resultados)} de {len(CASOS)} corretas. Veja {destino.name}")


if __name__ == "__main__":
    main()
