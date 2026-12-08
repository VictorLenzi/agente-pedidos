"""Único lugar que fala com o ERP."""
import httpx

from app import config


class ErpRecusou(Exception):
    """O ERP leu o pedido e não aceitou. Nada foi gravado lá."""


class ErpSemResposta(Exception):
    """Não dá para saber se o ERP gravou. É seguro enviar de novo com a mesma chave."""


def conectar() -> httpx.Client:
    return httpx.Client(base_url=config.ERP_URL, timeout=10)


def enviar(chave: str, pedido: dict) -> str:
    """Devolve o número do pedido no ERP."""
    try:
        with conectar() as erp:
            r = erp.post("/erp/pedidos", json=pedido, headers={"Idempotency-Key": chave})
    except httpx.HTTPError as erro:
        raise ErpSemResposta("O ERP não respondeu.") from erro
    if r.status_code == 422:
        raise ErpRecusou("O ERP não aceitou os dados do pedido.")
    try:
        numero = r.json()["numero"] if r.status_code in (200, 201) else None
    except (ValueError, KeyError, TypeError):
        numero = None
    if not isinstance(numero, str) or not numero:
        raise ErpSemResposta(f"O ERP respondeu algo inesperado (código {r.status_code}).")
    return numero
