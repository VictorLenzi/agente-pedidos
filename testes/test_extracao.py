"""Testa a conversa com a IA sem chamar a IA de verdade (e sem gastar)."""
import json
from datetime import date

import anthropic
import httpx2
import pytest

from app.extracao import extrair
from app.ia import FalhaNaIA

PEDIDO = {"cliente_nome": "Teste", "cliente_cnpj": "00.000.001/0001-00", "numero_cliente": "1",
          "prazo_escrito": "12/02", "texto_suspeito": None,
          "itens": [{"texto_original": "malha pt", "quantidade": 35.5, "unidade": "KG"}]}


def ia_falsa(enviados, status=200, motivo="end_turn", texto=None):
    def responder(requisicao):
        enviados.append(json.loads(requisicao.content))
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "x", "message": "falhou"}})
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "stop_reason": motivo, "stop_sequence": None,
            "content": [{"type": "text", "text": texto or json.dumps(PEDIDO)}],
            "usage": {"input_tokens": 1000, "output_tokens": 500}})
    return anthropic.Anthropic(api_key="teste", max_retries=0, http_client=anthropic.DefaultHttpxClient(
        transport=httpx2.MockTransport(responder)))


def test_devolve_dados_e_custo(monkeypatch):
    monkeypatch.setattr("app.ia.MODELO_IA", "claude-opus-5-5")
    enviados = []
    r = extrair("entregar em 12/02", date(2026, 12, 8), ia_falsa(enviados))
    assert r.dados.prazo == date(2027, 2, 12)
    assert r.dados.itens[0].quantidade == 35.5
    assert r.tokens == 1500
    assert r.custo == pytest.approx(0.014)
    corpo = enviados[0]
    assert corpo["output_config"]["effort"] == "low"
    assert corpo["output_config"]["format"]["type"] == "json_schema"
    assert "<pedido>\nentregar em 12/02\n</pedido>" in corpo["messages"][0]["content"]


@pytest.mark.parametrize("opcoes", [
    {"status": 401}, {"status": 429}, {"status": 500}, {"motivo": "refusal"}, {"texto": '{"itens": 1}'}])
def test_problemas_viram_falha_explicada(opcoes):
    with pytest.raises(FalhaNaIA):
        extrair("x", date(2026, 12, 8), ia_falsa([], **opcoes))


def test_data_que_nao_esta_no_pedido_nao_vale():
    r = extrair("entregar em 02/12", date(2026, 12, 8), ia_falsa([]))
    assert (r.dados.prazo_escrito, r.dados.prazo) == ("12/02", None)
