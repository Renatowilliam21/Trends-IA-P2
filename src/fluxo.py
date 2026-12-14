"""Fluxo rastreável de um caso em uma configuração, em três etapas (quatro com RAG).

1. preparar_pergunta : valida e normaliza a pergunta (entrada: texto; saída: texto limpo).
1b. recuperar_contexto (só com RAG): embedding da pergunta e busca dos k trechos mais próximos
                       (entrada: pergunta limpa; saída: trechos, scores e consumo).
2. consultar_modelo  : chama o LLM, com nova tentativa limitada para falhas transitórias
                       (entrada: pergunta limpa, contexto se houver e configuração; saída:
                       resposta e consumo).
3. organizar_resposta: valida o formato e extrai o texto a avaliar (saída: texto e indicadores).

Cada etapa registra início, resultado, duração e erro. A situação final do caso é uma de:
concluido, parcial (formato fora do esperado, mas resposta aproveitada), falha (a etapa de
consulta ou de organização não produziu resposta) e interrompido (pergunta inválida, o
modelo nem foi chamado).
"""
import json
import time
from dataclasses import replace

from cliente import chamar_modelo
from config import ParametrosFluxo
from erros import ErroAssistente, ErroConfiguracao, ErroEntrada, ErroServico
from formato import processar
from prompts import montar_corpo, versao_prompt
from recuperacao import compor_contexto, indicadores_de_uso
from registro import Registro, limpar
from tentativas import ESPERA_MAXIMA_S, consultar_modelo  # noqa: F401


def preparar_pergunta(pergunta, max_caracteres):
    """Etapa 1. Remove espaços repetidos e recusa entrada vazia ou longa demais."""
    texto = " ".join((pergunta or "").split())
    if not texto:
        raise ErroEntrada("A pergunta está vazia.")
    if len(texto) > max_caracteres:
        raise ErroEntrada(f"A pergunta tem {len(texto)} caracteres; o máximo é {max_caracteres}.")
    return texto


def _etapa(registro, contexto_registro, nome, funcao, resumir=None):
    registro.evento(**contexto_registro, etapa=nome, evento="inicio")
    inicio = time.perf_counter()
    try:
        resultado = funcao()
    except ErroAssistente as erro:
        registro.evento(**contexto_registro, etapa=nome, evento="fim", resultado="erro",
                        duracao_s=round(time.perf_counter() - inicio, 3),
                        erro=f"{type(erro).__name__}: {erro}")
        raise
    registro.evento(**contexto_registro, etapa=nome, evento="fim", resultado="ok",
                    duracao_s=round(time.perf_counter() - inicio, 3),
                    resumo=resumir(resultado) if resumir else "")
    return resultado


def executar_fluxo(caso, config, servico, execucao_id, repeticao=1, chamar=chamar_modelo,
                   params=None, registro=None, dormir=time.sleep, pergunta=None,
                   agora=None, sinal=None, recuperador=None):
    """Roda as três etapas e devolve o registro do caso (nunca levanta erro previsto).

    `pergunta` permite substituir o texto do caso (usado na demonstração de entrada vazia).
    `agora` é uma função que devolve a data em texto, para o registro.
    `sinal` (dict opcional) recebe 'servico_falhou' e 'fatal' quando a consulta falha, para o
    executor decidir se encerra a execução.
    `recuperador` (obrigatório se config.rag) é chamado como recuperador(pergunta, k) e devolve
    uma Recuperacao; a recuperação é uma etapa própria, entre a preparação e a consulta.
    """
    params = params or ParametrosFluxo()
    registro = registro if registro is not None else Registro()
    inicio_total = time.perf_counter()
    linha = {
        "execucao_id": execucao_id, "caso_id": caso.id, "tipo": caso.tipo,
        "categoria": getattr(caso, "categoria", ""), "configuracao": config.nome,
        "repeticao": repeticao, "data": agora() if agora else "", "modelo": servico.modelo,
        "parametros": json.dumps(config.parametros(), ensure_ascii=False, sort_keys=True),
        "versao_prompt": versao_prompt(config), "situacao_final": "", "chamadas": 0,
        "tempo_total_s": "", "latencia_s": "", "tokens_entrada": "", "tokens_saida": "",
        "tokens_total": "", "consumo_medida": "chamadas", "consumo_valor": 0,
        "formato_valido": "", "motivo_formato": "", "recusa_detectada": "",
        "erro": "", "resposta": "", "nota": "", "observacao": "",
        "recuperados": "", "latencia_recuperacao_s": "", "tokens_embedding": "",
        "contexto_chars": "", "recuperou_fonte": "", "artigos_citados": "",
        "citacao_no_contexto": "",
    }
    contexto_registro = {"execucao_id": execucao_id, "caso_id": caso.id,
                "categoria": linha["categoria"],
                "configuracao": config.nome, "repeticao": repeticao,
                "versao_prompt": linha["versao_prompt"]}
    situacao, erro_final = "concluido", None

    def terminar():
        linha["situacao_final"] = situacao
        linha["tempo_total_s"] = round(time.perf_counter() - inicio_total, 3)
        if erro_final is not None:
            linha["erro"] = limpar(f"{type(erro_final).__name__}: {erro_final}")
        if linha["consumo_medida"] == "chamadas":
            linha["consumo_valor"] = linha["chamadas"]
        registro.evento(**contexto_registro, etapa="caso", evento="fim", situacao_final=situacao,
                        duracao_s=linha["tempo_total_s"], chamadas=linha["chamadas"],
                        tokens_total=linha["tokens_total"],
                        erro=linha["erro"], resultado="ok" if situacao in
                        ("concluido", "parcial") else "erro")
        return linha

    # Etapa 1
    try:
        texto = _etapa(registro, contexto_registro, "preparar_pergunta",
                       lambda: preparar_pergunta(pergunta if pergunta is not None
                                                 else caso.pergunta, params.max_caracteres),
                       lambda t: f"{len(t)} caracteres")
    except ErroEntrada as erro:
        situacao, erro_final = "interrompido", erro
        return terminar()

    def falha_de_servico(erro, tentadas):
        nonlocal situacao, erro_final
        situacao, erro_final = "falha", erro
        linha["chamadas"] = getattr(erro, "tentativas", tentadas) or tentadas
        if sinal is not None:
            sinal["servico_falhou"] = isinstance(erro, ErroServico)
            sinal["fatal"] = bool(getattr(erro, "fatal", False))

    # Etapa 2 (só com RAG): recuperação dos trechos
    contexto, recuperacao = None, None
    if config.rag:
        if recuperador is None:
            situacao, erro_final = "falha", ErroConfiguracao(
                "A configuração usa RAG, mas não há índice carregado (rode 'indexar').")
            return terminar()
        try:
            recuperacao = _etapa(
                registro, contexto_registro, "recuperar_contexto",
                lambda: recuperador(texto, config.top_k),
                lambda r: f"artigos={r.artigos()}, tokens={r.tokens}")
        except ErroAssistente as erro:
            falha_de_servico(erro, 0)
            return terminar()
        contexto = compor_contexto(recuperacao.itens)
        linha.update({
            "recuperados": json.dumps(
                [{"artigo": r.trecho.artigo, "fonte": r.trecho.fonte, "score": round(r.score, 4)}
                 for r in recuperacao.itens], ensure_ascii=False),
            "latencia_recuperacao_s": round(recuperacao.latencia_s, 3),
            "tokens_embedding": _vazio(recuperacao.tokens),
            "contexto_chars": len(contexto),
        })

    # Etapa 3: consulta ao modelo
    corpo = montar_corpo(replace(caso, pergunta=texto), config, servico, contexto=contexto)
    tentativas = {"n": 0}

    def ao_tentar(numero, erro):
        tentativas["n"] = numero
        linha["chamadas"] = numero
        registro.evento(**contexto_registro, etapa="consultar_modelo", evento="tentativa",
                        tentativa=numero, resultado="erro" if erro else "ok",
                        erro=f"{type(erro).__name__}: {erro}" if erro else "")

    try:
        resposta, _ = _etapa(
            registro, contexto_registro, "consultar_modelo",
            lambda: consultar_modelo(corpo, servico, params, chamar, dormir, ao_tentar),
            lambda r: f"tentativas={tentativas['n']}, tokens={r[0].tokens_total}")
    except ErroAssistente as erro:
        falha_de_servico(erro, tentativas["n"])
        return terminar()
    linha.update({
        "latencia_s": round(resposta.latencia_s, 3),
        "tokens_entrada": _vazio(resposta.tokens_entrada),
        "tokens_saida": _vazio(resposta.tokens_saida),
        "tokens_total": _vazio(resposta.tokens_total),
    })
    if resposta.tokens_total is not None:
        linha["consumo_medida"], linha["consumo_valor"] = "tokens", resposta.tokens_total

    # Etapa 3
    try:
        resultado = _etapa(registro, contexto_registro, "organizar_resposta",
                           lambda: processar(config.formato, resposta.texto),
                           lambda r: f"formato_valido={r.formato_valido}, "
                                     f"recusa={r.recusa_detectada}, {len(r.texto)} caracteres")
    except ErroAssistente as erro:
        situacao, erro_final = "falha", erro
        return terminar()
    linha.update({"formato_valido": resultado.formato_valido,
                  "motivo_formato": resultado.motivo,
                  "recusa_detectada": resultado.recusa_detectada,
                  "resposta": resultado.texto})
    if config.rag:
        uso = indicadores_de_uso(resultado.texto, recuperacao.itens,
                                 getattr(caso, "artigos_fonte", ()))
        linha.update({"recuperou_fonte": uso["recuperou_fonte"],
                      "artigos_citados": json.dumps(uso["artigos_citados"]),
                      "citacao_no_contexto": uso["citacao_no_contexto"]})
    if not resultado.formato_valido:
        situacao = "parcial"
    return terminar()


def _vazio(valor):
    return "" if valor is None else valor
