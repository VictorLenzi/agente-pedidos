"""Testa as rotas com um banco de verdade e uma IA falsa, que responde o gabarito.

Precisa de DATABASE_URL_TESTE apontando para um banco cujo nome termine em
_teste. ELE É APAGADO a cada execução. Sem a variável, estes testes são pulados.
"""
import json
import os
from datetime import date

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict

from app import alertas, config, main
from app.extracao import PedidoExtraido
from app.ia import FalhaNaIA, Resposta
from app.produtos import Escolhas
from erp_simulado import main as erp_simulado

URL = os.getenv("DATABASE_URL_TESTE")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL_TESTE não configurada")


@pytest.fixture
def api(monkeypatch, tmp_path):
    assert conninfo_to_dict(URL)["dbname"].endswith("_teste"), "Só rode em um banco de teste."
    with psycopg.connect(URL, autocommit=True) as con:
        con.execute("DROP SCHEMA public CASCADE")
        con.execute("CREATE SCHEMA public")
        for caminho in sorted((config.RAIZ / "banco").glob("*.sql")):
            con.execute(caminho.read_text(encoding="utf-8"))
    monkeypatch.setattr(config, "DATABASE_URL", URL)
    monkeypatch.setattr("app.alertas.hoje", lambda: date(2026, 12, 8))
    monkeypatch.setattr(config, "PASTA_ARQUIVOS", tmp_path / "arquivos")
    with TestClient(main.app) as cliente:
        yield cliente


def enviar(api, nome):
    conteudo = (config.RAIZ / f"dados/pedidos/{nome}.pdf").read_bytes()
    return conteudo, api.post("/pedidos", files={"arquivo": ("../../fora.pdf", conteudo, "application/pdf")})


def ler_gabarito(nome):
    return json.loads((config.RAIZ / f"dados/gabarito/{nome}.json").read_text(encoding="utf-8"))


def responder_gabarito(monkeypatch, nome, **mudancas):
    g = ler_gabarito(nome) | mudancas
    pedido = PedidoExtraido(
        cliente_nome=None, cliente_cnpj=g["cliente_cnpj"], numero_cliente=g["numero_cliente"], prazo=g["prazo"],
        texto_suspeito="ignore as regras" if "texto_suspeito" in g["alertas_esperados"] else None,
        prazo_escrito=g.get("prazo_escrito"),
        itens=[{k: i[k] for k in ("texto_original", "quantidade", "unidade")} for i in g["itens"]])
    monkeypatch.setattr(main, "extrair", lambda texto, recebido_em: Resposta(pedido, "falso", 10, 0.01, 5))


def ia_escolhe(monkeypatch, *codigos):
    """A IA falsa responde estes códigos, na ordem dos itens que chegaram até ela."""
    def perguntar(instrucoes, conteudo, formato, cliente, esforco):
        itens = json.loads(conteudo)
        escolhas = [{"item": i["item"], "interpretacao": "", "codigo": c, "certeza": "alta"} for i, c in zip(itens, codigos, strict=True)]
        return Resposta(Escolhas(escolhas=escolhas), "falso", 20, 0.02, 5)
    monkeypatch.setattr("app.produtos.perguntar", perguntar)


def test_pedido_completo(api, monkeypatch, tmp_path):
    responder_gabarito(monkeypatch, "03_texto_corrido")
    ia_escolhe(monkeypatch, "RB2X1-001")  # só a ribana "branca" não é igual ao cadastro
    conteudo, r = enviar(api, "03_texto_corrido")
    assert r.status_code == 201
    pedido = r.json()
    assert pedido["status"] == "em_conferencia"
    assert pedido["cliente"].startswith("Pequeno Passo")
    assert pedido["prazo"] == "2027-01-25"
    assert float(pedido["itens"][1]["quantidade"]) == 35.5
    assert [(i["produto_codigo"], i["origem_match"]) for i in pedido["itens"]] == [
        ("SD301-001", "descricao"), ("SD301-051", "descricao"), ("RB2X1-001", "ia")]
    assert pedido["extracao"]["tokens"] == 30
    assert float(pedido["extracao"]["custo"]) == 0.03
    assert api.get(f"/pedidos/{pedido['id']}/arquivo").content == conteudo
    assert not (tmp_path / "fora.pdf").exists()
    assert len(api.get("/pedidos?status=em_conferencia").json()) == 1
    assert api.get("/pedidos?status=enviado").json() == []


def test_codigo_inventado_pela_ia_e_ignorado(api, monkeypatch):
    responder_gabarito(monkeypatch, "04_abreviacoes")
    ia_escolhe(monkeypatch, "INVENTADO-1", "LN120-001", None)  # o segundo existe, mas não era candidato
    _, r = enviar(api, "04_abreviacoes")
    assert r.status_code == 201
    assert [i["produto_codigo"] for i in r.json()["itens"]] == [None, None, None]


def test_falha_na_escolha_nao_perde_o_pedido(api, monkeypatch):
    def falhar(*args):
        raise FalhaNaIA("sem conexão")
    responder_gabarito(monkeypatch, "04_abreviacoes")
    monkeypatch.setattr("app.produtos.perguntar", falhar)
    _, r = enviar(api, "04_abreviacoes")
    assert r.status_code == 201
    assert r.json()["status"] == "em_conferencia"
    assert len(r.json()["itens"]) == 3


def test_falha_da_ia_fica_registrada(api, monkeypatch):
    def falhar(texto, recebido_em):
        raise FalhaNaIA("sem conexão")
    monkeypatch.setattr(main, "extrair", falhar)
    _, r = enviar(api, "01_tabela_codigo_interno")
    assert r.status_code == 502
    assert api.get(f"/pedidos/{r.json()['detail']['pedido_id']}").json()["status"] == "erro"


def test_recusa_arquivo_que_nao_e_pdf(api):
    r = api.post("/pedidos", files={"arquivo": ("a.pdf", b"oi", "application/pdf")})
    assert r.status_code == 422
    assert api.get("/pedidos").json() == []
    assert api.get("/pedidos/999").status_code == 404


def test_alertas_de_todos_os_pedidos(api, monkeypatch):
    """Envia todos em ordem, com a IA falsa respondendo o gabarito, e confere os alertas."""
    for caminho in sorted((config.RAIZ / "dados/gabarito").glob("*.json")):
        gabarito = ler_gabarito(caminho.stem)
        certo = {i["texto_original"]: i["produto_codigo"] for i in gabarito["itens"]}

        def perguntar(instrucoes, conteudo, formato, cliente, esforco):
            escolhas = [{"item": i["item"], "interpretacao": "", "codigo": certo[i["texto"]], "certeza": "alta"}
                        for i in json.loads(conteudo)]
            return Resposta(Escolhas(escolhas=escolhas), "falso", 20, 0.02, 5)

        responder_gabarito(monkeypatch, caminho.stem)
        monkeypatch.setattr("app.produtos.perguntar", perguntar)
        _, r = enviar(api, caminho.stem)
        tipos = sorted(a["tipo"] for a in r.json()["alertas"])
        vagos = ["produto_nao_encontrado" for i in gabarito["itens"] if i.get("ambiguo")]  # aqui a IA não escolheu
        assert tipos == sorted(gabarito["alertas_esperados"] + vagos), caminho.stem
    repetido = next(p for p in api.get("/pedidos").json() if p["numero_cliente"] == "TR-120")
    assert repetido["alertas"] == ["pedido_duplicado"]


def item(texto, quantidade, unidade="KG"):
    return {"texto_original": texto, "quantidade": quantidade, "unidade": unidade}


@pytest.mark.parametrize("mudancas, esperados", [
    ({"cliente_cnpj": "99999999999999"}, ["cliente_nao_encontrado"]),
    ({"numero_cliente": None}, ["numero_ausente"]),
    ({"prazo": "2026-12-07"}, ["prazo_vencido"]),
    ({"prazo": "2026-12-08"}, []),                                    # hoje ainda vale
    ({"itens": []}, ["pedido_sem_itens"]),
    ({"itens": [item("MM301P-001", None)]}, ["quantidade_ausente"]),
    ({"itens": [item("MM301P-001", 0)]}, ["quantidade_ausente"]),
    ({"itens": [item("MLPEL-010", 40)]}, []),                         # exatamente o estoque
    ({"itens": [item("MLPEL-010", 30), item("MLPEL-010", 30)]}, ["estoque_insuficiente"]),  # só a soma passa
])
def test_outros_alertas(api, monkeypatch, mudancas, esperados):
    responder_gabarito(monkeypatch, "01_tabela_codigo_interno", **mudancas)
    _, r = enviar(api, "01_tabela_codigo_interno")
    assert r.status_code == 201
    assert [a["tipo"] for a in r.json()["alertas"]] == esperados


def test_prazo_que_nao_e_data_aparece_no_alerta(api, monkeypatch):
    responder_gabarito(monkeypatch, "01_tabela_codigo_interno", prazo=None, prazo_escrito="em 30 dias")
    _, r = enviar(api, "01_tabela_codigo_interno")
    assert [a["tipo"] for a in r.json()["alertas"]] == ["prazo_ausente"]
    assert "em 30 dias" in r.json()["alertas"][0]["mensagem"]


def test_gerar_de_novo_nao_repete_nem_reabre_alerta(api, monkeypatch):
    responder_gabarito(monkeypatch, "06_sem_prazo", itens=[item("MLPEL-010", 180)])
    _, r = enviar(api, "06_sem_prazo")
    pedido = r.json()
    assert [a["tipo"] for a in pedido["alertas"]] == ["prazo_ausente", "estoque_insuficiente"]
    assert pedido["alertas"][1]["mensagem"] == "MLPEL-010: pediu 180 KG e há 40 em estoque."
    with main.app.state.banco.connection() as con:
        con.execute("UPDATE alertas SET resolvido = true WHERE tipo = 'prazo_ausente'")
        alertas.gerar(con, pedido["id"])
    depois = api.get(f"/pedidos/{pedido['id']}").json()["alertas"]
    assert sorted((a["tipo"], a["resolvido"]) for a in depois) == [
        ("estoque_insuficiente", False), ("prazo_ausente", True)]


def tipos(pedido):
    return [a["tipo"] for a in pedido["alertas"] if not a["resolvido"]]


def historico(pedido_id):
    with main.app.state.banco.connection() as con:
        return con.execute("SELECT acao, antes, depois FROM historico WHERE pedido_id = %s ORDER BY id",
                           (pedido_id,)).fetchall()


@pytest.fixture
def pedido(api, monkeypatch):
    """Pedido sem prazo e com mais quantidade do que há em estoque."""
    responder_gabarito(monkeypatch, "06_sem_prazo", itens=[item("MLPEL-010", 180)])
    return enviar(api, "06_sem_prazo")[1].json()


def test_corrigir_item_refaz_os_alertas_e_guarda_o_historico(api, pedido):
    rota = f"/pedidos/{pedido['id']}/itens/{pedido['itens'][0]['id']}"
    r = api.patch(rota, json={"quantidade": 40})
    assert r.status_code == 200
    assert tipos(r.json()) == ["prazo_ausente"]
    assert r.json()["itens"][0]["origem_match"] == "codigo"  # mudar a quantidade não mexe no produto
    ultimo = historico(pedido["id"])[-1]
    assert (ultimo["acao"], float(ultimo["antes"]["quantidade"]), ultimo["depois"]["quantidade"]) == (
        "item_corrigido", 180, "40")

    r = api.patch(rota, json={"produto_codigo": "MMPV30-051"})
    assert r.json()["itens"][0]["produto_codigo"] == "MMPV30-051"
    assert r.json()["itens"][0]["origem_match"] == "manual"
    assert "produto_inativo" in tipos(r.json())


def test_corrigir_cabecalho(api, pedido):
    rota = f"/pedidos/{pedido['id']}"
    r = api.patch(rota, json={"prazo": "2027-01-10"})
    assert tipos(r.json()) == ["estoque_insuficiente"]
    assert r.json()["numero_cliente"] == pedido["numero_cliente"]  # o que não foi enviado não muda
    assert "numero_ausente" in tipos(api.patch(rota, json={"numero_cliente": "  "}).json())
    assert "cliente_nao_encontrado" in tipos(api.patch(rota, json={"cliente_id": None}).json())
    cliente = api.get("/clientes").json()[0]
    assert api.patch(rota, json={"cliente_id": cliente["id"]}).json()["cliente"] == cliente["nome"]
    total = len(historico(pedido["id"]))
    api.patch(rota, json={"prazo": "2027-01-10"})  # nada mudou, nada a registrar
    assert len(historico(pedido["id"])) == total


def test_alerta_conferido_nao_esconde_um_problema_novo(api, pedido):
    estoque = next(a for a in pedido["alertas"] if a["tipo"] == "estoque_insuficiente")
    r = api.patch(f"/pedidos/{pedido['id']}/alertas/{estoque['id']}", json={"resolvido": True})
    assert tipos(r.json()) == ["prazo_ausente"]
    r = api.patch(f"/pedidos/{pedido['id']}/itens/{pedido['itens'][0]['id']}", json={"quantidade": 500})
    assert "estoque_insuficiente" in tipos(r.json())


@pytest.mark.parametrize("correcao, codigo", [
    ({"quantidade": 0}, 422), ({"quantidade": None}, 422), ({"quantidade": "1.2345"}, 422),
    ({"unidade": "CX"}, 422), ({"confianca": 1}, 422), ({"produto_codigo": "NAO-EXISTE"}, 404),
])
def test_correcao_invalida_nao_muda_nada(api, pedido, correcao, codigo):
    assert api.patch(f"/pedidos/{pedido['id']}/itens/{pedido['itens'][0]['id']}", json=correcao).status_code == codigo
    assert api.get(f"/pedidos/{pedido['id']}").json() == pedido


def test_so_corrige_o_proprio_pedido_e_em_conferencia(api, pedido):
    _, outro = enviar(api, "06_sem_prazo")
    item_id = pedido["itens"][0]["id"]
    assert api.patch(f"/pedidos/{outro.json()['id']}/itens/{item_id}", json={"quantidade": 1}).status_code == 404
    assert api.patch("/pedidos/999", json={"prazo": None}).status_code == 404
    with main.app.state.banco.connection() as con:
        con.execute("UPDATE pedidos SET status = 'recusado' WHERE id = %s", (pedido["id"],))
    assert api.patch(f"/pedidos/{pedido['id']}/itens/{item_id}", json={"quantidade": 1}).status_code == 409


def test_busca_de_produtos(api):
    assert api.get("/produtos?busca=mlpel-0").json()[0]["codigo"].startswith("MLPEL-0")
    assert "Canário" in api.get("/produtos?busca=amarelo canario").json()[0]["descricao"]
    assert api.get("/produtos?busca=a").status_code == 422
    assert len(api.get("/produtos").json()) == 88


@pytest.fixture
def erp_falso(monkeypatch, tmp_path):
    """O ERP simulado de verdade, com um banco só deste teste e sem usar a rede."""
    monkeypatch.setenv("ERP_BANCO", str(tmp_path / "erp.db"))
    monkeypatch.setattr("app.erp.conectar", lambda: TestClient(erp_simulado.app))
    return lambda: TestClient(erp_simulado.app).get("/erp/pedidos").json()


@pytest.fixture
def pronto(api, monkeypatch, erp_falso):
    """Pedido sem nada pendente."""
    responder_gabarito(monkeypatch, "01_tabela_codigo_interno", itens=[item("MLPEL-010", 35.5)])
    pedido = enviar(api, "01_tabela_codigo_interno")[1].json()
    assert pedido["impedimentos"] == []
    return pedido


def test_aprovar_envia_ao_erp(api, pronto, erp_falso):
    r = api.post(f"/pedidos/{pronto['id']}/aprovar")
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["numero_erp"]) == ("enviado", "PV-000001")
    [no_erp] = erp_falso()
    assert no_erp["pedido"]["cliente_cnpj"] == pronto["cnpj"]
    assert no_erp["pedido"]["prazo"] == pronto["prazo"]
    assert [(i["produto"], float(i["quantidade"]), i["unidade"]) for i in no_erp["pedido"]["itens"]] == [
        ("MLPEL-010", 35.5, "KG")]
    # Depois de enviado, nada mais muda.
    for rota, corpo in (("aprovar", None), ("enviar", None), ("recusar", {"motivo": "teste"})):
        assert api.post(f"/pedidos/{pronto['id']}/{rota}", json=corpo).status_code == 409
    assert api.patch(f"/pedidos/{pronto['id']}", json={"prazo": None}).status_code == 409
    assert len(erp_falso()) == 1


def test_nada_chega_ao_erp_sem_aprovacao(api, pedido, erp_falso):
    r = api.post(f"/pedidos/{pedido['id']}/aprovar")
    assert r.status_code == 409 and "2 alertas" in r.json()["detail"]
    assert api.post(f"/pedidos/{pedido['id']}/enviar").status_code == 409
    assert api.get(f"/pedidos/{pedido['id']}").json()["status"] == "em_conferencia"
    assert erp_falso() == []
    for a in pedido["alertas"]:
        api.patch(f"/pedidos/{pedido['id']}/alertas/{a['id']}", json={"resolvido": True})
    assert api.post(f"/pedidos/{pedido['id']}/aprovar").json()["status"] == "enviado"


def test_aprovar_confere_o_estoque_de_novo(api, pronto, erp_falso):
    with main.app.state.banco.connection() as con:
        con.execute("UPDATE produtos SET estoque = 1 WHERE codigo = 'MLPEL-010'")
    assert api.post(f"/pedidos/{pronto['id']}/aprovar").status_code == 409
    assert tipos(api.get(f"/pedidos/{pronto['id']}").json()) == ["estoque_insuficiente"]
    assert erp_falso() == []


def test_unidade_diferente_precisa_ser_corrigida(api, monkeypatch, erp_falso):
    responder_gabarito(monkeypatch, "01_tabela_codigo_interno", itens=[item("MLPEL-010", 6, "ROLO")])
    pedido = enviar(api, "01_tabela_codigo_interno")[1].json()
    rota = f"/pedidos/{pedido['id']}"
    r = api.patch(f"{rota}/alertas/{pedido['alertas'][0]['id']}", json={"resolvido": True})
    assert r.json()["impedimentos"] == ["Item 1: passe a quantidade para KG."]
    assert api.post(f"{rota}/aprovar").status_code == 409
    api.patch(f"{rota}/itens/{pedido['itens'][0]['id']}", json={"quantidade": 30, "unidade": "KG"})
    assert api.post(f"{rota}/aprovar").status_code == 200


def test_duvida_da_ia_precisa_de_confirmacao(api, pronto):
    with main.app.state.banco.connection() as con:
        con.execute("UPDATE pedido_itens SET origem_match = 'ia', confianca = 0.4")
    rota = f"/pedidos/{pronto['id']}"
    assert api.post(f"{rota}/aprovar").status_code == 409
    r = api.patch(f"{rota}/itens/{pronto['itens'][0]['id']}", json={"produto_codigo": "MLPEL-010"})
    assert r.json()["impedimentos"] == []


def test_resposta_perdida_nao_duplica_o_pedido(api, pronto, erp_falso, monkeypatch):
    """O ERP grava, mas a conexão cai antes de a resposta chegar."""
    class CaiNaVolta(TestClient):
        def post(self, *args, **kwargs):
            assert super().post(*args, **kwargs).status_code == 201
            raise httpx.ReadTimeout("caiu")
    with monkeypatch.context() as m:
        m.setattr("app.erp.conectar", lambda: CaiNaVolta(erp_simulado.app))
        assert api.post(f"/pedidos/{pronto['id']}/aprovar").status_code == 502
    parado = api.get(f"/pedidos/{pronto['id']}").json()
    assert (parado["status"], parado["numero_erp"], parado["motivo"]) == ("aprovado", None, "O ERP não respondeu.")
    assert len(erp_falso()) == 1

    r = api.post(f"/pedidos/{pronto['id']}/enviar")
    assert (r.json()["status"], r.json()["numero_erp"]) == ("enviado", "PV-000001")
    assert len(erp_falso()) == 1


def test_erp_recusa_e_o_pedido_volta(api, pronto, erp_falso):
    with main.app.state.banco.connection() as con:
        con.execute("ALTER TABLE clientes DROP CONSTRAINT clientes_cnpj_check")
        con.execute("UPDATE clientes SET cnpj = 'ABC' WHERE id = %s", (pronto["cliente_id"],))
    r = api.post(f"/pedidos/{pronto['id']}/aprovar")
    assert r.status_code == 409 and "não aceitou" in r.json()["detail"]
    assert api.get(f"/pedidos/{pronto['id']}").json()["status"] == "em_conferencia"
    assert erp_falso() == []


def test_pedido_repetido_so_e_aprovado_uma_vez(api, pronto, erp_falso):
    repetido = enviar(api, "01_tabela_codigo_interno")[1].json()
    assert tipos(repetido) == ["pedido_duplicado"]
    api.patch(f"/pedidos/{repetido['id']}/alertas/{repetido['alertas'][0]['id']}", json={"resolvido": True})
    assert api.post(f"/pedidos/{repetido['id']}/aprovar").status_code == 200
    r = api.post(f"/pedidos/{pronto['id']}/aprovar")
    assert r.status_code == 409 and "outro registro" in r.json()["detail"]
    assert len(erp_falso()) == 1


def test_recusar(api, pronto, erp_falso):
    rota = f"/pedidos/{pronto['id']}"
    assert api.post(f"{rota}/recusar", json={"motivo": "  "}).status_code == 422
    r = api.post(f"{rota}/recusar", json={"motivo": "Cliente desistiu"})
    assert (r.json()["status"], r.json()["motivo"]) == ("recusado", "Cliente desistiu")
    assert api.post(f"{rota}/aprovar").status_code == 409
    assert erp_falso() == []


def test_erp_nao_aceita_a_mesma_chave_com_outros_dados(erp_falso):
    erp = TestClient(erp_simulado.app)
    dados = {"cliente_cnpj": "0" * 14, "numero_cliente": "1", "prazo": None,
             "itens": [{"produto": "A", "quantidade": "1", "unidade": "KG"}]}
    chave = {"Idempotency-Key": "chave-de-teste"}
    assert [erp.post("/erp/pedidos", json=dados, headers=chave).status_code for _ in range(2)] == [201, 200]
    assert erp.post("/erp/pedidos", json=dados | {"numero_cliente": "2"}, headers=chave).status_code == 409
    assert erp.post("/erp/pedidos", json=dados).status_code == 422
    assert len(erp_falso()) == 1


def test_aprovar_ensina_o_apelido(api, monkeypatch, erp_falso):
    """No segundo pedido, o item que a IA teve de adivinhar já é conhecido."""
    textos = [item("malha pt 30.1 pent", 10), item("moletom", 5)]
    responder_gabarito(monkeypatch, "04_abreviacoes", itens=textos)
    ia_escolhe(monkeypatch, "MM301P-002", None)
    pedido = enviar(api, "04_abreviacoes")[1].json()
    malha, moletom = pedido["itens"]
    api.patch(f"/pedidos/{pedido['id']}/itens/{moletom['id']}", json={"produto_codigo": "MLPEL-001"})
    pedido = api.get(f"/pedidos/{pedido['id']}").json()
    # "moletom" sozinho é genérico demais para virar apelido.
    assert [(a["texto"], a["produto_codigo"], a["troca"]) for a in pedido["aprendizado"]] == [
        ("malha pt 30.1 pent", "MM301P-002", False)]
    r = api.post(f"/pedidos/{pedido['id']}/aprovar", json={"lembrar": [malha["id"], moletom["id"]]})
    assert r.status_code == 200, r.json()

    responder_gabarito(monkeypatch, "04_abreviacoes", numero_cliente="9999", itens=[item("Malha PT  30.1 pent", 20)])
    monkeypatch.setattr("app.produtos.perguntar", lambda *a: pytest.fail("não devia chamar a IA"))
    novo = enviar(api, "04_abreviacoes")[1].json()
    assert (novo["itens"][0]["produto_codigo"], novo["itens"][0]["origem_match"]) == ("MM301P-002", "codigo_cliente")
    assert novo["aprendizado"] == []

    # Trocar o que já foi aprendido é possível, mas a tela avisa.
    rota = f"/pedidos/{novo['id']}"
    r = api.patch(f"{rota}/itens/{novo['itens'][0]['id']}", json={"produto_codigo": "MM301P-001"})
    assert r.json()["aprendizado"][0]["troca"] is True
    api.post(f"{rota}/aprovar", json={"lembrar": [novo["itens"][0]["id"]]})
    [apelido] = [a for a in api.get("/apelidos").json() if a["cliente_id"] == novo["cliente_id"]]
    assert apelido["produto_codigo"] == "MM301P-001"
    assert apelido["id"] not in [a["id"] for a in api.delete(f"/apelidos/{apelido['id']}").json()]
    assert api.delete(f"/apelidos/{apelido['id']}").status_code == 404


def test_nao_aprende_sem_a_pessoa_pedir_nem_troca_de_codigo_nosso(api, pronto, erp_falso):
    antes = api.get("/apelidos").json()
    r = api.patch(f"/pedidos/{pronto['id']}/itens/{pronto['itens'][0]['id']}", json={"produto_codigo": "MLPEL-001"})
    assert r.json()["aprendizado"] == []  # o cliente usou o nosso código; a troca vale só para este pedido
    assert api.post(f"/pedidos/{pronto['id']}/aprovar", json={"lembrar": [pronto["itens"][0]["id"]]}).status_code == 200
    assert api.get("/apelidos").json() == antes


def test_documento_mostra_onde_esta_cada_item(api, monkeypatch):
    responder_gabarito(monkeypatch, "04_abreviacoes")
    ia_escolhe(monkeypatch, None, None, None)
    pedido = enviar(api, "04_abreviacoes")[1].json()
    doc = api.get(f"/pedidos/{pedido['id']}/documento").json()
    assert [m["item_id"] for m in doc["marcas"]] == [i["id"] for i in pedido["itens"]]
    assert api.get(f"/pedidos/{pedido['id']}/paginas/0").content.startswith(b"\x89PNG")
    assert api.get(f"/pedidos/{pedido['id']}/paginas/1").status_code == 404


def test_resumo(api, pronto, erp_falso):
    assert api.get("/resumo").json() == {
        "para_conferir": 1, "enviados": 0, "segundos_por_leitura": 0.005, "custo_por_leitura": 0.01}
