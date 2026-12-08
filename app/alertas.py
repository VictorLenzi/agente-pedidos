"""Confere o pedido e aponta o que a pessoa precisa olhar. Não usa IA.

As regras leem o que já está gravado no banco. Por isso, quando alguém corrigir
o pedido, basta chamar gerar() de novo.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from psycopg import Connection


def gerar(con: Connection, pedido_id: int) -> None:
    """Refaz os alertas em aberto. Os que a pessoa já resolveu continuam como estão."""
    con.execute("DELETE FROM alertas WHERE pedido_id = %s AND NOT resolvido", (pedido_id,))
    for tipo, mensagem, item_id in [*_do_pedido(con, pedido_id), *_dos_itens(con, pedido_id)]:
        con.execute(
            """INSERT INTO alertas (pedido_id, item_id, tipo, mensagem)
               SELECT %(pedido)s, %(item)s, %(tipo)s, %(mensagem)s
               WHERE NOT EXISTS (
                   SELECT 1 FROM alertas WHERE pedido_id = %(pedido)s AND tipo = %(tipo)s
                   AND mensagem = %(mensagem)s AND item_id IS NOT DISTINCT FROM %(item)s::integer)""",
            {"pedido": pedido_id, "item": item_id, "tipo": tipo, "mensagem": mensagem})


def _do_pedido(con: Connection, pedido_id: int):
    p = con.execute(
        """SELECT cliente_id, numero_cliente, prazo,
                  (SELECT resposta_json->>'texto_suspeito' FROM extracoes
                   WHERE pedido_id = p.id ORDER BY id DESC LIMIT 1) AS texto_suspeito
           FROM pedidos p WHERE id = %s""", (pedido_id,)).fetchone()

    if p["cliente_id"] is None:
        yield "cliente_nao_encontrado", "O CNPJ do pedido não está no cadastro de clientes.", None
    if p["prazo"] is None:
        yield "prazo_ausente", "O pedido não informa a data de entrega.", None
    elif p["prazo"] < hoje():
        yield "prazo_vencido", f"O prazo {p['prazo']:%d/%m/%Y} já passou.", None
    if p["texto_suspeito"]:
        yield "texto_suspeito", f"O pedido tenta dar ordens ao sistema: \"{p['texto_suspeito']}\"", None
    if not p["numero_cliente"]:
        yield "numero_ausente", "Sem o número do pedido, não dá para saber se ele é repetido.", None
        return

    anterior = con.execute(
        """SELECT id FROM pedidos
           WHERE cliente_id = %s AND numero_cliente = %s AND id < %s AND status NOT IN ('recusado', 'erro')
           ORDER BY id LIMIT 1""", (p["cliente_id"], p["numero_cliente"], pedido_id)).fetchone()
    if anterior:
        yield ("pedido_duplicado",
               f"Este cliente já enviou o pedido {p['numero_cliente']}. Veja o registro {anterior['id']}.", None)


def _dos_itens(con: Connection, pedido_id: int):
    itens = con.execute(
        """SELECT i.id, i.texto_original, i.quantidade, i.unidade, i.produto_id,
                  p.codigo, p.unidade AS unidade_cadastro, p.estoque, p.ativo
           FROM pedido_itens i LEFT JOIN produtos p ON p.id = i.produto_id
           WHERE i.pedido_id = %s ORDER BY i.id""", (pedido_id,)).fetchall()
    if not itens:
        yield "pedido_sem_itens", "Nenhum item foi encontrado no pedido.", None

    # O mesmo produto pode aparecer em duas linhas. O estoque precisa cobrir a soma.
    pedido_por_produto = defaultdict(Decimal)
    for i in itens:
        if i["quantidade"] is None:
            yield "quantidade_ausente", f"Falta a quantidade de \"{i['texto_original']}\".", i["id"]
        if i["produto_id"] is None:
            yield "produto_nao_encontrado", f"\"{i['texto_original']}\" não foi encontrado no cadastro.", i["id"]
            continue
        if not i["ativo"]:
            yield "produto_inativo", f"{i['codigo']} está fora de linha.", i["id"]
        if i["unidade"] != i["unidade_cadastro"]:
            # Sem a mesma unidade não dá para comparar com o estoque.
            yield ("unidade_diferente",
                   f"O cliente pediu em {i['unidade'] or 'unidade não informada'}, "
                   f"mas {i['codigo']} é vendido em {i['unidade_cadastro']}.", i["id"])
        elif i["quantidade"] is not None:
            antes = pedido_por_produto[i["produto_id"]]
            pedido_por_produto[i["produto_id"]] += i["quantidade"]
            if antes <= i["estoque"] < pedido_por_produto[i["produto_id"]]:
                total = sum(x["quantidade"] for x in itens if x["produto_id"] == i["produto_id"]
                            and x["unidade"] == i["unidade"] and x["quantidade"] is not None)
                yield ("estoque_insuficiente",
                       f"{i['codigo']}: pediu {_numero(total)} {i['unidade']} e há {_numero(i['estoque'])} em estoque.",
                       i["id"])


def _numero(valor: Decimal) -> str:
    """1500.500 vira '1.500,5'."""
    inteiro, _, decimal = f"{valor:,.3f}".partition(".")
    decimal = decimal.rstrip("0")
    return inteiro.replace(",", ".") + (f",{decimal}" if decimal else "")


def hoje() -> date:
    return date.today()
