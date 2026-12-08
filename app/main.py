"""Rotas da API. Para rodar: python -m uvicorn app.main:app --reload --port 8010"""
import hashlib
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import config, repositorio
from app.extracao import extrair
from app.ia import FalhaNaIA
from app.leitor_pdf import PdfInvalido, ler_texto
from app.produtos import escolher_com_ia, procurar_no_banco

Status = Literal["recebido", "processando", "em_conferencia", "aprovado", "enviado", "erro", "recusado"]


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    if not config.DATABASE_URL:
        raise RuntimeError("Falta DATABASE_URL. Copie .env.example para .env e preencha.")
    with ConnectionPool(config.DATABASE_URL, kwargs={"row_factory": dict_row}, open=False) as banco:
        banco.wait(timeout=10)
        app.state.banco = banco
        yield


app = FastAPI(title="Agente de entrada de pedidos", lifespan=ciclo_de_vida)


@app.post("/pedidos", status_code=201)
def receber_pedido(arquivo: UploadFile):
    conteudo = arquivo.file.read(config.TAMANHO_MAXIMO + 1)
    if len(conteudo) > config.TAMANHO_MAXIMO:
        raise HTTPException(413, "O arquivo passa de 10 MB.")
    try:
        texto = ler_texto(conteudo)
    except PdfInvalido as erro:
        raise HTTPException(422, str(erro)) from erro

    # O nome no disco vem do conteúdo, nunca do nome que a pessoa enviou.
    hash_arquivo = hashlib.sha256(conteudo).hexdigest()
    nome = f"{hash_arquivo}.pdf"
    config.PASTA_ARQUIVOS.mkdir(exist_ok=True)
    (config.PASTA_ARQUIVOS / nome).write_bytes(conteudo)

    banco = app.state.banco
    with banco.connection() as con:
        pedido_id = repositorio.criar_pedido(con, nome, hash_arquivo)
    try:
        # As chamadas à IA demoram, por isso nenhuma conexão com o banco fica aberta durante elas.
        extracao = extrair(texto, recebido_em=date.today())
        with banco.connection() as con:
            cliente_id = repositorio.buscar_cliente(con, extracao.dados.cliente_cnpj)
            produtos = procurar_no_banco(con, cliente_id, [i.texto_original for i in extracao.dados.itens])
        falha_na_escolha = escolha = None
        try:
            escolha = escolher_com_ia(produtos)
        except FalhaNaIA as erro:
            # O pedido já foi lido. Os itens sem produto ficam para a pessoa escolher.
            falha_na_escolha = str(erro)
        with banco.connection() as con:
            repositorio.salvar_extracao(con, pedido_id, cliente_id, extracao, produtos, escolha)
            if falha_na_escolha:
                repositorio.registrar(con, pedido_id, "falha_na_escolha", {"motivo": falha_na_escolha})
    except Exception as erro:
        motivo = str(erro) if isinstance(erro, FalhaNaIA) else "Erro interno ao processar o pedido."
        with banco.connection() as con:
            repositorio.marcar_erro(con, pedido_id, motivo)
        if isinstance(erro, FalhaNaIA):
            raise HTTPException(502, {"pedido_id": pedido_id, "motivo": motivo}) from erro
        raise
    return ver_pedido(pedido_id)


@app.get("/pedidos")
def listar_pedidos(status: Status | None = None):
    with app.state.banco.connection() as con:
        return repositorio.listar_pedidos(con, status)


@app.get("/pedidos/{pedido_id}")
def ver_pedido(pedido_id: int):
    with app.state.banco.connection() as con:
        pedido = repositorio.buscar_pedido(con, pedido_id)
    if pedido is None:
        raise HTTPException(404, "Pedido não encontrado.")
    return pedido


@app.get("/pedidos/{pedido_id}/arquivo")
def ver_arquivo(pedido_id: int):
    caminho = config.PASTA_ARQUIVOS / ver_pedido(pedido_id)["arquivo"]
    if not caminho.is_file():
        raise HTTPException(404, "O arquivo original não está mais no disco.")
    return FileResponse(caminho, media_type="application/pdf")
