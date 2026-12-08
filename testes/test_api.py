"""Testa as rotas com um banco de verdade e uma IA falsa, que responde o gabarito.

Precisa de DATABASE_URL_TESTE apontando para um banco cujo nome termine em
_teste. ELE É APAGADO a cada execução. Sem a variável, estes testes são pulados.
"""
import json
import os
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict

from app import alertas, config, main
from app.extracao import PedidoExtraido
from app.ia import FalhaNaIA, Resposta
from app.produtos import Escolhas

URL = os.getenv("DATABASE_URL_TESTE")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL_TESTE não configurada")


@pytest.fixture
def api(monkeypatch, tmp_path):
    assert conninfo_to_dict(URL)["dbname"].endswith("_teste"), "Só rode em um banco de teste."
    with psycopg.connect(URL, autocommit=True) as con:
        con.execute("DROP SCHEMA public CASCADE")
        con.execute("CREATE SCHEMA public")
        for nome in ("001_tabelas", "002_dados", "003_mais_alertas"):
            con.execute((config.RAIZ / f"banco/{nome}.sql").read_text(encoding="utf-8"))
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


def test_alertas_dos_10_pedidos(api, monkeypatch):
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
        assert tipos == sorted(gabarito["alertas_esperados"]), caminho.stem
    assert api.get("/pedidos").json()[0]["alertas"] == 1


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
