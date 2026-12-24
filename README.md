# Confere NF

Compara notas fiscais eletrônicas com o pedido de compra e o recebimento antes do pagamento. Um agente de IA investiga as divergências e recomenda uma ação, e uma pessoa decide.

**Stack:** React, TypeScript, FastAPI, SQLAlchemy, MySQL e Docker.

![Uma nota com preço acima do pedido é enviada, analisada e contestada](docs/demonstracao.gif)

## Como rodar

### Pelo navegador, sem instalar nada

[![Abrir no GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/joaovictortvs/confere-nf)

Clique em **Create codespace** e aguarde alguns minutos. Se o site não abrir sozinho, vá na aba **Ports** e abra a porta 8080. O uso conta na cota do Codespaces da sua conta do GitHub, então pare o codespace ao terminar.

### No seu computador

Você precisa do Docker.

1. Copie `.env.example` para `.env`.
2. Preencha `JWT_SECRET` com 32 caracteres ou mais.
3. Rode `docker compose up --build`.
4. Abra http://localhost:8080.

| Usuário de demonstração | Senha | Pode |
|---|---|---|
| analista@demo.com | demo1234 | Contestar notas e aprovar as que conferem |
| gestor@demo.com | demo1234 | Aprovar também notas com divergências |

A documentação da API fica em http://localhost:8000/api/docs.

### Ativar o LLM

Sem `ANTHROPIC_API_KEY`, o agente roda em **modo demonstração**: segue um roteiro fixo e não usa IA. Com a chave no `.env`, o modelo escolhe quais consultas fazer. As chamadas à API são pagas.

## Notas de exemplo

Envie os arquivos da pasta `exemplos` nesta ordem. São fictícios e não têm valor fiscal.

| Arquivo | Situação | Recomendação esperada |
|---|---|---|
| `01_tudo_confere.xml` | Tudo confere | Aprovar |
| `02_preco_acima.xml` | Preço 12% acima do pedido | Contestar |
| `03_quantidade_a_mais.xml` | 100 cobradas, 80 recebidas | Contestar |
| `04_duplicada.xml` | Mesma compra da nota 01 | Contestar |
| `05_sem_pedido.xml` | Sem pedido vinculado | Levar ao gestor |

## Como funciona

```mermaid
flowchart LR
  XML[XML da NF-e] --> Leitura --> Regras[Regras em Python] --> Divergencias[Divergências]
  Divergencias --> Agente
  Agente <--> Ferramentas[4 ferramentas de leitura]
  Ferramentas <--> MySQL[(MySQL)]
  Agente --> Recomendacao[Recomendação] --> Pessoa[Decisão humana]
```

| Arquivo | Responsabilidade |
|---|---|
| `backend/app/nfe.py` | Ler e validar o XML |
| `backend/app/regras.py` | Comparar valores e quantidades |
| `backend/app/servico.py` | Buscar os dados usados pelas regras |
| `backend/app/agente.py` | Ferramentas, ciclo do agente e travas |
| `backend/app/limites.py` | Limites de login e de uso do LLM |
| `backend/app/main.py` | Rotas da API |
| `frontend/src/paginas` | Telas |

## Avaliação do agente

São [30 notas fictícias](backend/avaliacao/casos.py) com resposta conhecida: 10 corretas e 20 com problemas. Três têm textos que tentam manipular o agente.

| Modo | Recomendações corretas | Quis aprovar nota com problema |
|---|---|---|
| [Roteiro fixo, sem IA](backend/avaliacao/resultado_roteiro.md) | 27 de 30 | 0 de 20 |
| LLM | ainda não medido | ainda não medido |

O roteiro fixo é a base de comparação. Ele erra três casos que pedem interpretação, como uma diferença no total sem explicação.

```bash
cd backend
python -m avaliacao.executar         # roteiro fixo, sem custo
python -m avaliacao.executar --llm   # modelo real, com chamadas pagas
```

## Decisões técnicas

- **O LLM não faz contas.** Os cálculos usam `Decimal` em funções puras e testadas.
- **O agente só lê e recomenda.** Ele não executa SQL nem aprova notas.
- **O agente só vê o fornecedor da nota.** O filtro é aplicado no servidor.
- **Há uma trava contra erros do modelo.** Se ele sugerir aprovar uma nota com divergência, a recomendação muda para "levar ao gestor".
- **Cada consulta fica registrada**, com argumentos e resultado.
- **O uso é limitado.** Cinco senhas erradas bloqueiam novas tentativas por 5 minutos. As análises com LLM têm limite por usuário e por dia.

## Desenvolvimento sem Docker

Com um MySQL ativo e o `.env` preenchido:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Em outro terminal:

```bash
cd frontend
npm install
npm run dev
```

Testes do backend: `pytest`. Eles usam SQLite por padrão, ou o MySQL indicado em `TEST_DATABASE_URL`. **As tabelas desse banco são apagadas a cada teste.**

## Limitações

- Não valida a assinatura digital nem consulta a SEFAZ.
- Aceita um pedido por nota.
- Supõe que o fornecedor usa os mesmos códigos de produto do pedido.
- O bloqueio de login fica na memória de um único processo da API.
- As senhas de demonstração são públicas. Troque-as ao usar dados reais.

## Próximos passos

- [ ] Medir o agente com o LLM nas 30 notas
- [ ] Publicar uma demonstração online
- [ ] Associar códigos do fornecedor aos códigos internos
- [ ] Ler notas em PDF
