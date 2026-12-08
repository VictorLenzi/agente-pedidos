"""Rotas da API. Para rodar: python -m uvicorn app.main:app --reload --port 8010"""
import hashlib
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import alertas, aprendizado, aprovacao, config, correcoes, repositorio
from app.extracao import extrair
from app.ia import FalhaNaIA
from app.leitor_pdf import PdfInvalido, desenhar_pagina, ler_texto, localizar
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


@app.exception_handler(correcoes.NaoEncontrado)
def nao_encontrado(_, erro):
    return JSONResponse({"detail": str(erro)}, 404)


@app.exception_handler(correcoes.NaoPodeMudar)
def nao_pode_mudar(_, erro):
    return JSONResponse({"detail": str(erro)}, 409)


@app.exception_handler(aprovacao.FalhaNoEnvio)
def falha_no_envio(_, erro):
    return JSONResponse({"detail": str(erro)}, 502)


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
        extracao = extrair(texto, recebido_em=alertas.hoje())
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
        aberto = pedido["status"] == "em_conferencia"
        pedido["impedimentos"] = aprovacao.impedimentos(pedido) if aberto else []
        pedido["aprendizado"] = aprendizado.sugerir(con, pedido) if aberto else []
    return pedido


@app.get("/pedidos/{pedido_id}/arquivo")
def ver_arquivo(pedido_id: int):
    return FileResponse(_caminho(ver_pedido(pedido_id)), media_type="application/pdf")


@app.get("/pedidos/{pedido_id}/documento")
def ver_documento(pedido_id: int):
    """Tamanho das páginas e onde cada item aparece nelas."""
    pedido = ver_pedido(pedido_id)
    textos = [i["texto_original"] for i in pedido["itens"]]
    suspeito = pedido["extracao"] and pedido["extracao"]["texto_suspeito"]
    paginas, marcas = localizar(_caminho(pedido).read_bytes(), textos + [suspeito] * bool(suspeito))
    donos = [i["id"] for i in pedido["itens"]] + [None]  # sem dono: é o trecho suspeito
    return {"paginas": paginas, "marcas": [{"item_id": donos[m.pop("texto")], **m} for m in marcas]}


@app.get("/pedidos/{pedido_id}/paginas/{pagina}")
def ver_pagina(pedido_id: int, pagina: int):
    imagem = desenhar_pagina(_caminho(ver_pedido(pedido_id)).read_bytes(), pagina)
    if imagem is None:
        raise HTTPException(404, "Página não encontrada.")
    return Response(imagem, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


def _caminho(pedido: dict):
    caminho = config.PASTA_ARQUIVOS / pedido["arquivo"]
    if not caminho.is_file():
        raise HTTPException(404, "O arquivo original não está mais no disco.")
    return caminho


@app.patch("/pedidos/{pedido_id}")
def corrigir_pedido(pedido_id: int, correcao: correcoes.CorrecaoPedido):
    with app.state.banco.connection() as con:
        correcoes.corrigir_pedido(con, pedido_id, correcao)
    return ver_pedido(pedido_id)


@app.patch("/pedidos/{pedido_id}/itens/{item_id}")
def corrigir_item(pedido_id: int, item_id: int, correcao: correcoes.CorrecaoItem):
    with app.state.banco.connection() as con:
        correcoes.corrigir_item(con, pedido_id, item_id, correcao)
    return ver_pedido(pedido_id)


@app.patch("/pedidos/{pedido_id}/alertas/{alerta_id}")
def marcar_alerta(pedido_id: int, alerta_id: int, correcao: correcoes.CorrecaoAlerta):
    with app.state.banco.connection() as con:
        correcoes.marcar_alerta(con, pedido_id, alerta_id, correcao)
    return ver_pedido(pedido_id)


@app.get("/produtos")
def buscar_produtos(busca: str | None = Query(None, min_length=2, max_length=100)):
    """Com busca, os 8 mais parecidos. Sem busca, o cadastro inteiro."""
    with app.state.banco.connection() as con:
        if busca is None:
            return repositorio.listar_produtos(con)
        return repositorio.buscar_produtos(con, busca.strip())


@app.get("/clientes")
def listar_clientes():
    with app.state.banco.connection() as con:
        return con.execute("SELECT id, nome, cnpj FROM clientes ORDER BY nome").fetchall()


@app.post("/pedidos/{pedido_id}/aprovar")
def aprovar(pedido_id: int, dados: aprovacao.Aprovacao | None = None):
    with app.state.banco.connection() as con:
        faltas = aprovacao.aprovar(con, pedido_id, dados.lembrar if dados else [])
    if faltas:
        raise HTTPException(409, "Ainda não dá para aprovar. " + " ".join(faltas))
    return enviar(pedido_id)


@app.post("/pedidos/{pedido_id}/enviar")
def enviar(pedido_id: int):
    """Tenta de novo um pedido aprovado que não chegou ao ERP."""
    aprovacao.enviar(app.state.banco, pedido_id)
    return ver_pedido(pedido_id)


@app.post("/pedidos/{pedido_id}/recusar")
def recusar(pedido_id: int, recusa: aprovacao.Recusa):
    with app.state.banco.connection() as con:
        aprovacao.recusar(con, pedido_id, recusa)
    return ver_pedido(pedido_id)


@app.get("/apelidos")
def listar_apelidos():
    with app.state.banco.connection() as con:
        return aprendizado.listar(con)


@app.delete("/apelidos/{apelido_id}")
def esquecer_apelido(apelido_id: int):
    with app.state.banco.connection() as con:
        aprendizado.esquecer(con, apelido_id)
        return aprendizado.listar(con)


@app.get("/resumo")
def resumo():
    with app.state.banco.connection() as con:
        return repositorio.resumo(con)
