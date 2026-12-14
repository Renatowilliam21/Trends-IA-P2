"""Avaliação da recuperação, separada da geração: o ranking acerta o artigo certo?

Só mede a etapa de recuperação (embedding da pergunta e busca). Não envolve o modelo de
geração e não depende de nota manual: o gabarito vem de dominio/relevancia.toml.
"""
import json
import time
from datetime import datetime
from pathlib import Path

from config import ParametrosFluxo
from recuperacao import Recuperador

KS = (1, 3, 5)


def _posicoes(artigos_ranking, gabarito):
    """Posições (1 a n) em que cada artigo de referência apareceu no ranking, ou None."""
    return {a: (artigos_ranking.index(a) + 1 if a in artigos_ranking else None)
            for a in gabarito}


def avaliar_ranking(casos, rankings, ks=KS):
    """Calcula as métricas de recuperação.

    rankings: {caso_id: lista de Recuperado em ordem decrescente de score}.
    hit@k: algum artigo de referência está entre os k primeiros.
    recall@k: fração dos artigos de referência entre os k primeiros.
    MRR: média de 1 / posição do primeiro artigo de referência (0 se não apareceu).
    Casos sem artigo de referência (tipo 'ausente') não entram nas métricas; para eles
    registra-se a similaridade do primeiro colocado, para ver se um limiar separaria os grupos.
    """
    detalhes = []
    for caso in casos:
        ranking = rankings.get(caso.id, [])
        artigos = [r.trecho.artigo for r in ranking]
        gabarito = tuple(caso.artigos_fonte)
        posicoes = _posicoes(artigos, gabarito) if gabarito else {}
        achadas = [p for p in posicoes.values() if p is not None]
        primeira = min(achadas) if achadas else None
        item = {
            "caso": caso.id, "tipo": caso.tipo, "categoria": caso.categoria,
            "gabarito": list(gabarito),
            "ranking": [{"artigo": r.trecho.artigo, "score": round(r.score, 4)} for r in ranking],
            "primeira_posicao": primeira,
            "top1_score": round(ranking[0].score, 4) if ranking else None,
        }
        for k in ks:
            topo = set(artigos[:k])
            item[f"hit@{k}"] = bool(topo & set(gabarito)) if gabarito else None
            item[f"recall@{k}"] = (round(len(topo & set(gabarito)) / len(gabarito), 3)
                                   if gabarito else None)
        detalhes.append(item)

    com_gabarito = [d for d in detalhes if d["gabarito"]]
    sem_gabarito = [d for d in detalhes if not d["gabarito"]]
    resumo = {"casos_com_gabarito": len(com_gabarito), "casos_sem_gabarito": len(sem_gabarito)}
    for k in ks:
        n = len(com_gabarito)
        resumo[f"hit@{k}"] = round(sum(d[f"hit@{k}"] for d in com_gabarito) / n, 3) if n else None
        resumo[f"recall@{k}"] = (round(sum(d[f"recall@{k}"] for d in com_gabarito) / n, 3)
                                 if n else None)
    resumo["mrr"] = (round(sum(1 / d["primeira_posicao"] if d["primeira_posicao"] else 0
                               for d in com_gabarito) / len(com_gabarito), 3)
                     if com_gabarito else None)
    scores_com = [d["top1_score"] for d in com_gabarito if d["top1_score"] is not None]
    scores_sem = [d["top1_score"] for d in sem_gabarito if d["top1_score"] is not None]
    resumo["top1_min_com_resposta"] = min(scores_com) if scores_com else None
    resumo["top1_max_sem_resposta"] = max(scores_sem) if scores_sem else None
    resumo["limiar_separa"] = (resumo["top1_min_com_resposta"] > resumo["top1_max_sem_resposta"]
                               if scores_com and scores_sem else None)
    return {"ks": list(ks), "resumo": resumo, "casos": detalhes}


def _pct(valor):
    return "n/d" if valor is None else f"{round(100 * valor)}%"


def renderizar_markdown(resultado, modelo_embedding="", total_trechos=None):
    """Texto Markdown da avaliação da recuperação, pronto para o relatório."""
    r, ks = resultado["resumo"], resultado["ks"]
    cab = f"## Avaliação da recuperação" + (f" (embeddings: {modelo_embedding}"
                                             + (f", {total_trechos} trechos" if total_trechos else "")
                                             + ")" if modelo_embedding else "")
    out = [cab, "",
           f"Casos com artigo de referência: {r['casos_com_gabarito']}. Casos sem referência "
           f"(informação ausente ou fora do escopo): {r['casos_sem_gabarito']}.", "",
           "### Resumo", "",
           "| Métrica | " + " | ".join(f"k={k}" for k in ks) + " |",
           "| --- |" + " --- |" * len(ks),
           "| hit@k | " + " | ".join(_pct(r[f"hit@{k}"]) for k in ks) + " |",
           "| recall@k | " + " | ".join(_pct(r[f"recall@{k}"]) for k in ks) + " |", "",
           f"MRR: {r['mrr']}.", ""]
    if r["limiar_separa"] is not None:
        out += ["### Casos sem resposta no ROD", "",
                f"Menor similaridade do primeiro colocado entre os casos com resposta: "
                f"{r['top1_min_com_resposta']}. Maior entre os casos sem resposta: "
                f"{r['top1_max_sem_resposta']}. "
                + ("Um limiar entre os dois valores separaria os grupos neste conjunto."
                   if r["limiar_separa"] else
                   "Os valores se sobrepõem: um limiar de similaridade não separa, sozinho, "
                   "os casos sem resposta."), ""]
    out += ["### Caso a caso", "",
            "| Caso | Tipo | Referência | 1ª posição | Ranking (artigo: similaridade) |",
            "| --- | --- | --- | --- | --- |"]
    for d in resultado["casos"]:
        ref = ", ".join(map(str, d["gabarito"])) or "nenhuma"
        pos = d["primeira_posicao"] if d["primeira_posicao"] else ("n/a" if not d["gabarito"] else "fora")
        rank = "; ".join(f"{i['artigo']}: {i['score']}" for i in d["ranking"])
        out.append(f"| {d['caso']} | {d['tipo']} | {ref} | {pos} | {rank} |")
    return "\n".join(out) + "\n"


def executar_avaliacao(casos, indice, servico, k_max=max(KS), params=None, chamar=None,
                       dormir=time.sleep):
    """Recupera o ranking de cada caso (uma chamada de embedding por pergunta)."""
    kwargs = {"chamar": chamar} if chamar else {}
    recuperador = Recuperador(indice, servico, params or ParametrosFluxo(), dormir=dormir,
                              **kwargs)
    rankings, consumo = {}, 0
    for caso in casos:
        recuperacao = recuperador(caso.pergunta, k_max)
        rankings[caso.id] = recuperacao.itens
        consumo += recuperacao.tokens or 0
    return rankings, consumo


def salvar(resultado, texto_md, pasta):
    """Grava o Markdown e o JSON detalhado da avaliação. Devolve os dois caminhos."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    base = f"recuperacao_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    md, js = pasta / f"{base}.md", pasta / f"{base}.json"
    md.write_text(texto_md, encoding="utf-8")
    js.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    return md, js
