"""Confere o pedido e aponta o que a pessoa precisa olhar. Não usa IA.

As regras leem o que já está gravado no banco. Por isso, quando alguém corrigir
o pedido, basta chamar gerar() de novo.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from psycopg import Connection


def gerar(con: Connection, pedido_id: int) -> None:
    """Cria os alertas que faltam e apaga os que não valem mais.

    Quem continua valendo mantém o mesmo id, e os que a pessoa já resolveu ficam como estão.
    """
    agora = [*_do_pedido(con, pedido_id), *_dos_itens(con, pedido_id)]
    gravados = {(a["tipo"], a["mensagem"], a["item_id"]): a for a in con.execute(
        "SELECT id, tipo, mensagem, item_id, resolvido FROM alertas WHERE pedido_id = %s", (pedido_id,))}
    for chave, alerta in gravados.items():
        if chave not in agora and not alerta["resolvido"]:
            con.execute("DELETE FROM alertas WHERE id = %s", (alerta["id"],))
    for tipo, mensagem, item_id in agora:
        if (tipo, mensagem, item_id) not in gravados:
            con.execute("INSERT INTO alertas (pedido_id, item_id, tipo, mensagem) VALUES (%s, %s, %s, %s)",
                        (pedido_id, item_id, tipo, mensagem))


def _do_pedido(con: Connection, pedido_id: int):
    p = con.execute(
        """SELECT cliente_id, numero_cliente, prazo,
                  (SELECT resposta_json->>'texto_suspeito' FROM extracoes
                   WHERE pedido_id = p.id ORDER BY id DESC LIMIT 1) AS texto_suspeito,
                  (SELECT resposta_json->>'prazo_escrito' FROM extracoes
                   WHERE pedido_id = p.id ORDER BY id DESC LIMIT 1) AS prazo_escrito
           FROM pedidos p WHERE id = %s""", (pedido_id,)).fetchone()

    if p["cliente_id"] is None:
        yield "cliente_nao_encontrado", "O CNPJ do pedido não está no cadastro de clientes.", None
    if p["prazo"] is None:
        yield ("prazo_ausente",
               f"O prazo \"{p['prazo_escrito']}\" não é uma data clara. Preencha a data de entrega."
               if p["prazo_escrito"] else "O pedido não informa a data de entrega.", None)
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
