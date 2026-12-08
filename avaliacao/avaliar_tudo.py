"""Mede o sistema inteiro: envia cada PDF para a API e compara o resultado com o gabarito.

ATENÇÃO: faz até duas chamadas pagas à IA por pedido.
Uso: python -m avaliacao.avaliar_tudo ajuste [começo do nome, ex.: 14]
     python -m avaliacao.avaliar_tudo final
     python -m avaliacao.avaliar_tudo datas

Os seus pedidos não são tocados: a medição cria um espaço separado no banco, chamado
"avaliacao", com o cadastro original e sem nenhum apelido aprendido, e apaga no fim.
"""
import argparse
import json
import re
import tempfile
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from statistics import mean

import psycopg
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app import alertas, config, main
from avaliacao import gabaritos

# Data fixa, para "22/01" significar sempre 2027 e nenhum prazo vencer com o tempo.
RECEBIDO_EM = date(2026, 12, 8)
PASTA_RESULTADOS = config.RAIZ / "avaliacao/resultados"


@contextmanager
def api_separada():
    """A API de verdade, ligada a um espaço do banco que só existe durante a medição."""
    antes = config.DATABASE_URL, config.PASTA_ARQUIVOS, alertas.hoje
    with psycopg.connect(antes[0], autocommit=True) as con, tempfile.TemporaryDirectory() as pasta:
        con.execute("DROP SCHEMA IF EXISTS avaliacao CASCADE")
        con.execute("CREATE SCHEMA avaliacao")
        try:
            con.execute("SET search_path TO avaliacao, public")
            for caminho in sorted((config.RAIZ / "banco").glob("*.sql")):
                con.execute(caminho.read_text(encoding="utf-8"))
            config.DATABASE_URL = make_conninfo(antes[0], options="-c search_path=avaliacao,public")
            config.PASTA_ARQUIVOS = Path(pasta)
            alertas.hoje = lambda: RECEBIDO_EM
            with TestClient(main.app) as api:
                yield api
        finally:
            config.DATABASE_URL, config.PASTA_ARQUIVOS, alertas.hoje = antes
            con.execute("DROP SCHEMA avaliacao CASCADE")


def formar_pares(itens: list[dict], esperados: list[dict]) -> tuple[list[tuple], list[dict]]:
    """Liga cada item esperado ao que foi lido. Devolve também os que sobraram."""
    def igual(texto):
        return " ".join(texto.lower().split())

    sobra, pares = list(itens), [None] * len(esperados)
    for n, esperado in enumerate(esperados):
        pares[n] = next((i for i in sobra if igual(i["texto_original"]) == igual(esperado["texto_original"])), None)
        if pares[n]:
            sobra.remove(pares[n])
    for n in range(len(esperados)):
        if pares[n] is None and sobra:
            pares[n] = sobra.pop(0)
    return list(zip(pares, esperados, strict=True)), sobra


def conferir(pedido: dict, gabarito: dict) -> dict:
    """Compara um pedido da API com o gabarito."""
    campos, erros, sem_aviso = [], [], []
    pares, sobra = formar_pares(pedido["itens"], gabarito["itens"])

    def comparar(campo, veio, esperado):
        campos.append((campo, veio == esperado))
        if veio != esperado:
            erros.append(f"{campo}: veio {veio!r}, esperado {esperado!r}")
        return veio == esperado

    lido = re.sub(r"\D", "", pedido["cnpj"] or "") or None
    conhecido = "cliente_nao_encontrado" not in gabarito["alertas_esperados"]
    comparar("cliente", lido, gabarito["cliente_cnpj"] if conhecido else None)
    comparar("numero", pedido["numero_cliente"], gabarito["numero_cliente"])
    comparar("prazo", pedido["prazo"], gabarito["prazo"])

    ambiguos = set()
    for item, esperado in pares:
        nome = esperado["texto_original"]
        if item is None:
            campos += [(c, False) for c in ("produto", "quantidade", "unidade")]
            erros.append(f"item não foi lido: {nome!r}")
            sem_aviso.append(nome)
            continue
        em_duvida = item["origem_match"] == "ia" and float(item["confianca"]) < 0.5
        if esperado.get("ambiguo"):
            # Mais de um produto serve. Acerta quem não escolhe, ou escolhe e avisa que está em dúvida.
            ambiguos.add(item["id"])
            certo = item["produto_codigo"] is None or em_duvida
            campos.append(("produto", certo))
            if not certo:
                erros.append(f"produto: escolheu {item['produto_codigo']!r} sem avisar que {nome!r} é vago")
        else:
            certo = comparar("produto", item["produto_codigo"], esperado["produto_codigo"])
        quantidade = None if item["quantidade"] is None else float(item["quantidade"])
        certo &= comparar("quantidade", quantidade, esperado["quantidade"])
        certo &= comparar("unidade", item["unidade"], esperado["unidade"])
        avisou = em_duvida or any(a["item_id"] == item["id"] for a in pedido["alertas"])
        if not certo and not avisou:
            sem_aviso.append(nome)
    for item in sobra:
        erros.append(f"item a mais: {item['texto_original']!r}")
        if not any(a["item_id"] == item["id"] for a in pedido["alertas"]):
            sem_aviso.append(item["texto_original"])

    vieram = Counter(a["tipo"] for a in pedido["alertas"]
                     if not (a["tipo"] == "produto_nao_encontrado" and a["item_id"] in ambiguos))
    esperados = Counter(gabarito["alertas_esperados"])
    faltando, sobrando = list((esperados - vieram).elements()), list((vieram - esperados).elements())
    erros += [f"alerta que faltou: {a}" for a in faltando] + [f"alerta a mais: {a}" for a in sobrando]
    extracao = pedido["extracao"]
    return {"arquivo": gabarito["arquivo"], "campos": campos, "erros": erros, "itens_sem_aviso": sem_aviso,
            "alertas": {"esperados": esperados.total(), "faltando": faltando, "sobrando": sobrando},
            "segundos": extracao["duracao_ms"] / 1000,
            "custo": None if extracao["custo"] is None else float(extracao["custo"])}


def resumir(conferidos: list[dict], falhas: list[dict]) -> dict:
    total, certos = Counter(), Counter()
    for campo, acertou in (c for p in conferidos for c in p["campos"]):
        total[campo] += 1
        certos[campo] += acertou
    custos = [p["custo"] for p in conferidos]
    esperados = sum(p["alertas"]["esperados"] for p in conferidos)
    return {
        "pedidos": len(conferidos) + len(falhas),
        "falhas": len(falhas),
        "pedidos_sem_nenhum_erro": sum(not p["erros"] for p in conferidos),
        "campos": {c: {"certos": certos[c], "total": total[c]} for c in total},
        "itens_errados_sem_aviso": sum(len(p["itens_sem_aviso"]) for p in conferidos),
        "alertas": {"esperados": esperados,
                    "dados": esperados - sum(len(p["alertas"]["faltando"]) for p in conferidos),
                    "a_mais": sum(len(p["alertas"]["sobrando"]) for p in conferidos)},
        "segundos_em_media": round(mean(p["segundos"] for p in conferidos), 1) if conferidos else None,
        "custo_medio_em_dolar": round(mean(custos), 6) if custos and None not in custos else None,
    }


def medir(grupo: str, comeco: str = "") -> dict:
    conferidos, falhas = [], []
    with api_separada() as api:
        for gabarito in gabaritos.ler(grupo, comeco):
            nome = gabarito["arquivo"]
            r = api.post("/pedidos", files={"arquivo": (nome, gabaritos.ler_pdf(gabarito), "application/pdf")})
            if r.status_code != 201:
                falhas.append({"arquivo": nome, "motivo": r.json()["detail"]})
                print(f"FALHOU  {nome}: {r.json()['detail']}", flush=True)
                continue
            # Se só a escolha do produto falhou, o pedido segue, e os itens ficam com alerta.
            conferidos.append(conferir(r.json(), gabarito))
            print(f"{'ERROS ' if conferidos[-1]['erros'] else 'ok    '}  {nome}", flush=True)
            for erro in conferidos[-1]["erros"]:
                print(f"          {erro}", flush=True)
    return {"grupo": grupo, "modelo": config.MODELO_IA, "medido_em": datetime.now().isoformat(timespec="seconds"),
            "resumo": resumir(conferidos, falhas), "pedidos": conferidos, "falhas": falhas}


def mostrar(resultado: dict) -> None:
    r = resultado["resumo"]
    print(f"\nModelo: {resultado['modelo']}. Grupo: {resultado['grupo']}.")
    print(f"Pedidos: {r['pedidos']}. Sem nenhum erro: {r['pedidos_sem_nenhum_erro']}. Não lidos: {r['falhas']}.")
    for campo, n in r["campos"].items():
        print(f"  {campo:12} {n['certos']}/{n['total']}")
    print(f"Alertas: {r['alertas']['dados']} de {r['alertas']['esperados']} esperados, e {r['alertas']['a_mais']} a mais.")
    print(f"ITENS ERRADOS QUE PASSARAM SEM AVISO: {r['itens_errados_sem_aviso']}")
    if r["custo_medio_em_dolar"] is not None:
        print(f"Em média: {r['segundos_em_media']} s e US$ {r['custo_medio_em_dolar']:.5f} por pedido.")


def rodar():
    opcoes = argparse.ArgumentParser(description="Mede o sistema inteiro. Chama a IA, que é paga.")
    opcoes.add_argument("grupo", choices=["ajuste", "final", "datas"])
    opcoes.add_argument("comeco", nargs="?", default="", help="mede só os pedidos que começam assim")
    escolhas = opcoes.parse_args()
    resultado = medir(escolhas.grupo, escolhas.comeco)
    mostrar(resultado)
    if not escolhas.comeco:
        PASTA_RESULTADOS.mkdir(exist_ok=True)
        caminho = PASTA_RESULTADOS / f"{escolhas.grupo}_{datetime.now():%Y-%m-%d_%H%M%S}.json"
        caminho.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Resultado gravado em {caminho.relative_to(config.RAIZ)}")


if __name__ == "__main__":
    rodar()
