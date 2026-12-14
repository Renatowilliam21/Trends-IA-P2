"""Linha de comando do P2: executa os casos em várias configurações e compara.

Uso:
    python src/assistente_p2.py listar
    python src/assistente_p2.py executar --dry-run
    python src/assistente_p2.py executar
    python src/assistente_p2.py comparar resultados/execucao_AAAAMMDD-HHMMSS.csv

RAG (nível Avançado):
    python src/assistente_p2.py indexar
    python src/assistente_p2.py recuperar "Qual a média mínima?" --k 3
    python src/assistente_p2.py avaliar-recuperacao
    python src/assistente_p2.py executar --configs A E
"""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from apresentacao import mostrar, mostrar_erro
from casos import ARQUIVO_PADRAO as CASOS_PADRAO
from casos import carregar_casos
from avaliacao import avaliar
from comparacao import comparar, ler_resultados, renderizar_markdown
import avaliacao_recuperacao as av_rec
import embeddings
from config import (ARQUIVO_PADRAO, RAIZ_PROJETO, Servico, carregar_configuracoes,
                    carregar_fluxo, carregar_rag,
                    carregar_servico, escolher_configs)
from corpus import carregar_corpus
from indice import conferir_indice, carregar_indice, construir_indice, salvar_indice
from recuperacao import Recuperador, compor_contexto
from demonstracao import demonstrar
from erros import ErroAssistente, ExecucaoInterrompida
from executor import executar, novo_id, salvar
from registro import Registro
from prompts import montar_corpo

PASTA_RESULTADOS = RAIZ_PROJETO / "resultados"


def criar_analisador():
    analisador = argparse.ArgumentParser(description="P2: comparação de configurações de um LLM.")
    sub = analisador.add_subparsers(dest="comando", required=True)
    sub.add_parser("listar", help="mostra os casos e as configurações")
    ex = sub.add_parser("executar", help="roda os casos nas configurações")
    ex.add_argument("--configs", nargs="+", help="nomes das configurações (padrão: as ativas)")
    ex.add_argument("--repeticoes", type=int, default=1, help="repetições de cada caso")
    ex.add_argument("--casos", default=str(CASOS_PADRAO))
    ex.add_argument("--configuracoes", default=str(ARQUIVO_PADRAO))
    ex.add_argument("--saida", default=str(PASTA_RESULTADOS))
    ex.add_argument("--max-tentativas", type=int,
                    help="chamadas por caso em falhas transitórias (padrão: configuracoes.toml)")
    ex.add_argument("--dry-run", action="store_true",
                    help="mostra o que seria enviado, sem chamar a API e sem precisar de chave")
    de = sub.add_parser("demonstrar-falhas",
                        help="mostra o tratamento de falhas com uma API simulada (sem custo)")
    de.add_argument("--saida", default=str(PASTA_RESULTADOS))
    av = sub.add_parser("avaliar", help="pede as notas uma a uma e grava no CSV (avaliação cega)")
    av.add_argument("arquivo")
    av.add_argument("--casos", default=str(CASOS_PADRAO))
    ix = sub.add_parser("indexar", help="gera os embeddings do corpus e grava o índice (usa a API)")
    ix.add_argument("--configuracoes", default=str(ARQUIVO_PADRAO))
    rc = sub.add_parser("recuperar", help="mostra os trechos recuperados para uma pergunta")
    rc.add_argument("pergunta")
    rc.add_argument("--k", type=int, default=3)
    rc.add_argument("--configuracoes", default=str(ARQUIVO_PADRAO))
    ar = sub.add_parser("avaliar-recuperacao",
                        help="mede hit@k, recall@k e MRR da recuperação nos casos (sem gerar respostas)")
    ar.add_argument("--casos", default=str(CASOS_PADRAO))
    ar.add_argument("--configuracoes", default=str(ARQUIVO_PADRAO))
    ar.add_argument("--saida", default=str(PASTA_RESULTADOS))
    co = sub.add_parser("comparar", help="compara as configurações a partir do CSV com notas")
    co.add_argument("arquivo")
    co.add_argument("--base", default="A", help="configuração usada como linha de base")
    co.add_argument("--saida", help="grava o Markdown da comparação neste arquivo")
    return analisador


def comando_listar(args):
    casos = carregar_casos()
    _, configs = carregar_configuracoes()
    mostrar(f"Casos ({len(casos)}):")
    for c in casos:
        mostrar(f"  {c.id} [{c.categoria or c.tipo}] {c.pergunta}")
    mostrar("\nConfigurações:")
    for c in configs.values():
        estado = "ativa" if c.ativa else "desligada"
        rag = f" [RAG, k={c.top_k}]" if c.rag else ""
        mostrar(f"  {c.nome} ({estado}){rag}: {c.descricao}\n      variação: {c.variacao}")


def comando_executar(args):
    if args.repeticoes < 1:
        raise ErroAssistente("--repeticoes deve ser 1 ou mais.")
    if args.max_tentativas is not None and args.max_tentativas < 1:
        raise ErroAssistente("--max-tentativas deve ser 1 ou mais.")
    casos = carregar_casos(args.casos)
    dados_servico, todas = carregar_configuracoes(args.configuracoes)
    configs = escolher_configs(todas, args.configs)

    if args.dry_run:
        servico = Servico(chave="sk-nao-usada", modelo=str(dados_servico.get("modelo", "")))
        mostrar(f"Simulação: {len(casos)} casos x {len(configs)} configurações "
                f"x {args.repeticoes} repetição(ões) = "
                f"{len(casos) * len(configs) * args.repeticoes} chamadas. Nada foi enviado.\n")
        for config in configs:
            contexto = "[trechos recuperados em tempo de execução]" if config.rag else None
            corpo = montar_corpo(casos[0], config, servico, contexto=contexto)
            corpo["messages"] = [dict(m) for m in corpo["messages"]]
            mostrar(f"--- Configuração {config.nome}: requisição para o caso {casos[0].id} ---")
            mostrar(json.dumps(corpo, ensure_ascii=False, indent=2))
        return 0

    servico = carregar_servico(dados_servico)
    params = carregar_fluxo(args.configuracoes)
    if args.max_tentativas is not None:
        params = replace(params, max_tentativas=args.max_tentativas)
    recuperador = _criar_recuperador(args.configuracoes, servico, params) \
        if any(c.rag for c in configs) else None
    total = len(casos) * len(configs) * args.repeticoes
    contador = {"n": 0}

    def progresso(registro):
        contador["n"] += 1
        situacao = "ERRO" if registro["erro"] else f"{registro['latencia_s']} s"
        mostrar(f"[{contador['n']}/{total}] {registro['caso_id']} {registro['configuracao']}: {situacao}")

    execucao_id = novo_id()
    registro = Registro(Path(args.saida) / f"execucao_{execucao_id}.eventos.jsonl")
    interrompida = None
    try:
        registros = executar(casos, configs, servico, args.repeticoes, ao_terminar=progresso,
                             params=params, registro=registro, execucao_id=execucao_id,
                             recuperador=recuperador)
    except ExecucaoInterrompida as erro:
        registros, interrompida = erro.registros, erro
    caminho_csv, caminho_jsonl = salvar(registros, args.saida)
    erros = sum(1 for r in registros if r["erro"])
    mostrar(f"\nResultados: {caminho_csv}\nCópia fiel: {caminho_jsonl}\n"
            f"Eventos do fluxo: {registro.caminho}\n"
            f"Casos com erro ou interrupção: {erros} de {len(registros)}.")
    if interrompida:
        mostrar_erro(interrompida)
        mostrar("Os registros parciais foram salvos. Corrija o problema e rode de novo.")
        return 2
    mostrar("Próximo passo: rode 'avaliar' para dar as notas e depois 'comparar'.")
    return 0


def _criar_recuperador(caminho_config, servico, params):
    """Carrega o índice, confere que combina com o corpus e o modelo, e cria o recuperador."""
    rag = carregar_rag(caminho_config)
    indice = carregar_indice(RAIZ_PROJETO / rag.arquivo_indice)
    conferir_indice(indice, carregar_corpus(RAIZ_PROJETO / rag.pasta_corpus),
                    rag.modelo_embedding)
    return Recuperador(indice, servico, params, chamar=embeddings.chamar_embeddings)


def comando_indexar(args):
    rag = carregar_rag(args.configuracoes)
    dados_servico, _ = carregar_configuracoes(args.configuracoes)
    servico = carregar_servico(dados_servico)
    trechos = carregar_corpus(RAIZ_PROJETO / rag.pasta_corpus)
    mostrar(f"Corpus: {len(trechos)} trechos (um por artigo) em {rag.pasta_corpus}.")
    mostrar(f"Gerando embeddings com {rag.modelo_embedding}...")
    indice = construir_indice(trechos, servico, rag.modelo_embedding,
                              chamar=embeddings.chamar_embeddings,
                              params=carregar_fluxo(args.configuracoes))
    caminho = salvar_indice(indice, RAIZ_PROJETO / rag.arquivo_indice)
    dimensao = len(indice.vetores[0])
    mostrar(f"Índice gravado em {caminho} ({len(trechos)} vetores de {dimensao} dimensões, "
            f"{indice.tokens_indexacao} tokens de embedding).")
    return 0


def comando_recuperar(args):
    if args.k < 1:
        raise ErroAssistente("--k deve ser 1 ou mais.")
    dados_servico, _ = carregar_configuracoes(args.configuracoes)
    servico = carregar_servico(dados_servico)
    params = carregar_fluxo(args.configuracoes)
    recuperador = _criar_recuperador(args.configuracoes, servico, params)
    recuperacao = recuperador(" ".join(args.pergunta.split()), args.k)
    mostrar(f"Pergunta: {args.pergunta}\n")
    for posicao, item in enumerate(recuperacao.itens, start=1):
        mostrar(f"{posicao}. {item.trecho.rotulo()}  similaridade={item.score:.4f}")
    mostrar(f"\nLatência da recuperação: {recuperacao.latencia_s:.2f} s; "
            f"tokens de embedding: {recuperacao.tokens}.\n")
    mostrar("--- Contexto enviado ao modelo ---\n" + compor_contexto(recuperacao.itens))
    return 0


def comando_avaliar_recuperacao(args):
    casos = carregar_casos(args.casos)
    if not any(c.artigos_fonte for c in casos):
        raise ErroAssistente("Nenhum caso tem artigo de referência (dominio/relevancia.toml).")
    rag = carregar_rag(args.configuracoes)
    dados_servico, _ = carregar_configuracoes(args.configuracoes)
    servico = carregar_servico(dados_servico)
    params = carregar_fluxo(args.configuracoes)
    indice = carregar_indice(RAIZ_PROJETO / rag.arquivo_indice)
    conferir_indice(indice, carregar_corpus(RAIZ_PROJETO / rag.pasta_corpus),
                    rag.modelo_embedding)
    mostrar(f"Recuperando para {len(casos)} perguntas (uma chamada de embedding por pergunta)...")
    rankings, consumo = av_rec.executar_avaliacao(casos, indice, servico, params=params,
                                              chamar=embeddings.chamar_embeddings)
    resultado = av_rec.avaliar_ranking(casos, rankings)
    texto = av_rec.renderizar_markdown(resultado, indice.modelo_embedding, len(indice.trechos))
    mostrar(texto)
    md, js = av_rec.salvar(resultado, texto, args.saida)
    mostrar(f"Tokens de embedding das perguntas: {consumo}.\nGravado em {md} e {js}")
    return 0


def comando_demonstrar_falhas(args):
    caminho = Path(args.saida) / "demonstracao_falhas.eventos.jsonl"
    if caminho.exists():
        caminho.unlink()
    demonstrar(caminho, carregar_fluxo())
    mostrar(f"\nEventos gravados em {caminho}")
    return 0


def comando_comparar(args):
    resultado = comparar(ler_resultados(args.arquivo), args.base)
    texto = renderizar_markdown(resultado)
    mostrar(texto)
    if args.saida:
        Path(args.saida).write_text(texto, encoding="utf-8")
        mostrar(f"Comparação gravada em {args.saida}")
    return 0


def comando_avaliar(args):
    casos = carregar_casos(args.casos)
    avaliar(args.arquivo, casos)
    return 0


COMANDOS = {"listar": comando_listar, "executar": comando_executar,
            "indexar": comando_indexar, "recuperar": comando_recuperar,
            "avaliar-recuperacao": comando_avaliar_recuperacao,
            "demonstrar-falhas": comando_demonstrar_falhas,
            "avaliar": comando_avaliar, "comparar": comando_comparar}


def main(argv=None):
    args = criar_analisador().parse_args(argv)
    try:
        return COMANDOS[args.comando](args) or 0
    except ErroAssistente as erro:
        mostrar_erro(erro)
        return 1


if __name__ == "__main__":
    sys.exit(main())
