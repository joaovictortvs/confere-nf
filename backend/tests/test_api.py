import pytest

from app.exemplos import PAPEL, TONER, gerar_xml

CENARIOS = [
    ("01_tudo_confere.xml", set(), "aprovar"),
    ("02_preco_acima.xml", {"preco"}, "contestar"),
    ("03_quantidade_a_mais.xml", {"quantidade"}, "contestar"),
    ("04_duplicada.xml", {"duplicidade"}, "contestar"),
    ("05_sem_pedido.xml", {"sem_pedido"}, "escalar"),
]


def test_cenarios_de_demonstracao(cliente, enviar, entrar):
    for arquivo, tipos, recomendacao in CENARIOS:
        nota = enviar(arquivo)
        assert nota.status_code == 201, nota.text
        assert {d["tipo"] for d in nota.json()["lista_divergencias"]} == tipos, arquivo
        analise = cliente.post(f"/api/notas/{nota.json()['id']}/analise", headers=entrar())
        assert analise.status_code == 201, analise.text
        assert analise.json()["recomendacao"] == recomendacao
        assert analise.json()["passos"]

    lista = cliente.get("/api/notas?status=pendente", headers=entrar()).json()
    por_numero = {n["numero"]: (n["tipos_divergencia"], n["valor_divergencia"]) for n in lista}
    assert por_numero["202"] == (["preco"], 600)
    assert por_numero["101"] == ([], 0)

    painel = cliente.get("/api/indicadores", headers=entrar()).json()
    assert painel["pendentes"] == 5
    assert painel["pendentes_com_divergencia"] == 4
    # 600 de preço + 640 de quantidade + 5450 duplicada + 1350 sem pedido
    assert painel["valor_em_divergencia"] == 8040


def test_nota_contestada_libera_nova_cobranca(cliente, enviar, entrar):
    primeira = enviar("01_tudo_confere.xml").json()
    cliente.post(
        f"/api/notas/{primeira['id']}/decisao",
        json={"decisao": "contestada", "justificativa": "Emitida por engano"},
        headers=entrar(),
    )
    assert enviar("04_duplicada.xml").json()["lista_divergencias"] == []


def test_recusa_mesmo_arquivo_duas_vezes(enviar):
    assert enviar("01_tudo_confere.xml").status_code == 201
    assert enviar("01_tudo_confere.xml").status_code == 409


def test_pedido_de_outro_fornecedor(enviar):
    nota = enviar(gerar_xml(PAPEL, 900, [(*TONER, "50", "100.00")], "PC-1002"))
    assert [d["tipo"] for d in nota.json()["lista_divergencias"]] == ["fornecedor_divergente"]


def test_fornecedor_desconhecido(enviar):
    xml = gerar_xml(("99888777000166", "Outro"), 1, [(*TONER, "1", "1.00")], None)
    assert enviar(xml).status_code == 422


def test_analista_nao_aprova_divergencia(cliente, enviar, entrar):
    url = f"/api/notas/{enviar('02_preco_acima.xml').json()['id']}/decisao"
    aprovar = {"decisao": "aprovada", "justificativa": "Reajuste combinado"}
    assert cliente.post(url, json=aprovar, headers=entrar("analista")).status_code == 403
    resposta = cliente.post(url, json=aprovar, headers=entrar("gestor"))
    assert resposta.json()["status"] == "aprovada"
    assert resposta.json()["aprovacoes"][0]["usuario"] == "Gil Gestor"
    assert cliente.post(url, json=aprovar, headers=entrar("gestor")).status_code == 409


def test_analista_aprova_nota_sem_divergencia(cliente, enviar, entrar):
    url = f"/api/notas/{enviar('01_tudo_confere.xml').json()['id']}/decisao"
    corpo = {"decisao": "aprovada", "justificativa": "Tudo certo"}
    assert cliente.post(url, json=corpo, headers=entrar("analista")).status_code == 200


@pytest.mark.parametrize("caminho", ["/api/notas", "/api/indicadores", "/api/eu"])
def test_exige_login(cliente, caminho):
    assert cliente.get(caminho).status_code == 401
    invalido = {"Authorization": "Bearer abc"}
    assert cliente.get(caminho, headers=invalido).status_code == 401


def test_senha_errada(cliente):
    for senha in ("errada", "x" * 100):
        dados = {"username": "gestor@demo.com", "password": senha}
        assert cliente.post("/api/login", data=dados).status_code == 401
