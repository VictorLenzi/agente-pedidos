"""Escolhe quais pedidos de teste entram na medição."""
import json

from app.config import RAIZ


def ler(grupo: str = "ajuste", comeco: str = "") -> list[dict]:
    """Os da prova final só entram quando alguém pede pelo nome do grupo."""
    caminhos = sorted((RAIZ / "dados/gabarito").glob(f"{comeco}*.json"))
    gabaritos = [json.loads(c.read_text(encoding="utf-8")) for c in caminhos]
    return [g for g in gabaritos if g["grupo"] == grupo]


def ler_pdf(gabarito: dict) -> bytes:
    return (RAIZ / "dados/pedidos" / gabarito["arquivo"]).read_bytes()
