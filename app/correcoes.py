"""O que a pessoa pode mudar na conferência.

Toda correção fica no histórico, com o valor de antes e o de depois, e refaz os alertas.
"""
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from psycopg import Connection
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app import alertas


class NaoEncontrado(Exception):
    pass


class NaoPodeMudar(Exception):
    pass


class _Correcao(BaseModel):
    """Só muda o campo que foi enviado. Os outros ficam como estão."""
    model_config = ConfigDict(extra="forbid")


class CorrecaoPedido(_Correcao):
    cliente_id: int | None = None
    numero_cliente: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    prazo: date | None = None


class CorrecaoItem(_Correcao):
    # Sem "| None": dá para trocar o valor, mas não para apagar.
    produto_codigo: str = ""
    quantidade: Decimal = Field(default=Decimal(1), gt=0, max_digits=12, decimal_places=3)
    unidade: Literal["KG", "UN", "M"] = "KG"


class CorrecaoAlerta(_Correcao):
    resolvido: bool


def corrigir_pedido(con: Connection, pedido_id: int, correcao: CorrecaoPedido) -> None:
    _travar(con, pedido_id)
    novo = correcao.model_dump(exclude_unset=True)
    if "numero_cliente" in novo:
        novo["numero_cliente"] = novo["numero_cliente"] or None
    if novo.get("cliente_id") is not None:
        _um(con, "SELECT id FROM clientes WHERE id = %s", (novo["cliente_id"],), "Cliente não encontrado.")
    antes = _um(con, "SELECT cliente_id, numero_cliente, prazo FROM pedidos WHERE id = %s", (pedido_id,))
    depois = antes | novo
    if depois == antes:
        return
    con.execute(
        """UPDATE pedidos SET cliente_id = %(cliente_id)s, numero_cliente = %(numero_cliente)s, prazo = %(prazo)s
           WHERE id = %(id)s""", depois | {"id": pedido_id})
    _concluir(con, pedido_id, "pedido_corrigido", antes, depois)


def corrigir_item(con: Connection, pedido_id: int, item_id: int, correcao: CorrecaoItem) -> None:
    _travar(con, pedido_id)
    antes = _um(con,
                """SELECT i.id AS item_id, p.codigo AS produto_codigo, i.quantidade, i.unidade
                   FROM pedido_itens i LEFT JOIN produtos p ON p.id = i.produto_id
                   WHERE i.id = %s AND i.pedido_id = %s""", (item_id, pedido_id), "Item não encontrado.")
    novo = correcao.model_dump(exclude_unset=True)
    if "produto_codigo" in novo:
        # Escolher de novo o mesmo produto também vale: a pessoa confirmou a sugestão.
        produto = _um(con, "SELECT id FROM produtos WHERE codigo = %s", (novo["produto_codigo"],),
                      "Produto não encontrado.")
        con.execute("UPDATE pedido_itens SET produto_id = %s, confianca = 1, origem_match = 'manual' WHERE id = %s",
                    (produto["id"], item_id))
    depois = antes | novo
    con.execute("UPDATE pedido_itens SET quantidade = %s, unidade = %s WHERE id = %s",
                (depois["quantidade"], depois["unidade"], item_id))
    if depois != antes or "produto_codigo" in novo:
        _concluir(con, pedido_id, "item_corrigido", antes, depois)


def marcar_alerta(con: Connection, pedido_id: int, alerta_id: int, correcao: CorrecaoAlerta) -> None:
    _travar(con, pedido_id)
    antes = _um(con, "SELECT tipo, mensagem, resolvido FROM alertas WHERE id = %s AND pedido_id = %s",
                (alerta_id, pedido_id), "Alerta não encontrado. Atualize a página.")
    if antes["resolvido"] == correcao.resolvido:
        return
    con.execute("UPDATE alertas SET resolvido = %s WHERE id = %s", (correcao.resolvido, alerta_id))
    _concluir(con, pedido_id, "alerta_marcado", antes, antes | {"resolvido": correcao.resolvido})


def _travar(con: Connection, pedido_id: int) -> None:
    """Segura o pedido até o fim da correção, para duas pessoas não gravarem ao mesmo tempo."""
    pedido = _um(con, "SELECT status FROM pedidos WHERE id = %s FOR UPDATE", (pedido_id,), "Pedido não encontrado.")
    if pedido["status"] != "em_conferencia":
        raise NaoPodeMudar("Só dá para corrigir um pedido que está em conferência.")


def _concluir(con: Connection, pedido_id: int, acao: str, antes: dict, depois: dict) -> None:
    con.execute("INSERT INTO historico (pedido_id, acao, antes, depois) VALUES (%s, %s, %s, %s)",
                (pedido_id, acao, Jsonb(_texto(antes)), Jsonb(_texto(depois))))
    alertas.gerar(con, pedido_id)


def _texto(dados: dict) -> dict:
    """JSON não guarda data nem decimal, então eles viram texto."""
    return {k: str(v) if isinstance(v, (date, Decimal)) else v for k, v in dados.items()}


def _um(con: Connection, sql: str, parametros: tuple, mensagem: str = "Não encontrado.") -> dict:
    linha = con.execute(sql, parametros).fetchone()
    if linha is None:
        raise NaoEncontrado(mensagem)
    return linha
