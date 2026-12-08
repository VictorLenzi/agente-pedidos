"""Faz o papel do ERP da empresa. É outro sistema: tem o próprio banco e não usa nada da pasta app/.

Para rodar: python -m uvicorn erp_simulado.main:app --port 8020
"""
import os
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

app = FastAPI(title="ERP simulado")


class Item(BaseModel):
    produto: str = Field(min_length=1)
    quantidade: Decimal = Field(gt=0)
    unidade: Literal["KG", "UN", "M"]


class PedidoDeVenda(BaseModel):
    cliente_cnpj: str = Field(pattern=r"^\d{14}$")
    numero_cliente: str | None
    prazo: date | None
    itens: list[Item] = Field(min_length=1)


def conectar():
    caminho = os.getenv("ERP_BANCO") or Path(__file__).parent / "erp.db"
    con = sqlite3.connect(caminho, isolation_level=None, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS pedidos (
                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                       chave TEXT NOT NULL UNIQUE,
                       dados TEXT NOT NULL,
                       criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    return closing(con)


def numero(id_: int) -> str:
    return f"PV-{id_:06d}"


@app.post("/erp/pedidos", status_code=201)
def receber(pedido: PedidoDeVenda, resposta: Response,
            idempotency_key: Annotated[str, Header(min_length=8, max_length=100)]):
    """A mesma chave nunca cria dois pedidos: na segunda vez, devolve o número que já existe."""
    dados = pedido.model_dump_json()
    with conectar() as con:
        criou = con.execute("INSERT INTO pedidos (chave, dados) VALUES (?, ?) ON CONFLICT (chave) DO NOTHING",
                            (idempotency_key, dados)).rowcount == 1
        gravado = con.execute("SELECT id, dados FROM pedidos WHERE chave = ?", (idempotency_key,)).fetchone()
    if gravado["dados"] != dados:
        raise HTTPException(409, "Esta chave já foi usada em um pedido diferente.")
    if not criou:
        resposta.status_code = 200
    return {"numero": numero(gravado["id"])}


@app.get("/erp/pedidos")
def listar():
    with conectar() as con:
        linhas = con.execute("SELECT * FROM pedidos ORDER BY id DESC LIMIT 100").fetchall()
    return [{"numero": numero(p["id"]), "recebido_em_utc": p["criado_em"],
             "pedido": PedidoDeVenda.model_validate_json(p["dados"])} for p in linhas]
