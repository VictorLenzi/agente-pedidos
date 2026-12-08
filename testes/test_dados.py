"""Confere se PDFs, gabarito e cadastro contam a mesma história."""
import json
import sys
from pathlib import Path

import pymupdf
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "dados"))
from gerar_dados import PEDIDOS, montar_produtos  # noqa: E402

PRODUTOS = {p[0]: p for p in montar_produtos()}


def ler(p):
    with pymupdf.open(RAIZ / f"dados/pedidos/{p['nome']}.pdf") as pdf:
        texto = " ".join(" ".join(pagina.get_text() for pagina in pdf).split())
    gabarito = json.loads((RAIZ / f"dados/gabarito/{p['nome']}.json").read_text(encoding="utf-8"))
    return texto, gabarito


@pytest.mark.parametrize("p", PEDIDOS, ids=lambda p: p["nome"])
def test_pdf_contem_o_que_o_gabarito_espera(p):
    texto, gabarito = ler(p)
    assert gabarito["numero_cliente"] in texto
    for i in p["itens"]:
        assert i["texto"] in texto
        assert i["escrito"] in texto


@pytest.mark.parametrize("p", PEDIDOS, ids=lambda p: p["nome"])
def test_alertas_batem_com_o_cadastro(p):
    _, gabarito = ler(p)
    esperados = set()
    if gabarito["prazo"] is None:
        esperados.add("prazo_ausente")
    for i in gabarito["itens"]:
        if i["produto_codigo"] is None:
            esperados.add("produto_nao_encontrado")
            continue
        _, _, unidade, estoque, ativo = PRODUTOS[i["produto_codigo"]]
        if unidade != i["unidade"]:
            esperados.add("unidade_diferente")
        elif estoque < i["quantidade"]:
            esperados.add("estoque_insuficiente")
        if not ativo:
            esperados.add("produto_inativo")
    # Estes dois não dependem do cadastro.
    assert set(gabarito["alertas_esperados"]) - {"pedido_duplicado", "texto_suspeito"} == esperados
