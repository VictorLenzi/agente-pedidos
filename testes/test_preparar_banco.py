import psycopg
import pytest

from app.preparar_banco import preparar
from testes.test_api import URL, api  # noqa: F401


@pytest.mark.skipif(not URL, reason="DATABASE_URL_TESTE não configurada")
def test_nao_mexe_em_banco_que_ja_existe(api):  # noqa: F811
    with psycopg.connect(URL) as con:
        con.execute("UPDATE produtos SET estoque = 7 WHERE codigo = 'MM301P-001'")
    assert preparar(URL) is False
    with psycopg.connect(URL) as con:
        assert con.execute("SELECT estoque FROM produtos WHERE codigo = 'MM301P-001'").fetchone() == (7,)
