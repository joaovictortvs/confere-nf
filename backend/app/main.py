import logging
from typing import Annotated, Literal

import anthropic
from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import agente, schemas, servico
from app.config import config
from app.db import get_db
from app.limites import LimiteExcedido, falhas_de_login, reservar_analise
from app.models import Aprovacao, Divergencia, NotaFiscal, Usuario
from app.nfe import NFeInvalida, ler_nfe
from app.seguranca import criar_token, senha_confere, usuario_atual

log = logging.getLogger(__name__)
LIMITE_XML = 1024 * 1024

app = FastAPI(title="Confere NF", docs_url="/api/docs", openapi_url="/api/openapi.json")
DB = Annotated[Session, Depends(get_db)]
Atual = Annotated[Usuario, Depends(usuario_atual)]


@app.exception_handler(LimiteExcedido)
def limite_excedido(_: Request, erro: LimiteExcedido) -> JSONResponse:
    return JSONResponse({"detail": str(erro)}, 429)


def _buscar(db: Session, nota_id: int, bloquear: bool = False) -> NotaFiscal:
    nota = db.get(NotaFiscal, nota_id, with_for_update=bloquear or None)
    if nota is None:
        raise HTTPException(404, "Nota não encontrada")
    return nota


def _resumo(nota: NotaFiscal) -> dict:
    return {
        "id": nota.id,
        "numero": nota.numero,
        "fornecedor": nota.fornecedor.razao_social,
        "pedido": nota.pedido_informado,
        "data_emissao": nota.data_emissao,
        "valor_total": nota.valor_total,
        "status": nota.status,
        "divergencias": len(nota.divergencias),
        "tipos_divergencia": sorted({d.tipo for d in nota.divergencias}),
        "valor_divergencia": sum(d.valor_impacto for d in nota.divergencias),
    }


def _detalhe(nota: NotaFiscal) -> dict:
    pedido = {i.produto.codigo: i for i in nota.pedido.itens} if nota.pedido else {}
    recebido = servico.somar_recebido(nota.pedido) if nota.pedido else {}
    return _resumo(nota) | {
        "chave": nota.chave,
        "comparacao": [
            {
                "codigo": i.codigo,
                "descricao": i.descricao,
                "qtd_nota": i.quantidade,
                "preco_nota": i.preco_unitario,
                "qtd_pedido": pedido[i.codigo].quantidade if i.codigo in pedido else None,
                "preco_pedido": pedido[i.codigo].preco_unitario if i.codigo in pedido else None,
                "qtd_recebida": recebido.get(i.codigo, 0) if i.codigo in pedido else None,
            }
            for i in nota.itens
        ],
        "lista_divergencias": nota.divergencias,
        "execucoes": nota.execucoes,
        "aprovacoes": [
            {
                "usuario": a.usuario.nome,
                "decisao": a.decisao,
                "justificativa": a.justificativa,
                "criado_em": a.criado_em,
            }
            for a in nota.aprovacoes
        ],
    }


@app.get("/api/saude")
def saude() -> dict:
    return {"status": "ok"}


@app.post("/api/login", response_model=schemas.TokenOut)
def login(request: Request, dados: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    email = dados.username.strip().lower()
    origem = f"{request.client.host if request.client else ''}|{email}"
    falhas_de_login.verificar(origem)
    usuario = db.scalar(select(Usuario).where(Usuario.email == email))
    if usuario is None or not senha_confere(dados.password, usuario.senha_hash):
        falhas_de_login.registrar(origem)
        raise HTTPException(401, "E-mail ou senha incorretos")
    falhas_de_login.zerar(origem)
    return {"access_token": criar_token(usuario), "usuario": usuario}


@app.get("/api/eu", response_model=schemas.UsuarioOut)
def eu(usuario: Atual):
    return usuario


@app.get("/api/indicadores", response_model=schemas.Indicadores)
def indicadores(db: DB, _: Atual):
    def soma(status: str):
        return db.scalar(
            select(func.coalesce(func.sum(Divergencia.valor_impacto), 0))
            .join(NotaFiscal, NotaFiscal.id == Divergencia.nota_id)
            .where(NotaFiscal.status == status)
        )

    pendente = NotaFiscal.status == "pendente"
    return {
        "pendentes": db.scalar(select(func.count(NotaFiscal.id)).where(pendente)),
        "pendentes_com_divergencia": db.scalar(
            select(func.count(NotaFiscal.id)).where(pendente, NotaFiscal.divergencias.any())
        ),
        "valor_em_divergencia": soma("pendente"),
        "valor_contestado": soma("contestada"),
    }


@app.get("/api/notas", response_model=list[schemas.NotaResumo])
def listar(db: DB, _: Atual, status: Literal["pendente", "aprovada", "contestada"] | None = None):
    consulta = (
        select(NotaFiscal)
        .options(selectinload(NotaFiscal.fornecedor), selectinload(NotaFiscal.divergencias))
        .order_by(NotaFiscal.id.desc())
        .limit(100)
    )
    if status:
        consulta = consulta.where(NotaFiscal.status == status)
    return [_resumo(n) for n in db.scalars(consulta)]


@app.post("/api/notas", response_model=schemas.NotaDetalhe, status_code=201)
def enviar(arquivo: UploadFile, db: DB, _: Atual):
    conteudo = arquivo.file.read(LIMITE_XML + 1)
    if len(conteudo) > LIMITE_XML:
        raise HTTPException(413, "O arquivo passa de 1 MB")
    try:
        nota = servico.importar(db, ler_nfe(conteudo))
        db.commit()
    except NFeInvalida as erro:
        raise HTTPException(422, str(erro)) from None
    except (servico.NotaJaImportada, IntegrityError):
        db.rollback()
        raise HTTPException(409, "Esta nota já foi importada") from None
    return _detalhe(nota)


@app.get("/api/notas/{nota_id}", response_model=schemas.NotaDetalhe)
def detalhar(nota_id: int, db: DB, _: Atual):
    return _detalhe(_buscar(db, nota_id))


@app.post("/api/notas/{nota_id}/analise", response_model=schemas.ExecucaoOut, status_code=201)
def analisar(nota_id: int, db: DB, usuario: Atual):
    nota = _buscar(db, nota_id)
    if nota.status != "pendente":
        raise HTTPException(409, "Esta nota já foi decidida")
    if config.anthropic_api_key:
        reservar_analise(db, usuario.id)
    try:
        execucao = agente.analisar(db, nota)
    except (anthropic.AnthropicError, agente.FalhaDoAgente):
        log.exception("Falha na análise da nota %s", nota_id)
        raise HTTPException(502, "O agente não conseguiu concluir. Tente novamente") from None
    db.commit()
    db.refresh(execucao)
    return execucao


@app.post("/api/notas/{nota_id}/decisao", response_model=schemas.NotaDetalhe)
def decidir(nota_id: int, dados: schemas.DecisaoIn, db: DB, usuario: Atual):
    nota = _buscar(db, nota_id, bloquear=True)
    if nota.status != "pendente":
        raise HTTPException(409, "Esta nota já foi decidida")
    if dados.decisao == "aprovada" and nota.divergencias and usuario.perfil != "gestor":
        raise HTTPException(403, "Só um gestor pode aprovar notas com divergências")
    nota.status = dados.decisao
    nota.aprovacoes.append(
        Aprovacao(usuario=usuario, decisao=dados.decisao, justificativa=dados.justificativa)
    )
    db.commit()
    db.refresh(nota)
    return _detalhe(nota)
