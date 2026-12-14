"""Índice vetorial do corpus: embeddings de cada trecho, salvos em um arquivo JSON."""
import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from config import RAIZ_PROJETO, ParametrosFluxo
from corpus import Trecho, hash_corpus
from embeddings import chamar_embeddings
from erros import ErroAssistente, ErroConfiguracao
from tentativas import consultar_modelo

ARQUIVO_PADRAO = RAIZ_PROJETO / "corpus" / "indice.json"
LOTE = 64


@dataclass(frozen=True)
class Indice:
    modelo_embedding: str
    hash_corpus: str
    criado_em: str
    trechos: list           # lista de Trecho
    vetores: list           # um vetor por trecho, na mesma ordem
    tokens_indexacao: int | None = None


def construir_indice(trechos, servico, modelo_embedding, chamar=chamar_embeddings,
                     params=None, dormir=time.sleep):
    """Gera os embeddings dos trechos (em lotes) e monta o índice. Levanta ErroAssistente."""
    params = params or ParametrosFluxo()
    vetores, tokens, algum_token = [], 0, False
    for inicio in range(0, len(trechos), LOTE):
        lote = trechos[inicio:inicio + LOTE]
        corpo = {"model": modelo_embedding, "input": [t.texto_indexado() for t in lote]}
        resposta, _ = consultar_modelo(corpo, servico, params, chamar, dormir,
                                       lambda numero, erro: None)
        vetores.extend(resposta.vetores)
        if resposta.tokens is not None:
            tokens, algum_token = tokens + resposta.tokens, True
    return Indice(modelo_embedding, hash_corpus(trechos),
                  datetime.now().astimezone().isoformat(timespec="seconds"),
                  list(trechos), vetores, tokens if algum_token else None)


def salvar_indice(indice, caminho=ARQUIVO_PADRAO):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    dados = {
        "modelo_embedding": indice.modelo_embedding,
        "hash_corpus": indice.hash_corpus,
        "criado_em": indice.criado_em,
        "tokens_indexacao": indice.tokens_indexacao,
        "trechos": [{"id": t.id, "artigo": t.artigo, "fonte": t.fonte, "secao": t.secao,
                     "texto": t.texto, "vetor": v}
                    for t, v in zip(indice.trechos, indice.vetores)],
    }
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return caminho


def carregar_indice(caminho=ARQUIVO_PADRAO):
    caminho = Path(caminho)
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        trechos = [Trecho(i["id"], int(i["artigo"]), i["fonte"], i["secao"], i["texto"])
                   for i in dados["trechos"]]
        vetores = [[float(x) for x in i["vetor"]] for i in dados["trechos"]]
        return Indice(dados["modelo_embedding"], dados["hash_corpus"], dados["criado_em"],
                      trechos, vetores, dados.get("tokens_indexacao"))
    except FileNotFoundError:
        raise ErroConfiguracao(f"Índice não encontrado: {caminho.name}. "
                               "Rode 'python src/assistente_p2.py indexar' antes.")
    except (OSError, ValueError, KeyError, TypeError):
        raise ErroConfiguracao(f"O índice {caminho.name} está ilegível ou incompleto. "
                               "Rode 'indexar' de novo.")


def conferir_indice(indice, trechos, modelo_embedding):
    """Recusa um índice que não corresponde ao corpus atual ou ao modelo configurado."""
    if indice.hash_corpus != hash_corpus(trechos):
        raise ErroConfiguracao("O índice não corresponde ao corpus atual (o corpus mudou). "
                               "Rode 'indexar' de novo.")
    if indice.modelo_embedding != modelo_embedding:
        raise ErroConfiguracao(
            f"O índice foi gerado com '{indice.modelo_embedding}', mas a configuração pede "
            f"'{modelo_embedding}'. Rode 'indexar' de novo.")
    if len(indice.vetores) != len(indice.trechos) or len({len(v) for v in indice.vetores}) != 1:
        raise ErroConfiguracao("O índice tem vetores inconsistentes. Rode 'indexar' de novo.")
