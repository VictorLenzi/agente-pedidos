"""Tudo o que lê ou grava no banco."""
import re
from decimal import Decimal

from psycopg import Connection
from psycopg.types.json import Jsonb

from app import alertas
from app.extracao import PedidoExtraido
from app.ia import Resposta
from app.produtos import Escolhas, Identificado


def criar_pedido(con: Connection, arquivo: str, hash_arquivo: str) -> int:
    return con.execute(
        "INSERT INTO pedidos (arquivo, hash_arquivo, status) VALUES (%s, %s, 'processando') RETURNING id",
        (arquivo, hash_arquivo),
    ).fetchone()["id"]


def buscar_cliente(con: Connection, cnpj: str | None) -> int | None:
    numeros = re.sub(r"\D", "", cnpj or "")
    cliente = con.execute("SELECT id FROM clientes WHERE cnpj = %s", (numeros,)).fetchone()
    return cliente["id"] if cliente else None


def salvar_extracao(con: Connection, pedido_id: int, cliente_id: int | None, extracao: Resposta[PedidoExtraido],
                    produtos: list[Identificado], escolha: Resposta[Escolhas] | None) -> None:
    p = extracao.dados
    con.execute(
        """UPDATE pedidos SET cliente_id = %s, numero_cliente = %s, prazo = %s, status = 'em_conferencia'
           WHERE id = %s""",
        (cliente_id, p.numero_cliente, p.prazo, pedido_id),
    )
    for item, produto in zip(p.itens, produtos, strict=True):
        # Quantidade zero ou negativa não faz sentido: fica vazia para a pessoa preencher.
        valida = item.quantidade is not None and item.quantidade > 0
        con.execute(
            """INSERT INTO pedido_itens
               (pedido_id, texto_original, quantidade, unidade, produto_id, confianca, origem_match)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (pedido_id, item.texto_original, Decimal(str(item.quantidade)) if valida else None, item.unidade,
             produto.produto_id, produto.confianca, produto.origem),
        )
    # Uma linha por pedido, somando a leitura e a escolha dos produtos.
    chamadas = [extracao, escolha] if escolha else [extracao]
    custos = [c.custo for c in chamadas]
    resposta = p.model_dump(mode="json") | {"escolhas": escolha.dados.model_dump()["escolhas"] if escolha else []}
    con.execute(
        """INSERT INTO extracoes (pedido_id, modelo, resposta_json, tokens, custo, duracao_ms)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (pedido_id, extracao.modelo, Jsonb(resposta), sum(c.tokens for c in chamadas),
         None if None in custos else sum(custos), sum(c.duracao_ms for c in chamadas)),
    )
    alertas.gerar(con, pedido_id)
    registrar(con, pedido_id, "extraido")


def marcar_erro(con: Connection, pedido_id: int, motivo: str) -> None:
    con.execute("UPDATE pedidos SET status = 'erro' WHERE id = %s", (pedido_id,))
    registrar(con, pedido_id, "erro", {"motivo": motivo})


def registrar(con: Connection, pedido_id: int, acao: str, depois: dict | None = None) -> None:
    con.execute("INSERT INTO historico (pedido_id, acao, depois) VALUES (%s, %s, %s)",
                (pedido_id, acao, Jsonb(depois) if depois else None))


def listar_pedidos(con: Connection, status: str | None) -> list[dict]:
    return con.execute(
        """SELECT p.id, c.nome AS cliente, p.numero_cliente, p.prazo, p.status, p.numero_erp, p.criado_em,
                  (SELECT count(*) FROM pedido_itens i WHERE i.pedido_id = p.id) AS itens,
                  ARRAY(SELECT a.tipo FROM alertas a WHERE a.pedido_id = p.id AND NOT a.resolvido
                        ORDER BY a.id) AS alertas
           FROM pedidos p LEFT JOIN clientes c ON c.id = p.cliente_id
           WHERE %(status)s::text IS NULL OR p.status = %(status)s
           ORDER BY p.id DESC LIMIT 100""",
        {"status": status},
    ).fetchall()


def buscar_pedido(con: Connection, pedido_id: int) -> dict | None:
    pedido = con.execute(
        """SELECT p.id, p.cliente_id, c.nome AS cliente, c.cnpj, p.numero_cliente, p.prazo, p.status, p.numero_erp,
                  p.arquivo, p.criado_em
           FROM pedidos p LEFT JOIN clientes c ON c.id = p.cliente_id WHERE p.id = %s""",
        (pedido_id,),
    ).fetchone()
    if pedido is None:
        return None
    pedido["itens"] = con.execute(
        """SELECT i.id, i.texto_original, i.quantidade, i.unidade, p.codigo AS produto_codigo,
                  p.descricao AS produto_descricao, p.unidade AS produto_unidade, p.estoque,
                  i.confianca, i.origem_match
           FROM pedido_itens i LEFT JOIN produtos p ON p.id = i.produto_id
           WHERE i.pedido_id = %s ORDER BY i.id""",
        (pedido_id,),
    ).fetchall()
    pedido["alertas"] = con.execute(
        "SELECT id, item_id, tipo, mensagem, resolvido FROM alertas WHERE pedido_id = %s ORDER BY id",
        (pedido_id,),
    ).fetchall()
    pedido["extracao"] = con.execute(
        """SELECT modelo, tokens, custo, duracao_ms, resposta_json->>'texto_suspeito' AS texto_suspeito
           FROM extracoes WHERE pedido_id = %s ORDER BY id DESC LIMIT 1""",
        (pedido_id,),
    ).fetchone()
    # Como a IA entendeu cada item, antes de escolher o produto.
    escolhas = con.execute(
        "SELECT resposta_json->'escolhas' AS escolhas FROM extracoes WHERE pedido_id = %s ORDER BY id DESC LIMIT 1",
        (pedido_id,)).fetchone()
    entendeu = {e["item"]: e["interpretacao"] for e in (escolhas and escolhas["escolhas"]) or []}
    for n, item in enumerate(pedido["itens"]):
        item["interpretacao"] = entendeu.get(n) or None
    pedido["etapas"] = {h["acao"]: h["quando"] for h in con.execute(
        """SELECT acao, max(criado_em) AS quando FROM historico
           WHERE pedido_id = %s AND acao IN ('extraido', 'aprovado', 'enviado', 'recusado') GROUP BY acao""",
        (pedido_id,))}
    # Por que o pedido foi recusado, não foi lido ou não foi enviado.
    motivo = con.execute(
        """SELECT depois->>'motivo' AS motivo FROM historico
           WHERE pedido_id = %s AND acao = %s ORDER BY id DESC LIMIT 1""",
        (pedido_id, {"aprovado": "falha_no_envio"}.get(pedido["status"], pedido["status"])),
    ).fetchone()
    pedido["motivo"] = motivo and motivo["motivo"]
    return pedido


def buscar_produtos(con: Connection, busca: str) -> list[dict]:
    """Primeiro quem tem o código começando pela busca, depois as descrições mais parecidas."""
    return con.execute(
        """SELECT codigo, descricao, unidade, estoque, ativo FROM produtos
           ORDER BY starts_with(codigo, upper(%(busca)s)) DESC,
                    word_similarity(lower(%(busca)s), lower(descricao)) DESC, ativo DESC, codigo
           LIMIT 8""", {"busca": busca}).fetchall()


def listar_produtos(con: Connection) -> list[dict]:
    return con.execute("SELECT codigo, descricao, unidade, estoque, ativo FROM produtos ORDER BY codigo").fetchall()


def resumo(con: Connection) -> dict:
    """Números do topo da lista. As médias consideram os pedidos que a IA conseguiu ler."""
    return con.execute(
        """SELECT count(*) FILTER (WHERE status = 'em_conferencia') AS para_conferir,
                  count(*) FILTER (WHERE status = 'enviado') AS enviados,
                  (SELECT avg(duracao_ms)::float / 1000 FROM extracoes) AS segundos_por_leitura,
                  (SELECT avg(custo)::float FROM extracoes) AS custo_por_leitura
           FROM pedidos""").fetchone()
