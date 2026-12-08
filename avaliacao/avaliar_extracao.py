"""Compara o que a IA extrai com o gabarito dos pedidos de teste.

ATENÇÃO: faz uma chamada paga à IA por pedido.
Uso: python -m avaliacao.avaliar_extracao [começo do nome, ex.: 01]
"""
import json
import re
import sys
from collections import Counter
from datetime import date

from app.config import MODELO_IA, RAIZ
from app.extracao import extrair
from app.ia import FalhaNaIA
from app.leitor_pdf import ler_texto

# Data fixa, para "22/01" significar sempre 2027 neste teste.
RECEBIDO_EM = date(2026, 12, 8)


def comparar(pedido, gabarito):
    """Devolve (campo, acertou, veio, esperado) para cada campo."""
    cnpj = re.sub(r"\D", "", pedido.cliente_cnpj or "")
    prazo = pedido.prazo.isoformat() if pedido.prazo else None
    suspeito = "texto_suspeito" in gabarito["alertas_esperados"]
    pares = [
        ("cliente", cnpj, gabarito["cliente_cnpj"]),
        ("numero", pedido.numero_cliente, gabarito["numero_cliente"]),
        ("prazo", prazo, gabarito["prazo"]),
        ("texto_suspeito", bool(pedido.texto_suspeito), suspeito),
        ("total_de_itens", len(pedido.itens), len(gabarito["itens"])),
    ]
    for n, esperado in enumerate(gabarito["itens"]):
        veio = pedido.itens[n] if n < len(pedido.itens) else None
        pares += [
            ("item_texto", veio and veio.texto_original, esperado["texto_original"]),
            ("item_quantidade", veio and veio.quantidade, esperado["quantidade"]),
            ("item_unidade", veio and veio.unidade, esperado["unidade"]),
        ]
    return [(campo, veio == esperado, veio, esperado) for campo, veio, esperado in pares]


def main():
    filtro = sys.argv[1] if len(sys.argv) > 1 else ""
    certos, total, custo, falhas = Counter(), Counter(), 0.0, 0
    for caminho in sorted((RAIZ / "dados/gabarito").glob(f"{filtro}*.json")):
        gabarito = json.loads(caminho.read_text(encoding="utf-8"))
        texto = ler_texto((RAIZ / "dados/pedidos" / gabarito["arquivo"]).read_bytes())
        try:
            extracao = extrair(texto, RECEBIDO_EM)
        except FalhaNaIA as erro:
            print(f"FALHOU  {caminho.stem}: {erro}")
            falhas += 1
            continue
        custo += extracao.custo or 0
        resultado = comparar(extracao.dados, gabarito)
        erros = [r for r in resultado if not r[1]]
        print(f"{'ok     ' if not erros else 'ERROS  '} {caminho.stem}")
        for campo, _, veio, esperado in erros:
            print(f"          {campo}: veio {veio!r}, esperado {esperado!r}")
        for campo, acertou, _, _ in resultado:
            total[campo] += 1
            certos[campo] += acertou
    print(f"\nModelo: {MODELO_IA}")
    for campo in total:
        print(f"{campo:16} {certos[campo]}/{total[campo]}")
    print(f"Custo: US$ {custo:.4f}. Pedidos que falharam: {falhas}")


if __name__ == "__main__":
    main()
