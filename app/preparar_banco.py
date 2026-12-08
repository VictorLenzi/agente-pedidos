"""Cria o banco, as tabelas e o cadastro fictício. Uso: python -m app.preparar_banco

Se as tabelas já existem, não mexe em nada.
"""
import sys

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import config


def preparar(url: str) -> bool:
    """Devolve False se o banco já estava pronto."""
    nome = conninfo_to_dict(url)["dbname"]
    # Para criar um banco é preciso entrar por outro. O "postgres" sempre existe.
    with psycopg.connect(make_conninfo(url, dbname="postgres"), autocommit=True) as con:
        if not con.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nome,)).fetchone():
            con.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(nome)))
    with psycopg.connect(url, autocommit=True) as con:
        if con.execute("SELECT to_regclass('pedidos')").fetchone()[0]:
            return False
        for caminho in sorted((config.RAIZ / "banco").glob("*.sql")):
            con.execute(caminho.read_text(encoding="utf-8"))
    return True


if __name__ == "__main__":
    if not config.DATABASE_URL:
        sys.exit("Falta DATABASE_URL. Copie .env.example para .env e preencha.")
    try:
        criou = preparar(config.DATABASE_URL)
    except psycopg.OperationalError as erro:
        sys.exit(f"Não foi possível entrar no PostgreSQL. Confira o DATABASE_URL no .env.\n{erro}")
    print("Banco pronto." if criou else "O banco já estava pronto. Nada foi alterado.")
