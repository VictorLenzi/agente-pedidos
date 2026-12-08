"""Testa a medição com uma IA falsa. Se a régua estiver torta, nenhum resultado vale."""
import json
from copy import deepcopy

import psycopg
import pytest

from app import alertas, config, main
from app.extracao import PedidoExtraido
from app.ia import FalhaNaIA, Resposta
from app.leitor_pdf import ler_texto
from app.produtos import Escolhas
from avaliacao import gabaritos
from avaliacao.avaliar_tudo import conferir, medir
from testes.test_api import URL, api  # noqa: F401  (api prepara o banco de teste)

GABARITO = {"arquivo": "x.pdf", "cliente_cnpj": "1", "numero_cliente": "10", "prazo": "2027-01-15",
            "alertas_esperados": [], "itens": [
                {"texto_original": "malha preta", "produto_codigo": "A", "quantidade": 10, "unidade": "KG"},
                {"texto_original": "ribana preta", "produto_codigo": "B", "quantidade": 5, "unidade": "KG"}]}


def pedido_certo():
    return {"cnpj": "1", "numero_cliente": "10", "prazo": "2027-01-15", "alertas": [],
            "extracao": {"duracao_ms": 1000, "custo": "0.01"},
            "itens": [{"id": n, "texto_original": i["texto_original"], "produto_codigo": i["produto_codigo"],
                       "quantidade": str(i["quantidade"]), "unidade": "KG", "origem_match": "ia", "confianca": "0.8"}
                      for n, i in enumerate(GABARITO["itens"])]}


def test_pedido_certo_nao_tem_erro():
    r = conferir(pedido_certo(), GABARITO)
    assert r["erros"] == r["itens_sem_aviso"] == []
    assert all(acertou for _, acertou in r["campos"])


@pytest.mark.parametrize("campo, valor", [("produto_codigo", "Z"), ("quantidade", "100"), ("unidade", "M")])
def test_item_errado_so_e_grave_sem_aviso(campo, valor):
    pedido = pedido_certo()
    pedido["itens"][0][campo] = valor
    assert conferir(pedido, GABARITO)["itens_sem_aviso"] == ["malha preta"]

    com_alerta = deepcopy(pedido) | {"alertas": [{"tipo": "estoque_insuficiente", "item_id": 0}]}
    assert conferir(com_alerta, GABARITO)["itens_sem_aviso"] == []
    em_duvida = deepcopy(pedido)
    em_duvida["itens"][0]["confianca"] = "0.4"
    assert conferir(em_duvida, GABARITO)["itens_sem_aviso"] == []
    assert conferir(em_duvida, GABARITO)["erros"]  # avisou, mas continua sendo erro


def test_item_que_sumiu_ou_sobrou():
    pedido = pedido_certo()
    sumiu = pedido | {"itens": pedido["itens"][1:]}
    r = conferir(sumiu, GABARITO)
    assert r["itens_sem_aviso"] == ["malha preta"]  # e a ribana não é confundida com ela
    sobrou = pedido | {"itens": [{**pedido["itens"][0], "id": 9, "texto_original": "frete"}, *pedido["itens"]]}
    assert conferir(sobrou, GABARITO)["itens_sem_aviso"] == ["frete"]


def test_descricao_vaga_pede_duvida():
    gabarito = deepcopy(GABARITO)
    gabarito["itens"][0] |= {"produto_codigo": None, "ambiguo": True}
    pedido = pedido_certo()
    assert conferir(pedido, gabarito)["itens_sem_aviso"] == ["malha preta"]
    pedido["itens"][0]["confianca"] = "0.4"
    assert conferir(pedido, gabarito)["erros"] == []


def test_conta_alertas_que_faltaram_e_sobraram():
    pedido = pedido_certo() | {"alertas": [{"tipo": "prazo_vencido", "item_id": None}]}
    r = conferir(pedido, GABARITO | {"alertas_esperados": ["texto_suspeito"]})
    assert r["alertas"] == {"esperados": 1, "faltando": ["texto_suspeito"], "sobrando": ["prazo_vencido"]}


def test_prova_final_so_entra_quando_pedida():
    assert (len(gabaritos.ler()), len(gabaritos.ler("final"))) == (35, 15)
    assert gabaritos.ler("ajuste", "36") == []


@pytest.mark.skipif(not URL, reason="DATABASE_URL_TESTE não configurada")
@pytest.mark.parametrize("grupo", ["ajuste", "final", "datas"])
def test_medicao_com_ia_perfeita_da_tudo_certo(api, monkeypatch, grupo):  # noqa: F811
    por_texto = {ler_texto(gabaritos.ler_pdf(g)): g for g in gabaritos.ler(grupo)}
    certo = {}

    def extrair(texto, recebido_em):
        g = por_texto[texto]
        certo.clear()
        certo.update({i["texto_original"]: i["produto_codigo"] for i in g["itens"]})
        return Resposta(PedidoExtraido(
            cliente_nome=None, cliente_cnpj=g["cliente_cnpj"], numero_cliente=g["numero_cliente"], prazo=g["prazo"],
            texto_suspeito="ordem" if "texto_suspeito" in g["alertas_esperados"] else None,
            itens=[{k: i[k] for k in ("texto_original", "quantidade", "unidade")} for i in g["itens"]]),
            "falso", 10, 0.01, 1000)

    def perguntar(instrucoes, conteudo, formato, cliente, esforco):
        return Resposta(Escolhas(escolhas=[
            {"item": i["item"], "interpretacao": "", "codigo": certo[i["texto"]], "certeza": "alta"}
            for i in json.loads(conteudo)]), "falso", 10, 0.01, 1000)

    monkeypatch.setattr(main, "extrair", extrair)
    monkeypatch.setattr("app.produtos.perguntar", perguntar)
    antes = config.DATABASE_URL, config.PASTA_ARQUIVOS, alertas.hoje
    resultado = medir(grupo)
    r = resultado["resumo"]
    assert r["pedidos"] == r["pedidos_sem_nenhum_erro"] == len(por_texto), [p["erros"] for p in resultado["pedidos"]]
    assert r["itens_errados_sem_aviso"] == r["falhas"] == r["alertas"]["a_mais"] == 0
    assert r["alertas"]["dados"] == r["alertas"]["esperados"]

    # Nada ficou para trás: nem configuração trocada, nem pedido no banco principal.
    assert (config.DATABASE_URL, config.PASTA_ARQUIVOS, alertas.hoje) == antes
    with psycopg.connect(URL) as con:
        assert con.execute("SELECT count(*) FROM public.pedidos").fetchone() == (0,)
        assert con.execute("SELECT to_regnamespace('avaliacao')").fetchone() == (None,)


@pytest.mark.skipif(not URL, reason="DATABASE_URL_TESTE não configurada")
def test_falha_da_ia_entra_na_conta(api, monkeypatch):  # noqa: F811
    def falhar(texto, recebido_em):
        raise FalhaNaIA("sem conexão")
    monkeypatch.setattr(main, "extrair", falhar)
    r = medir("ajuste", "01")["resumo"]
    assert (r["pedidos"], r["falhas"], r["pedidos_sem_nenhum_erro"]) == (1, 1, 0)
