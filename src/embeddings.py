"""Chamada à API de embeddings, com medição de latência e de consumo."""
import time
from dataclasses import dataclass

import requests

from cliente import levantar_erro_http
from erros import ErroResposta, ErroServico

MODELO_EMBEDDING_PADRAO = "text-embedding-3-small"


@dataclass(frozen=True)
class RespostaEmbeddings:
    vetores: list
    latencia_s: float
    tokens: int | None


def url_embeddings(servico):
    """O endpoint de embeddings fica no mesmo servidor do endpoint de chat."""
    return servico.url.replace("/chat/completions", "/embeddings")


def extrair_vetores(dados, esperados):
    """Valida a resposta da API e devolve (vetores na ordem do envio, tokens)."""
    try:
        itens = sorted(dados["data"], key=lambda item: item["index"])
        vetores = [[float(x) for x in item["embedding"]] for item in itens]
    except (KeyError, TypeError, ValueError):
        raise ErroResposta("Resposta de embeddings em formato inesperado.")
    if len(vetores) != esperados or any(not v for v in vetores):
        raise ErroResposta("A API de embeddings devolveu uma quantidade inesperada de vetores.")
    uso = dados.get("usage") if isinstance(dados.get("usage"), dict) else {}
    tokens = uso.get("total_tokens", uso.get("prompt_tokens"))
    return vetores, tokens if isinstance(tokens, int) and not isinstance(tokens, bool) else None


def chamar_embeddings(corpo, servico):
    """Envia {'model', 'input': [textos]} e devolve os vetores. Levanta ErroAssistente.

    Tem a mesma assinatura de chamar_modelo, então o fluxo reaproveita a nova tentativa
    limitada para falhas transitórias.
    """
    cabecalhos = {"Authorization": f"Bearer {servico.chave}",
                  "Content-Type": "application/json"}
    inicio = time.perf_counter()
    try:
        resposta = requests.post(url_embeddings(servico), json=corpo, headers=cabecalhos,
                                 timeout=servico.timeout)
    except requests.exceptions.Timeout:
        raise ErroServico(f"O serviço não respondeu em {servico.timeout} segundos.",
                          transitorio=True)
    except requests.exceptions.ConnectionError:
        raise ErroServico("Sem conexão com o serviço. Verifique sua internet.",
                          transitorio=True)
    except requests.exceptions.RequestException:
        raise ErroServico("Falha de comunicação com o serviço.", transitorio=True)
    latencia = time.perf_counter() - inicio
    levantar_erro_http(resposta, corpo.get("model"))
    try:
        dados = resposta.json()
    except ValueError:
        raise ErroServico("Resposta do serviço em formato inesperado.")
    vetores, tokens = extrair_vetores(dados, len(corpo.get("input", [])))
    return RespostaEmbeddings(vetores, latencia, tokens)
