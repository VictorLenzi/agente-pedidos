from datetime import date

import pytest

from app.datas import converter, esta_no_texto


@pytest.mark.parametrize("escrito, esperado", [
    ("12/02", "2027-02-12"),                     # o erro da prova final
    ("12/03", "2027-03-12"),
    ("5/3", "2027-03-05"),
    ("09-02", "2027-02-09"),
    ("04.03", "2027-03-04"),
    ("04.03.", "2027-03-04"),
    ("6/5/27", "2027-05-06"),
    ("18/01/2027", "2027-01-18"),
    ("30/11/2026", "2026-11-30"),                # já passou, mas o ano está escrito
    ("2027-02-10", "2027-02-10"),
    ("08/12", "2026-12-08"),                     # hoje ainda vale
    ("07/12", "2027-12-07"),                     # ontem já é do ano que vem
    ("29/02", "2028-02-29"),
    ("10 de fevereiro", "2027-02-10"),
    ("11 de Fevereiro de 2027", "2027-02-11"),
    ("primeiro de março de 2027", "2027-03-01"),
    ("1º de março", "2027-03-01"),
    ("10/fev/2027", "2027-02-10"),
    ("10 fev. 2027", "2027-02-10"),
    ("até o dia 10/02", "2027-02-10"),
    ("sexta-feira, 12/02/2027", "2027-02-12"),
    ("12/02 (sexta)", "2027-02-12"),
])
def test_dia_vem_antes_do_mes(escrito, esperado):
    assert converter(escrito, date(2026, 12, 8)).isoformat() == esperado


@pytest.mark.parametrize("escrito", [
    None, "", "urgente", "em 30 dias", "fevereiro", "10", "02/13", "31/02/2027", "10 de festa",
    "10/02 ou 12/02", "10 a 15/02", "02/2027", "semana 7"])
def test_na_duvida_nao_escolhe(escrito):
    assert converter(escrito, date(2026, 12, 8)) is None


def test_confere_se_a_ia_so_copiou():
    assert esta_no_texto("10 de março", "Entregar em 10 de\nMarço, por favor")
    assert esta_no_texto("12/02", "Entregar em 12/02.")
    assert not esta_no_texto("02/12/2026", "Entregar em 12/02")
    assert not esta_no_texto("2/02", "Entregar em 12/02")
    assert not esta_no_texto("12/02", "Entregar em 12/02/2028")
