"""Tira o texto de um PDF. Não usa IA."""
import pymupdf


class PdfInvalido(Exception):
    pass


def ler_texto(conteudo: bytes) -> str:
    if not conteudo.startswith(b"%PDF-"):
        raise PdfInvalido("O arquivo não é um PDF.")
    try:
        with pymupdf.open(stream=conteudo, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise PdfInvalido("O PDF tem senha.")
            texto = "\n".join(pagina.get_text(sort=True) for pagina in pdf).strip()
    except (pymupdf.FileDataError, RuntimeError, ValueError) as erro:
        raise PdfInvalido("O PDF está corrompido.") from erro
    if not texto:
        raise PdfInvalido("O PDF não tem texto. Pedido escaneado ainda não é aceito.")
    return texto
