from datetime import UTC, datetime, timedelta
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import config
from app.db import get_db
from app.models import Usuario

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/login")


def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def senha_confere(senha: str, senha_hash: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode(), senha_hash.encode())
    except ValueError:  # bcrypt recusa senhas acima de 72 bytes
        return False


def criar_token(usuario: Usuario) -> str:
    expira = datetime.now(UTC) + timedelta(minutes=config.jwt_expira_minutos)
    return jwt.encode({"sub": str(usuario.id), "exp": expira}, config.jwt_secret, "HS256")


def usuario_atual(
    token: Annotated[str, Depends(oauth2)], db: Annotated[Session, Depends(get_db)]
) -> Usuario:
    try:
        dados = jwt.decode(token, config.jwt_secret, ["HS256"], options={"require": ["exp", "sub"]})
        usuario = db.get(Usuario, int(dados["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        usuario = None
    if usuario is None:
        raise HTTPException(401, "Sessão inválida ou expirada", {"WWW-Authenticate": "Bearer"})
    return usuario
