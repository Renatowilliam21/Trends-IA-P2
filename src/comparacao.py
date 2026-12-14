"""Comparação entre configurações a partir de um CSV com as notas preenchidas."""
import csv
import statistics
from pathlib import Path

from erros import ErroAssistente

NOTA_MIN, NOTA_MAX = 0, 3


class ErroComparacao(ErroAssistente):
    """CSV ausente, incompleto ou com notas inválidas."""


def _numero(valor):
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return None


def ler_resultados(caminho):
    caminho = Path(caminho)
    try:
        with open(caminho, newline="", encoding="utf-8-sig") as arquivo:
            linhas = list(csv.DictReader(arquivo))
    except FileNotFoundError:
        raise ErroComparacao(f"Arquivo de resultados não encontrado: {caminho}")
    except (OSError, UnicodeDecodeError):
        raise ErroComparacao(f"Não foi possível ler {caminho.name}.")
    if not linhas:
        raise ErroComparacao(f"{caminho.name} não tem registros.")
    return linhas


def validar_notas(linhas):
    """Toda linha sem erro precisa de nota de 0 a 3. Devolve a lista de problemas."""
    problemas = []
    for linha in linhas:
        if linha.get("erro"):
            continue
        rotulo = f"{linha['caso_id']}/{linha['configuracao']}/rep{linha['repeticao']}"
        nota = _numero(linha.get("nota"))
        if nota is None:
            problemas.append(f"{rotulo}: nota não preenchida")
        elif not NOTA_MIN <= nota <= NOTA_MAX:
            problemas.append(f"{rotulo}: nota {linha['nota']} fora da escala {NOTA_MIN} a {NOTA_MAX}")
    return problemas


def _media(valores):
    valores = [v for v in valores if v is not None]
    return round(statistics.fmean(valores), 3) if valores else None


def _por_configuracao(linhas):
    nomes = sorted({l["configuracao"] for l in linhas})
    saida = {}
    for nome in nomes:
        grupo = [l for l in linhas if l["configuracao"] == nome]
        ok = [l for l in grupo if not l.get("erro")]
        ausentes = [l for l in ok if l["tipo"] == "ausente"]
        saida[nome] = {
            "execucoes": len(grupo),
            "erros": len(grupo) - len(ok),
            "nota_media": _media(_numero(l["nota"]) for l in ok),
            "latencia_media_s": _media(_numero(l["latencia_s"]) for l in ok),
            "tokens_medios": _media(_numero(l["tokens_total"]) for l in ok),
            "formato_valido_pct": round(100 * sum(l["formato_valido"] == "True" for l in ok)
                                        / len(ok), 1) if ok else None,
            "recusas": sum(l["recusa_detectada"] == "True" for l in ok),
            "ausentes_reconhecidos": sum(l["recusa_detectada"] == "True" for l in ausentes),
            "ausentes_total": len(ausentes),
        }
    return saida


def _status(delta):
    if delta is None:
        return "sem dados"
    return "melhorou" if delta > 0 else "piorou" if delta < 0 else "igual"


def _por_caso(linhas, base):
    casos = list(dict.fromkeys(l["caso_id"] for l in linhas))
    nomes = sorted({l["configuracao"] for l in linhas})
    saida = []
    for caso_id in casos:
        item = {"caso": caso_id, "notas": {}, "latencias": {}, "status": {}, "consistencia": {}}
        for nome in nomes:
            grupo = [l for l in linhas if l["caso_id"] == caso_id and l["configuracao"] == nome
                     and not l.get("erro")]
            notas = [_numero(l["nota"]) for l in grupo]
            item["notas"][nome] = _media(notas)
            item["latencias"][nome] = _media(_numero(l["latencia_s"]) for l in grupo)
            item["consistencia"][nome] = (None if len(notas) < 2 else len(set(notas)) == 1)
        for nome in nomes:
            if nome == base:
                continue
            a, b = item["notas"].get(base), item["notas"][nome]
            item["status"][nome] = _status(None if a is None or b is None else b - a)
        saida.append(item)
    return saida


SITUACOES = ("concluido", "parcial", "falha", "interrompido")


def _por_categoria(linhas):
    """Nota média por categoria de caso e configuração (None se o CSV não tem categoria)."""
    if not any(l.get("categoria") for l in linhas):
        return None
    nomes = sorted({l["configuracao"] for l in linhas})
    categorias = list(dict.fromkeys(l["categoria"] for l in linhas if l.get("categoria")))
    saida = {}
    for categoria in categorias:
        saida[categoria] = {}
        for nome in nomes:
            grupo = [l for l in linhas if l.get("categoria") == categoria
                     and l["configuracao"] == nome and not l.get("erro")]
            saida[categoria][nome] = {"n": len(grupo),
                                      "nota_media": _media(_numero(l["nota"]) for l in grupo)}
    return saida


def _situacoes(linhas):
    """Contagem de situações finais, chamadas e tempo por configuração (None se não houver)."""
    if not any(l.get("situacao_final") for l in linhas):
        return None
    saida = {}
    for nome in sorted({l["configuracao"] for l in linhas}):
        grupo = [l for l in linhas if l["configuracao"] == nome]
        saida[nome] = {
            **{s: sum(l.get("situacao_final") == s for l in grupo) for s in SITUACOES},
            "chamadas_medias": _media(_numero(l.get("chamadas")) for l in grupo),
            "tempo_total_medio_s": _media(_numero(l.get("tempo_total_s")) for l in grupo),
        }
    return saida


def _booleano(linhas, coluna):
    """Percentual de 'True' entre as linhas em que a coluna é True ou False (None se nenhuma)."""
    validas = [l for l in linhas if l.get(coluna) in ("True", "False")]
    if not validas:
        return None
    return round(100 * sum(l[coluna] == "True" for l in validas) / len(validas), 1), len(validas)


def _rag(linhas):
    """Indicadores de recuperação e de uso do contexto por configuração com RAG (ou None)."""
    nomes = sorted({l["configuracao"] for l in linhas if l.get("recuperados")})
    if not nomes:
        return None
    saida = {}
    for nome in nomes:
        grupo = [l for l in linhas if l["configuracao"] == nome and not l.get("erro")]
        saida[nome] = {
            "recuperou_fonte": _booleano(grupo, "recuperou_fonte"),
            "citacao_no_contexto": _booleano(grupo, "citacao_no_contexto"),
            "latencia_recuperacao_s": _media(_numero(l.get("latencia_recuperacao_s"))
                                             for l in grupo),
            "tokens_embedding": _media(_numero(l.get("tokens_embedding")) for l in grupo),
            "contexto_chars": _media(_numero(l.get("contexto_chars")) for l in grupo),
        }
    return saida


def comparar(linhas, base):
    """Resumo por configuração e comparação caso a caso contra a linha de base."""
    nomes = {l["configuracao"] for l in linhas}
    if base not in nomes:
        raise ErroComparacao(f"Linha de base '{base}' não está no arquivo (há: {', '.join(sorted(nomes))}).")
    problemas = validar_notas(linhas)
    if problemas:
        raise ErroComparacao("Preencha as notas antes de comparar:\n  - " + "\n  - ".join(problemas))
    return {"base": base, "configuracoes": _por_configuracao(linhas),
            "casos": _por_caso(linhas, base), "categorias": _por_categoria(linhas),
            "situacoes": _situacoes(linhas), "rag": _rag(linhas)}


def _fmt(valor, sufixo=""):
    return "n/d" if valor is None else f"{valor}{sufixo}"


def renderizar_markdown(resultado):
    """Texto Markdown da comparação, pronto para o RELATORIO_EXECUCAO.md."""
    base, cfgs = resultado["base"], resultado["configuracoes"]
    nomes = list(cfgs)
    out = [f"## Comparação (linha de base: {base})", "",
           "### Resumo por configuração", "",
           "| Configuração | Execuções | Erros | Nota média | Latência média (s) | Tokens médios | Formato válido | Ausentes reconhecidos |",
           "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for nome in nomes:
        c = cfgs[nome]
        out.append(f"| {nome} | {c['execucoes']} | {c['erros']} | {_fmt(c['nota_media'])} | "
                   f"{_fmt(c['latencia_media_s'])} | {_fmt(c['tokens_medios'])} | "
                   f"{_fmt(c['formato_valido_pct'], '%')} | "
                   f"{c['ausentes_reconhecidos']} de {c['ausentes_total']} |")
    outras = [n for n in nomes if n != base]
    cabecalho = "| Caso | " + " | ".join(f"Nota {n}" for n in nomes) + " | " + \
        " | ".join(f"{n} vs {base}" for n in outras) + " | Latência (s) |"
    out += ["", "### Caso a caso", "", cabecalho,
            "|" + " --- |" * (1 + len(nomes) + len(outras) + 1)]
    for item in resultado["casos"]:
        notas = " | ".join(_fmt(item["notas"].get(n)) for n in nomes)
        status = " | ".join(item["status"].get(n, "") for n in outras)
        lat = " / ".join(f"{n}: {_fmt(item['latencias'].get(n))}" for n in nomes)
        out.append(f"| {item['caso']} | {notas} | {status} | {lat} |")
    cont = {n: {"melhorou": 0, "igual": 0, "piorou": 0} for n in outras}
    for item in resultado["casos"]:
        for n in outras:
            if item["status"].get(n) in cont[n]:
                cont[n][item["status"][n]] += 1
    out += ["", "### Balanço contra a linha de base", ""]
    for n in outras:
        c = cont[n]
        out.append(f"- {n}: {c['melhorou']} caso(s) melhoraram, {c['igual']} ficaram iguais e "
                   f"{c['piorou']} pioraram.")
    categorias = resultado.get("categorias")
    if categorias:
        out += ["", "### Nota média por categoria de caso", "",
                "| Categoria | Casos | " + " | ".join(f"Nota {n}" for n in nomes) + " |",
                "|" + " --- |" * (2 + len(nomes))]
        for categoria, por_config in categorias.items():
            total = max(v["n"] for v in por_config.values())
            notas = " | ".join(_fmt(por_config[n]["nota_media"]) for n in nomes)
            out.append(f"| {categoria} | {total} | {notas} |")
    situacoes = resultado.get("situacoes")
    if situacoes:
        out += ["", "### Situação final, chamadas e tempo", "",
                "| Configuração | Concluído | Parcial | Falha | Interrompido | Chamadas médias | Tempo total médio (s) |",
                "| --- | --- | --- | --- | --- | --- | --- |"]
        for nome in nomes:
            c = situacoes[nome]
            out.append(f"| {nome} | {c['concluido']} | {c['parcial']} | {c['falha']} | "
                       f"{c['interrompido']} | {_fmt(c['chamadas_medias'])} | "
                       f"{_fmt(c['tempo_total_medio_s'])} |")
    rag = resultado.get("rag")
    if rag:
        out += ["", "### RAG: recuperação e uso do contexto", "",
                "| Configuração | Fonte recuperada | Citação dentro do contexto | "
                "Contexto (caracteres) | Latência da recuperação (s) | Tokens de embedding |",
                "| --- | --- | --- | --- | --- | --- |"]
        for nome, c in rag.items():
            fonte = "n/d" if c["recuperou_fonte"] is None else \
                f"{c['recuperou_fonte'][0]}% de {c['recuperou_fonte'][1]}"
            cita = "n/d" if c["citacao_no_contexto"] is None else \
                f"{c['citacao_no_contexto'][0]}% de {c['citacao_no_contexto'][1]}"
            out.append(f"| {nome} | {fonte} | {cita} | {_fmt(c['contexto_chars'])} | "
                       f"{_fmt(c['latencia_recuperacao_s'])} | {_fmt(c['tokens_embedding'])} |")
    return "\n".join(out) + "\n"
