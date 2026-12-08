"""Aprovar, recusar e enviar ao ERP. É o único caminho de um pedido até o ERP."""
from typing import Annotated

from psycopg import Connection
from psycopg.errors import UniqueViolation
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, StringConstraints

from app import alertas, aprendizado, erp, repositorio
from app.correcoes import NaoPodeMudar, travar


class FalhaNoEnvio(Exception):
    pass


class Aprovacao(BaseModel):
    """Itens cujo nome, do jeito que o cliente escreveu, deve ser lembrado."""
    lembrar: list[int] = []


class Recusa(BaseModel):
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


def impedimentos(pedido: dict) -> list[str]:
    """O que falta para aprovar. Lista vazia quer dizer que pode."""
    itens = pedido["itens"]
    motivos = []
    if pedido["cliente_id"] is None:
        motivos.append("Escolha o cliente.")
    if not itens:
        motivos.append("O pedido não tem itens.")
    for n, i in enumerate(itens, 1):
        if i["produto_codigo"] is None:
            motivos.append(f"Item {n}: escolha o produto.")
        elif i["origem_match"] == "ia" and i["confianca"] < 0.5:
            motivos.append(f"Item {n}: a IA ficou em dúvida. Confirme ou troque o produto.")
        if i["quantidade"] is None:
            motivos.append(f"Item {n}: preencha a quantidade.")
        # "Já conferi" não basta aqui: 6 rolos não podem entrar no ERP como se fossem 6 kg.
        if i["produto_codigo"] and i["unidade"] != i["produto_unidade"]:
            motivos.append(f"Item {n}: passe a quantidade para {i['produto_unidade']}.")
    abertos = sum(not a["resolvido"] for a in pedido["alertas"])
    if abertos:
        motivos.append("Confira o alerta em aberto." if abertos == 1 else f"Confira os {abertos} alertas em aberto.")
    return motivos


def aprovar(con: Connection, pedido_id: int, lembrar: list[int]) -> list[str]:
    """Aprova, ou devolve o que falta."""
    travar(con, pedido_id)
    # O estoque e a data podem ter mudado desde a última conferência.
    alertas.gerar(con, pedido_id)
    pedido = repositorio.buscar_pedido(con, pedido_id)
    if motivos := impedimentos(pedido):
        return motivos
    try:
        con.execute("UPDATE pedidos SET status = 'aprovado' WHERE id = %s", (pedido_id,))
    except UniqueViolation as erro:
        raise NaoPodeMudar("Este pedido do cliente já foi aprovado em outro registro.") from erro
    aprendidos = aprendizado.lembrar(con, pedido, lembrar)
    repositorio.registrar(con, pedido_id, "aprovado", {"lembrou": aprendidos} if aprendidos else None)
    return []


def recusar(con: Connection, pedido_id: int, recusa: Recusa) -> None:
    travar(con, pedido_id)
    con.execute("UPDATE pedidos SET status = 'recusado' WHERE id = %s", (pedido_id,))
    repositorio.registrar(con, pedido_id, "recusado", {"motivo": recusa.motivo})


def enviar(banco: ConnectionPool, pedido_id: int) -> None:
    """Envia um pedido aprovado. Pode ser repetido: a chave é sempre a mesma."""
    with banco.connection() as con:
        pedido = repositorio.buscar_pedido(con, pedido_id)
        if pedido is None or pedido["status"] != "aprovado":
            raise NaoPodeMudar("Só dá para enviar um pedido aprovado.")
        chave = con.execute("SELECT chave_erp FROM pedidos WHERE id = %s", (pedido_id,)).fetchone()["chave_erp"]
    dados = {
        "cliente_cnpj": pedido["cnpj"],
        "numero_cliente": pedido["numero_cliente"],
        "prazo": pedido["prazo"] and pedido["prazo"].isoformat(),
        "itens": [{"produto": i["produto_codigo"], "quantidade": str(i["quantidade"]), "unidade": i["unidade"]}
                  for i in pedido["itens"]],
    }
    try:
        numero = erp.enviar(str(chave), dados)
        with banco.connection() as con:
            mudou = con.execute(
                "UPDATE pedidos SET status = 'enviado', numero_erp = %s WHERE id = %s AND status = 'aprovado'",
                (numero, pedido_id)).rowcount
            if mudou:
                repositorio.registrar(con, pedido_id, "enviado", {"numero_erp": numero})
    except erp.ErpRecusou as erro:
        # Nada foi gravado no ERP, então o pedido volta para a pessoa corrigir.
        with banco.connection() as con:
            con.execute("UPDATE pedidos SET status = 'em_conferencia' WHERE id = %s AND status = 'aprovado'", (pedido_id,))
            repositorio.registrar(con, pedido_id, "recusado_pelo_erp", {"motivo": str(erro), "enviado": dados})
        raise NaoPodeMudar(f"{erro} O pedido voltou para a conferência.") from erro
    except (erp.ErpSemResposta, UniqueViolation) as erro:
        motivo = str(erro) if isinstance(erro, erp.ErpSemResposta) else f"O ERP devolveu um número já usado: {numero}."
        with banco.connection() as con:
            repositorio.registrar(con, pedido_id, "falha_no_envio", {"motivo": motivo})
        raise FalhaNoEnvio(f"O pedido foi aprovado, mas ainda não foi enviado. {motivo}") from erro
