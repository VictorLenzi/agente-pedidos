"""Lê o PDF: texto, imagem das páginas e onde cada trecho aparece. Não usa IA."""
import unicodedata
from contextlib import contextmanager
from threading import Lock

import pymupdf

LARGURA_DA_IMAGEM = 1400  # em pixels
_um_por_vez = Lock()  # o PyMuPDF não aceita duas leituras ao mesmo tempo


class PdfInvalido(Exception):
    pass


@contextmanager
def _abrir(conteudo: bytes):
    if not conteudo.startswith(b"%PDF-"):
        raise PdfInvalido("O arquivo não é um PDF.")
    try:
        with _um_por_vez, pymupdf.open(stream=conteudo, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise PdfInvalido("O PDF tem senha.")
            yield pdf
    except (pymupdf.FileDataError, RuntimeError, ValueError) as erro:
        raise PdfInvalido("O PDF está corrompido.") from erro


def ler_texto(conteudo: bytes) -> str:
    with _abrir(conteudo) as pdf:
        texto = "\n".join(pagina.get_text(sort=True) for pagina in pdf).strip()
    if not texto:
        raise PdfInvalido("O PDF não tem texto. Pedido escaneado ainda não é aceito.")
    return texto


def desenhar_pagina(conteudo: bytes, numero: int) -> bytes | None:
    """Imagem PNG da página. A primeira é a 0."""
    with _abrir(conteudo) as pdf:
        if not 0 <= numero < len(pdf):
            return None
        pagina = pdf[numero]
        escala = LARGURA_DA_IMAGEM / max(pagina.rect.width, pagina.rect.height / 2)
        return pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala), alpha=False).tobytes("png")


def localizar(conteudo: bytes, textos: list[str]) -> tuple[list[dict], list[dict]]:
    """Acha cada texto no PDF, comparando palavra por palavra.

    Devolve as páginas e as marcas. As posições vão de 0 a 1, para servir em qualquer tamanho de tela.
    Um texto que ocupa duas linhas tem duas marcas. Texto não encontrado fica sem marca.
    """
    paginas, palavras = [], []
    with _abrir(conteudo) as pdf:
        for n, pagina in enumerate(pdf):
            largura, altura = pagina.rect.width, pagina.rect.height
            desta = []
            for x0, y0, x1, y1, palavra, bloco, linha, _ in pagina.get_text("words"):
                caixa = pymupdf.Rect(x0, y0, x1, y1) * pagina.rotation_matrix
                desta.append({"palavra": _simples(palavra), "linha": (n, bloco, linha), "usada": False,
                              "x0": caixa.x0 / largura, "y0": caixa.y0 / altura,
                              "x1": caixa.x1 / largura, "y1": caixa.y1 / altura})
            paginas.append({"largura": largura, "altura": altura,
                            "texto_x0": min((p["x0"] for p in desta), default=0),
                            "texto_x1": max((p["x1"] for p in desta), default=1)})
            palavras += [p for p in desta if p["palavra"]]

    marcas, proxima = [], 0
    for indice, texto in enumerate(textos):
        procurada = [p for p in map(_simples, texto.split()) if p]
        inicio = _achar(palavras, procurada, proxima)
        if inicio is None:
            continue
        achadas = palavras[inicio:inicio + len(procurada)]
        proxima = inicio + len(procurada)  # os itens costumam vir na mesma ordem do papel
        linhas = {}
        for p in achadas:
            p["usada"] = True
            linhas.setdefault(p["linha"], []).append(p)
        for (pagina, _, _), grupo in linhas.items():
            x0, y0 = min(p["x0"] for p in grupo), min(p["y0"] for p in grupo)
            marcas.append({"texto": indice, "pagina": pagina, "x": x0, "y": y0,
                           "largura": max(p["x1"] for p in grupo) - x0, "altura": max(p["y1"] for p in grupo) - y0})
    return paginas, marcas


def _achar(palavras: list[dict], procurada: list[str], proxima: int) -> int | None:
    """Procura dali para a frente e, se não achar, desde o começo."""
    if not procurada:
        return None
    for inicio in [*range(proxima, len(palavras)), *range(proxima)]:
        trecho = palavras[inicio:inicio + len(procurada)]
        if [p["palavra"] for p in trecho] == procurada and not any(p["usada"] for p in trecho):
            return inicio
    return None


def _simples(palavra: str) -> str:
    """'Canário,' vira 'canario'."""
    sem_acento = unicodedata.normalize("NFD", palavra).encode("ascii", "ignore").decode()
    return sem_acento.lower().strip(".,;:!?()[]\"'-")
