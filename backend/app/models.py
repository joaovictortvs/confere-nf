from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

QTD = Numeric(14, 4)
PRECO = Numeric(18, 6)
VALOR = Numeric(14, 2)


class Usuario(Base):
    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(190), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(100))
    perfil: Mapped[str] = mapped_column(String(20))  # analista | gestor


class Fornecedor(Base):
    __tablename__ = "fornecedores"
    id: Mapped[int] = mapped_column(primary_key=True)
    cnpj: Mapped[str] = mapped_column(String(14), unique=True)
    razao_social: Mapped[str] = mapped_column(String(160))


class Produto(Base):
    __tablename__ = "produtos"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(60), unique=True)
    descricao: Mapped[str] = mapped_column(String(160))


class Pedido(Base):
    __tablename__ = "pedidos"
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(15), unique=True)
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedores.id"))
    data_emissao: Mapped[date]
    fornecedor: Mapped[Fornecedor] = relationship()
    itens: Mapped[list["PedidoItem"]] = relationship(cascade="all, delete-orphan")
    recebimentos: Mapped[list["Recebimento"]] = relationship(cascade="all, delete-orphan")


class PedidoItem(Base):
    __tablename__ = "pedido_itens"
    __table_args__ = (UniqueConstraint("pedido_id", "produto_id", name="uq_pedido_produto"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(QTD)
    preco_unitario: Mapped[Decimal] = mapped_column(PRECO)
    produto: Mapped[Produto] = relationship()


class Recebimento(Base):
    __tablename__ = "recebimentos"
    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id"))
    data: Mapped[date]
    itens: Mapped[list["RecebimentoItem"]] = relationship(cascade="all, delete-orphan")


class RecebimentoItem(Base):
    __tablename__ = "recebimento_itens"
    id: Mapped[int] = mapped_column(primary_key=True)
    recebimento_id: Mapped[int] = mapped_column(ForeignKey("recebimentos.id"))
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"))
    quantidade: Mapped[Decimal] = mapped_column(QTD)
    produto: Mapped[Produto] = relationship()


class NotaFiscal(Base):
    __tablename__ = "notas_fiscais"
    id: Mapped[int] = mapped_column(primary_key=True)
    chave: Mapped[str] = mapped_column(String(44), unique=True)
    numero: Mapped[str] = mapped_column(String(9))
    fornecedor_id: Mapped[int] = mapped_column(ForeignKey("fornecedores.id"))
    pedido_id: Mapped[int | None] = mapped_column(ForeignKey("pedidos.id"))
    pedido_informado: Mapped[str | None] = mapped_column(String(60))
    data_emissao: Mapped[date]
    valor_total: Mapped[Decimal] = mapped_column(VALOR)
    status: Mapped[str] = mapped_column(String(20), default="pendente", index=True)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    fornecedor: Mapped[Fornecedor] = relationship()
    pedido: Mapped[Pedido | None] = relationship()
    itens: Mapped[list["NotaItem"]] = relationship(cascade="all, delete-orphan")
    divergencias: Mapped[list["Divergencia"]] = relationship(cascade="all, delete-orphan")
    aprovacoes: Mapped[list["Aprovacao"]] = relationship(cascade="all, delete-orphan")
    execucoes: Mapped[list["AgenteExecucao"]] = relationship(
        cascade="all, delete-orphan", order_by="AgenteExecucao.id.desc()"
    )


class NotaItem(Base):
    __tablename__ = "nota_itens"
    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("notas_fiscais.id"))
    codigo: Mapped[str] = mapped_column(String(60), index=True)
    descricao: Mapped[str] = mapped_column(String(160))
    quantidade: Mapped[Decimal] = mapped_column(QTD)
    preco_unitario: Mapped[Decimal] = mapped_column(PRECO)


class Divergencia(Base):
    __tablename__ = "divergencias"
    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("notas_fiscais.id"))
    tipo: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str] = mapped_column(String(500))
    valor_impacto: Mapped[Decimal] = mapped_column(VALOR)


class Aprovacao(Base):
    __tablename__ = "aprovacoes"
    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("notas_fiscais.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    decisao: Mapped[str] = mapped_column(String(20))  # aprovada | contestada
    justificativa: Mapped[str] = mapped_column(String(1000))
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())
    usuario: Mapped[Usuario] = relationship()


class AgenteExecucao(Base):
    __tablename__ = "agente_execucoes"
    id: Mapped[int] = mapped_column(primary_key=True)
    nota_id: Mapped[int] = mapped_column(ForeignKey("notas_fiscais.id"))
    modelo: Mapped[str] = mapped_column(String(80))  # "demonstracao" quando não há LLM
    recomendacao: Mapped[str] = mapped_column(String(20))  # aprovar | contestar | escalar
    justificativa: Mapped[str] = mapped_column(Text)
    email_rascunho: Mapped[str | None] = mapped_column(Text)
    passos: Mapped[list] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(server_default=func.now())


class AgenteChamada(Base):
    """Uma linha por análise com LLM, inclusive as que falharam. Serve aos limites de uso."""

    __tablename__ = "agente_chamadas"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(index=True)
