"""Mostra como cada item do gabarito foi ligado a um produto, e se acertou.

ATENÇÃO: faz até uma chamada paga à IA por pedido. Só lê o banco.
Uso: python -m avaliacao.avaliar_produtos [começo do nome, ex.: 04]
"""
import sys
from collections import Counter

import psycopg
from psycopg.rows import dict_row

from app import config
from app.ia import FalhaNaIA
from app.produtos import escolher_com_ia, procurar_no_banco
from app.repositorio import buscar_cliente
from avaliacao import gabaritos


def main():
    filtro = sys.argv[1] if len(sys.argv) > 1 else ""
    certos, total, custo = Counter(), Counter(), 0.0
    with psycopg.connect(config.DATABASE_URL, row_factory=dict_row) as con:
        con.read_only = True
        for gabarito in gabaritos.ler("ajuste", filtro):
            cliente_id = buscar_cliente(con, gabarito["cliente_cnpj"])
            itens = procurar_no_banco(con, cliente_id, [i["texto_original"] for i in gabarito["itens"]])
            print(f"\n{gabarito['arquivo']}")
            try:
                resposta = escolher_com_ia(itens)
            except FalhaNaIA as erro:
                print(f"  FALHOU: {erro}")
                continue
            custo += (resposta.custo or 0) if resposta else 0
            for item, esperado in zip(itens, gabarito["itens"], strict=True):
                origem = item.origem or "nenhum"
                acertou = item.codigo == esperado["produto_codigo"]
                if esperado.get("ambiguo"):  # escolher e avisar que está em dúvida também vale
                    acertou = acertou or item.confianca < 0.5
                total[origem] += 1
                certos[origem] += acertou
                aviso = "" if acertou else f"   ERRADO, era {esperado['produto_codigo']}"
                print(f"  {item.texto[:44]:45} -> {item.codigo or '(nenhum)':11} por {origem}{aviso}")
    print(f"\nModelo: {config.MODELO_IA}")
    for origem in total:
        print(f"{origem:16} {certos[origem]}/{total[origem]}")
    print(f"Custo: US$ {custo:.4f}")


if __name__ == "__main__":
    main()
