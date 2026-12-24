"""Limites contra tentativa de senha em massa e gasto excessivo com o LLM."""

import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import config
from app.models import AgenteChamada


class LimiteExcedido(Exception):
    pass


class FalhasDeLogin:
    """Conta falhas em memória. Com mais de um processo, troque por Redis ou banco."""

    def __init__(self, maximo: int = 5, janela: float = 300):
        self.maximo = maximo
        self.janela = janela
        self._falhas: dict[str, deque[float]] = defaultdict(deque)

    def _limpar(self) -> None:
        corte = time.monotonic() - self.janela
        for chave in list(self._falhas):
            falhas = self._falhas[chave]
            while falhas and falhas[0] <= corte:
                falhas.popleft()
            if not falhas:
                del self._falhas[chave]

    def verificar(self, chave: str) -> None:
        self._limpar()
        if len(self._falhas.get(chave, ())) >= self.maximo:
            raise LimiteExcedido("Muitas tentativas. Aguarde 5 minutos e tente de novo")

    def registrar(self, chave: str) -> None:
        self._falhas[chave].append(time.monotonic())

    def zerar(self, chave: str) -> None:
        self._falhas.pop(chave, None)


falhas_de_login = FalhasDeLogin()


def reservar_analise(db: Session, usuario_id: int) -> None:
    """Registra a chamada antes de gastar, para que falhas também contem."""
    agora = datetime.now(UTC).replace(tzinfo=None)

    def total(desde: datetime, *filtros) -> int:
        return db.scalar(
            select(func.count(AgenteChamada.id)).where(AgenteChamada.criado_em > desde, *filtros)
        )

    do_usuario = AgenteChamada.usuario_id == usuario_id
    if total(agora - timedelta(hours=1), do_usuario) >= config.limite_analises_usuario_hora:
        raise LimiteExcedido("Você atingiu o limite de análises por hora")
    if total(agora - timedelta(days=1)) >= config.limite_analises_dia:
        raise LimiteExcedido("O limite diário de análises foi atingido")
    db.add(AgenteChamada(usuario_id=usuario_id, criado_em=agora))
    db.commit()
