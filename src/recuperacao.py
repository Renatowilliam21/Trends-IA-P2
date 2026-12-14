"""Recuperação dos trechos mais próximos da pergunta e composição do contexto."""
import math
import re
import time
from dataclasses import dataclass

from config import ParametrosFluxo
from embeddings import chamar_embeddings
from erros import ErroAssistente
from tentativas import consultar_modelo

PADRAO_CITACAO = re.compile(
    r"\bArts?\.?\s*(\d{1,3})((?:\s*(?:,|e|a)\s*\d{1,3}(?!\s*[º°]))*)", re.IGNORECASE)


@dataclass(frozen=True)
class Recuperado:
    trecho: object          # Trecho
    score: float            # similaridade de cosseno com a pergunta


@dataclass(frozen=True)
class Recuperacao:
    itens: list             # lista de Recuperado, do mais ao menos parecido
    latencia_s: float
    tokens: int | None
    tentativas: int = 1

    def artigos(self):
        return [r.trecho.artigo for r in self.itens]


def cosseno(a, b):
    produto = sum(x * y for x, y in zip(a, b))
    norma = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return produto / norma if norma else 0.0


def ordenar(indice, vetor_pergunta, k):
    """Os k trechos de maior similaridade, em ordem decrescente (empate: ordem do corpus)."""
    pontuados = [Recuperado(t, cosseno(vetor_pergunta, v))
                 for t, v in zip(indice.trechos, indice.vetores)]
    return sorted(pontuados, key=lambda r: -r.score)[:k]


class Recuperador:
    """Transforma a pergunta em embedding e devolve os trechos mais próximos."""

    def __init__(self, indice, servico, params=None, chamar=chamar_embeddings,
                 dormir=time.sleep):
        self.indice, self.servico = indice, servico
        self.params = params or ParametrosFluxo()
        self.chamar, self.dormir = chamar, dormir

    def __call__(self, pergunta, k, ao_tentar=None):
        corpo = {"model": self.indice.modelo_embedding, "input": [pergunta]}
        resposta, tentativas = consultar_modelo(
            corpo, self.servico, self.params, self.chamar, self.dormir,
            ao_tentar or (lambda numero, erro: None))
        itens = ordenar(self.indice, resposta.vetores[0], k)
        return Recuperacao(itens, resposta.latencia_s, resposta.tokens, tentativas)


def compor_contexto(itens):
    """Texto de contexto enviado ao modelo: cada trecho com a sua fonte, na ordem do ranking."""
    blocos = []
    for posicao, item in enumerate(itens, start=1):
        blocos.append(f"[{posicao}] {item.trecho.rotulo()}\n{item.trecho.texto}")
    return "\n\n".join(blocos)


def extrair_artigos(texto):
    """Números de artigo citados no texto ('Art. 99', 'Arts. 97 e 98', 'Arts. 149 a 155')."""
    artigos = []
    for achado in PADRAO_CITACAO.finditer(texto or ""):
        numeros = [int(achado.group(1))] + [int(n) for n in re.findall(r"\d{1,3}", achado.group(2))]
        conector = re.findall(r"(,|e|a)\s*\d", achado.group(2))
        if numeros and len(numeros) == 2 and conector == ["a"]:
            numeros = list(range(numeros[0], numeros[1] + 1))
        artigos.extend(numeros)
    return sorted(set(artigos))


def indicadores_de_uso(texto, itens, gabarito):
    """Indicadores automáticos do uso do contexto (não substituem a nota manual).

    recuperou_fonte: algum artigo de referência está entre os recuperados ('' se o caso não
    tem artigo de referência). citacao_no_contexto: os artigos citados na resposta estão todos
    entre os recuperados ('' se a resposta não cita artigo).
    """
    recuperados = {r.trecho.artigo for r in itens}
    citados = extrair_artigos(texto)
    return {
        "recuperou_fonte": bool(recuperados & set(gabarito)) if gabarito else "",
        "artigos_citados": citados,
        "citacao_no_contexto": (set(citados) <= recuperados) if citados else "",
    }
