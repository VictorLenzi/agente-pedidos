"""Transforma a data escrita pelo cliente em data de verdade. Não usa IA.

O dia vem sempre antes do mês. Na dúvida, devolve None, e a pessoa preenche.
"""
import re
import unicodedata
from datetime import date

MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
DIA_DA_SEMANA = r"(?:segunda|terca|quarta|quinta|sexta)(?:[- ]feira)?|sabado|domingo"
ANTES = re.compile(rf"^(?:(?:ate|dia|em|para|o|a|no|{DIA_DA_SEMANA})\b[\s,:]*)+")
DEPOIS = re.compile(rf"[\s,]*\(?(?:{DIA_DA_SEMANA})?\)?[\s.]*$")

COM_NUMEROS = re.compile(r"(\d{1,2})\s*([/.-])\s*(\d{1,2})(?:\s*\2\s*(\d{4}|\d{2}))?")
POR_EXTENSO = re.compile(r"(\d{1,2}|primeiro)[oº°]?(?:\s+de\s+|\s+|/|-)([a-z]{3,9})\.?(?:(?:\s+de\s+|\s+|/|-)(\d{4}|\d{2}))?")
ANO_PRIMEIRO = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


def converter(escrito: str | None, recebido_em: date) -> date | None:
    """'12/02' vira 12 de fevereiro. Sem o ano, vale a próxima vez que a data acontece."""
    texto = _simplificar(escrito or "")
    texto = DEPOIS.sub("", ANTES.sub("", texto))
    if achou := ANO_PRIMEIRO.fullmatch(texto):
        ano, mes, dia = map(int, achou.groups())
        return _montar(ano, mes, dia)
    if achou := COM_NUMEROS.fullmatch(texto):
        dia, mes, ano = int(achou[1]), int(achou[3]), achou[4]
    elif achou := POR_EXTENSO.fullmatch(texto):
        dia = 1 if achou[1] == "primeiro" else int(achou[1])
        mes, ano = _numero_do_mes(achou[2]), achou[3]
    else:
        return None
    if ano:
        return _montar(int(ano) + (2000 if len(ano) == 2 else 0), mes, dia)
    # Olha alguns anos à frente por causa de 29 de fevereiro.
    possiveis = (_montar(recebido_em.year + n, mes, dia) for n in range(9))
    return next((d for d in possiveis if d and d >= recebido_em), None)


def esta_no_texto(escrito: str, texto: str) -> bool:
    """A data precisa estar inteira: '2/02' não vale se no pedido está '12/02'."""
    inteira = rf"(?<!\d)(?<!\d[/.-]){re.escape(_simplificar(escrito))}(?![/.-]?\d)"
    return re.search(inteira, _simplificar(texto)) is not None


def _simplificar(texto: str) -> str:
    """Minúsculas, sem acento e sem espaço repetido."""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


def _numero_do_mes(nome: str) -> int:
    """Aceita o nome inteiro ou as três primeiras letras. Zero quer dizer que não é um mês."""
    return next((n for n, mes in enumerate(MESES, 1) if nome in (mes, mes[:3])), 0)


def _montar(ano: int, mes: int, dia: int) -> date | None:
    try:
        return date(ano, mes, dia)
    except ValueError:
        return None
