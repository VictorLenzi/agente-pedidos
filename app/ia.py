"""Único lugar do projeto que conversa com a IA.

A IA não acessa o banco nem o ERP: recebe um texto e devolve dados em um
formato fixo. O que ela devolve é sempre uma sugestão.
"""
import time
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel, ValidationError

from app.config import MODELO_IA

# Dólares por milhão de tokens (entrada, saída). Conferir se mudar de modelo.
PRECOS = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class Resposta[T: BaseModel]:
    dados: T
    modelo: str
    tokens: int
    custo: float | None
    duracao_ms: int


class FalhaNaIA(Exception):
    """A mensagem pode ser mostrada para quem está usando o sistema."""


def perguntar[T: BaseModel](instrucoes: str, conteudo: str, formato: type[T],
                            cliente: anthropic.Anthropic | None = None, esforco: str = "low") -> Resposta[T]:
    inicio = time.perf_counter()
    try:
        cliente = cliente or anthropic.Anthropic(timeout=120)
        resposta = cliente.messages.parse(
            model=MODELO_IA,
            max_tokens=16000,
            system=instrucoes,
            messages=[{"role": "user", "content": conteudo}],
            output_config={"effort": esforco},
            output_format=formato,
        )
    except anthropic.AuthenticationError as erro:
        raise FalhaNaIA("A chave da API de IA é inválida.") from erro
    except anthropic.RateLimitError as erro:
        raise FalhaNaIA("Limite de uso da IA atingido. Tente de novo em alguns minutos.") from erro
    except anthropic.APIStatusError as erro:
        raise FalhaNaIA(f"A IA recusou a chamada (código {erro.status_code}): {erro.message}") from erro
    except anthropic.APIConnectionError as erro:
        raise FalhaNaIA("Não foi possível conectar à IA.") from erro
    except ValidationError as erro:
        raise FalhaNaIA("A IA devolveu os dados fora do formato esperado.") from erro
    except (anthropic.AnthropicError, TypeError) as erro:
        # O SDK lança um destes dois quando não encontra nenhuma credencial.
        raise FalhaNaIA("Falta configurar o acesso à API de IA no .env.") from erro

    if resposta.stop_reason != "end_turn" or resposta.parsed_output is None:
        raise FalhaNaIA(f"A IA não concluiu a resposta ({resposta.stop_reason}).")

    uso = resposta.usage
    preco = PRECOS.get(MODELO_IA)
    return Resposta(
        dados=resposta.parsed_output,
        modelo=resposta.model,
        tokens=uso.input_tokens + uso.output_tokens,
        custo=(uso.input_tokens * preco[0] + uso.output_tokens * preco[1]) / 1_000_000 if preco else None,
        duracao_ms=round((time.perf_counter() - inicio) * 1000),
    )
