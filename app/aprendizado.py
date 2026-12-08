"""Lembra como cada cliente chama os nossos produtos.

Só aprende o que uma pessoa aprovou, e ela escolhe o que vale lembrar. Trocar um produto
porque faltou estoque, por exemplo, não deve valer para os próximos pedidos.
"""
from collections import defaultdict

from psycopg import Connection

from app.correcoes import NaoEncontrado
from app.produtos import por_apelido, por_codigo


def sugerir(con: Connection, pedido: dict) -> list[dict]:
    """O que dá para lembrar deste pedido. 'troca' avisa que muda algo já aprendido."""
    if pedido["cliente_id"] is None:
        return []
    por_texto = defaultdict(list)
    for i in pedido["itens"]:
        if i["origem_match"] in ("ia", "manual") and i["produto_codigo"]:
            por_texto[_limpar(i["texto_original"]).lower()].append(i)
    sugestoes = []
    for itens in por_texto.values():
        item, texto = itens[0], _limpar(itens[0]["texto_original"])
        if len({i["produto_codigo"] for i in itens}) > 1 or not _especifico(texto) or _ja_e_nosso(con, texto):
            continue
        atual = por_apelido(con, pedido["cliente_id"], texto)
        if atual is None or atual["codigo"] != item["produto_codigo"]:
            sugestoes.append({"item_id": item["id"], "texto": texto, "produto_codigo": item["produto_codigo"],
                              "produto_descricao": item["produto_descricao"], "troca": atual is not None})
    return sugestoes


def lembrar(con: Connection, pedido: dict, itens: list[int]) -> list[dict]:
    """Grava as sugestões escolhidas e devolve o que foi gravado."""
    escolhidas = [s for s in sugerir(con, pedido) if s["item_id"] in itens]
    for s in escolhidas:
        con.execute(
            """INSERT INTO codigos_cliente (cliente_id, codigo_ou_descricao, produto_id)
               SELECT %s, %s, id FROM produtos WHERE codigo = %s
               ON CONFLICT (cliente_id, lower(codigo_ou_descricao)) DO UPDATE SET produto_id = excluded.produto_id""",
            (pedido["cliente_id"], s["texto"], s["produto_codigo"]))
    return escolhidas


def listar(con: Connection) -> list[dict]:
    return con.execute(
        """SELECT a.id, a.cliente_id, a.codigo_ou_descricao AS texto, p.codigo AS produto_codigo,
                  p.descricao AS produto_descricao
           FROM codigos_cliente a JOIN produtos p ON p.id = a.produto_id ORDER BY lower(a.codigo_ou_descricao)"""
    ).fetchall()


def esquecer(con: Connection, apelido_id: int) -> None:
    if con.execute("DELETE FROM codigos_cliente WHERE id = %s", (apelido_id,)).rowcount == 0:
        raise NaoEncontrado("Apelido não encontrado.")


def _limpar(texto: str) -> str:
    return " ".join(texto.split())


def _especifico(texto: str) -> bool:
    """A busca compara cada palavra do pedido. Lembrar só 'moletom' pegaria qualquer moletom."""
    return " " in texto or (len(texto) >= 5 and any(c.isdigit() for c in texto))


def _ja_e_nosso(con: Connection, texto: str) -> bool:
    """O cliente usou o nosso código ou a nossa descrição, então não há apelido para aprender."""
    return por_codigo(con, texto) is not None or con.execute(
        "SELECT 1 FROM produtos WHERE lower(descricao) = lower(%s)", (texto,)).fetchone() is not None
