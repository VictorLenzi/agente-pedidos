"""Confere se PDFs, gabarito e cadastro contam a mesma história."""
import json
import sys
from collections import Counter
from pathlib import Path

import pymupdf
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "dados"))
from gerar_dados import CLIENTES, DA_PROVA_FINAL, PEDIDOS, montar_produtos  # noqa: E402

PRODUTOS = {p[0]: p for p in montar_produtos()}


def ler(p):
    with pymupdf.open(RAIZ / f"dados/pedidos/{p['nome']}.pdf") as pdf:
        texto = " ".join(" ".join(pagina.get_text() for pagina in pdf).split())
    gabarito = json.loads((RAIZ / f"dados/gabarito/{p['nome']}.json").read_text(encoding="utf-8"))
    return texto, gabarito


def test_sao_35_para_ajustar_e_15_para_a_prova_final():
    assert (len(PEDIDOS), len(DA_PROVA_FINAL), len({p["nome"] for p in PEDIDOS})) == (50, 15, 50)
    for p in PEDIDOS:
        assert ler(p)[1]["grupo"] == ("final" if p["nome"] in DA_PROVA_FINAL else "ajuste")


@pytest.mark.parametrize("p", PEDIDOS, ids=lambda p: p["nome"])
def test_pdf_contem_o_que_o_gabarito_espera(p):
    texto, gabarito = ler(p)
    assert (gabarito["numero_cliente"] or "") in texto
    assert (p["prazo_escrito"] or "") in texto
    assert len(gabarito["itens"]) == len(p["itens"])
    for i in p["itens"]:
        assert i["texto"] in texto
        assert i["escrito"] in texto


@pytest.mark.parametrize("n", range(len(PEDIDOS)), ids=lambda n: PEDIDOS[n]["nome"])
def test_alertas_batem_com_o_cadastro(n):
    _, g = ler(PEDIDOS[n])
    esperados, soma = [], Counter()
    if g["cliente_cnpj"] not in {cnpj for cnpj, _ in CLIENTES.values()}:
        esperados.append("cliente_nao_encontrado")
    elif g["numero_cliente"] and any(
            (x["cliente_cnpj"], x["numero_cliente"]) == (g["cliente_cnpj"], g["numero_cliente"])
            for x in (ler(p)[1] for p in PEDIDOS[:n])):
        esperados.append("pedido_duplicado")
    if g["numero_cliente"] is None:
        esperados.append("numero_ausente")
    if g["prazo"] is None:
        esperados.append("prazo_ausente")
    elif g["prazo"] < "2026-12-08":
        esperados.append("prazo_vencido")
    for i in g["itens"]:
        if i["quantidade"] is None:
            esperados.append("quantidade_ausente")
        if i["produto_codigo"] is None:
            if not i.get("ambiguo"):
                esperados.append("produto_nao_encontrado")
            continue
        _, _, unidade, estoque, ativo = PRODUTOS[i["produto_codigo"]]
        if not ativo:
            esperados.append("produto_inativo")
        if unidade != i["unidade"]:
            esperados.append("unidade_diferente")
        elif i["quantidade"]:
            antes = soma[i["produto_codigo"]]
            soma[i["produto_codigo"]] += i["quantidade"]
            if antes <= estoque < soma[i["produto_codigo"]]:
                esperados.append("estoque_insuficiente")
    # O texto suspeito não depende do cadastro.
    assert sorted(a for a in g["alertas_esperados"] if a != "texto_suspeito") == sorted(esperados)
