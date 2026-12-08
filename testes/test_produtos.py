"""Testa a busca de produtos no cadastro. Só lê o banco, não altera nada."""
import psycopg
import pytest
from psycopg.rows import dict_row

from app import config, produtos
from app.repositorio import buscar_cliente
from avaliacao import gabaritos

pytestmark = pytest.mark.skipif(not config.DATABASE_URL, reason="DATABASE_URL não configurada")


@pytest.fixture
def con():
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as conexao:
        conexao.read_only = True
        yield conexao


def id_do_cliente(con, cnpj):
    return con.execute("SELECT id FROM clientes WHERE cnpj = %s", (cnpj,)).fetchone()["id"]


@pytest.mark.parametrize("texto, esperado", [
    ("MM301P-001 Meia Malha 30.1 Penteada Branco", "MM301P-001"),
    ("mm301p-001", "MM301P-001"),                       # minúsculas
    ("MMPV30-051 Meia malha PV amarelo", "MMPV30-051"),  # fora de linha também é achado
    ("malha pt 30.1 pent", None),                       # sem código
    ("MM301P-001 ou MM301P-002", None),                 # dois códigos: não escolhe
])
def test_consulta_1_por_codigo(con, texto, esperado):
    achado = produtos.por_codigo(con, texto)
    assert (achado and achado["codigo"]) == esperado


@pytest.mark.parametrize("cnpj, texto, esperado", [
    ("00000002000100", "VS-1001 TECIDO POLO MARINHO", "PQ301-021"),
    ("00000002000100", "vs-2005 botao polo", "BT18-001"),
    ("00000002000100", "VS-9999", None),                # apelido desconhecido
    ("00000001000100", "VS-1001", None),                # apelido é de outro cliente
])
def test_consulta_2_por_apelido(con, cnpj, texto, esperado):
    achado = produtos.por_apelido(con, id_do_cliente(con, cnpj), texto)
    assert (achado and achado["codigo"]) == esperado


def test_produto_certo_esta_entre_os_candidatos(con):
    """Se o certo não chegar até a IA, ela não tem como acertar.

    Só com os pedidos de ajuste: mudar a busca por causa da prova final seria colar.
    """
    for gabarito in gabaritos.ler("ajuste"):
        cliente_id = buscar_cliente(con, gabarito["cliente_cnpj"])
        for item in gabarito["itens"]:
            achado = produtos.procurar_no_banco(con, cliente_id, [item["texto_original"]])[0]
            if item["produto_codigo"] and achado.produto_id is None:
                assert item["produto_codigo"] in [c["codigo"] for c in achado.candidatos], item["texto_original"]
