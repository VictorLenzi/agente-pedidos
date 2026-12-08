"""Testa a localização dos itens dentro do PDF."""
import json

import pymupdf

from app import config
from app.leitor_pdf import localizar


def pdf_com(*linhas):
    with pymupdf.open() as pdf:
        pagina = pdf.new_page()
        for n, linha in enumerate(linhas):
            pagina.insert_text((50, 100 + 30 * n), linha)
        return pdf.tobytes()


def test_acha_todos_os_itens_dos_pedidos_de_exemplo():
    for caminho in sorted((config.RAIZ / "dados/gabarito").glob("*.json")):
        textos = [i["texto_original"] for i in json.loads(caminho.read_text(encoding="utf-8"))["itens"]]
        _, marcas = localizar((config.RAIZ / f"dados/pedidos/{caminho.stem}.pdf").read_bytes(), textos)
        assert {m["texto"] for m in marcas} == set(range(len(textos))), caminho.stem
        for m in marcas:
            assert 0 <= m["x"] and m["x"] + m["largura"] <= 1 and 0 <= m["y"] and m["y"] + m["altura"] <= 1


def test_itens_repetidos_ficam_em_lugares_diferentes():
    _, marcas = localizar(pdf_com("10 malha preta", "20 malha preta"), ["malha preta", "malha preta"])
    assert len(marcas) == 2 and marcas[0]["y"] < marcas[1]["y"]


def test_texto_que_nao_esta_no_pdf_fica_sem_marca():
    _, marcas = localizar(pdf_com("10 malha preta"), ["malha azul", "Malha PRETA,", "-"])
    assert [m["texto"] for m in marcas] == [1]
