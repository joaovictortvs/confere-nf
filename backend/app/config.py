from decimal import Decimal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "mysql+pymysql://confere:confere@localhost:3306/confere_nf?charset=utf8mb4"
    # Sem valor padrão de propósito: a API não sobe com um segredo conhecido.
    jwt_secret: str = Field(min_length=32)
    jwt_expira_minutos: int = 480

    # Vazio = modo demonstração, sem chamadas ao LLM.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    # Só valem com o LLM ativo, que é pago.
    limite_analises_usuario_hora: int = 10
    limite_analises_dia: int = 50

    # Aumento de preço aceito sem gerar divergência (0.01 = 1%).
    tolerancia_preco: Decimal = Decimal("0.01")


config = Config()
