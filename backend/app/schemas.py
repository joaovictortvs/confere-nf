from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


class Saida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UsuarioOut(Saida):
    id: int
    nome: str
    email: str
    perfil: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


class DivergenciaOut(Saida):
    tipo: str
    descricao: str
    valor_impacto: float


class NotaResumo(BaseModel):
    id: int
    numero: str
    fornecedor: str
    pedido: str | None
    data_emissao: date
    valor_total: float
    status: str
    divergencias: int
    tipos_divergencia: list[str]
    valor_divergencia: float


class LinhaComparacao(BaseModel):
    codigo: str
    descricao: str
    qtd_nota: float
    qtd_pedido: float | None
    qtd_recebida: float | None
    preco_nota: float
    preco_pedido: float | None


class ExecucaoOut(Saida):
    id: int
    modelo: str
    recomendacao: str
    justificativa: str
    email_rascunho: str | None
    passos: list[dict[str, Any]]
    criado_em: datetime


class AprovacaoOut(BaseModel):
    usuario: str
    decisao: str
    justificativa: str
    criado_em: datetime


class NotaDetalhe(NotaResumo):
    chave: str
    comparacao: list[LinhaComparacao]
    lista_divergencias: list[DivergenciaOut]
    execucoes: list[ExecucaoOut]
    aprovacoes: list[AprovacaoOut]


class DecisaoIn(BaseModel):
    decisao: Literal["aprovada", "contestada"]
    justificativa: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
    ]


class Indicadores(BaseModel):
    pendentes: int
    pendentes_com_divergencia: int
    valor_em_divergencia: float
    valor_contestado: float
