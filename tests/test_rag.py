"""RAG: corpus, índice, recuperação, contexto, indicadores, fluxo e comandos (API simulada)."""
import json
import re
import unicodedata

import pytest

import assistente_p2 as cli
import embeddings
from avaliacao_recuperacao import avaliar_ranking, renderizar_markdown
from casos import Caso, carregar_casos
from cliente import RespostaModelo
from config import (ConfigGeracao, ParametrosFluxo, carregar_configuracoes, carregar_rag,
                    montar_config_geracao)
from corpus import carregar_corpus, dividir_por_artigo, hash_corpus
from embeddings import RespostaEmbeddings, extrair_vetores
from erros import ErroConfiguracao, ErroResposta, ErroServico
from fluxo import executar_fluxo
from indice import (carregar_indice, conferir_indice, construir_indice, salvar_indice)
from prompts import montar_corpo, montar_mensagens
from recuperacao import (Recuperacao, Recuperador, compor_contexto, cosseno, extrair_artigos,
                         indicadores_de_uso, ordenar)

DIMENSAO = 128


def _tokens(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return [t for t in re.findall(r"[a-z0-9]{3,}", texto)]


def vetor_falso(texto):
    """Embedding de teste: saco de palavras em 128 posições (determinístico, sem API)."""
    v = [0.0] * DIMENSAO
    for t in _tokens(texto):
        v[sum(ord(c) * (i + 1) for i, c in enumerate(t)) % DIMENSAO] += 1.0
    return v


def embeddings_falsos(corpo, servico):
    textos = corpo["input"]
    return RespostaEmbeddings([vetor_falso(t) for t in textos], 0.05,
                              sum(len(t) for t in textos) // 4)


@pytest.fixture
def trechos():
    return carregar_corpus()


@pytest.fixture
def indice(trechos, servico):
    return construir_indice(trechos, servico, "modelo-falso", chamar=embeddings_falsos)


# ---------- corpus ----------

def test_corpus_tem_um_trecho_por_artigo(trechos):
    artigos = [t.artigo for t in trechos]
    assert artigos == [97, 98, 99, 100, 110, 111, 112, 149, 150, 151, 152, 153, 154, 155]
    assert len({t.id for t in trechos}) == len(trechos)


def test_trecho_comeca_no_artigo_e_nao_leva_cabecalho_do_proximo(trechos):
    for t in trechos:
        assert t.texto.startswith(f"Art. {t.artigo}.")
        # o cabeçalho de seção do artigo seguinte não pode entrar no fim do texto (uma
        # referência cruzada no meio do texto, como no Art. 153, é parte legítima do artigo)
        assert not any(l.strip().startswith(("SEÇÃO", "Capítulo")) for l in t.texto.splitlines())
    art155 = next(t for t in trechos if t.artigo == 155)
    assert art155.secao.startswith("SEÇÃO II") and "§ 4º" in art155.texto
    assert "TRANSFERÊNCIA" not in art155.texto


def test_dividir_por_artigo_ignora_o_que_vem_antes_do_primeiro_artigo():
    texto = "Fonte: X\nTrecho: Y\n\nSEÇÃO I - A\n\nArt. 1. Um.\n§ 1º Dois.\n\nArt. 2. Três.\n"
    partes = dividir_por_artigo(texto, "a.txt")
    assert [p.artigo for p in partes] == [1, 2]
    assert partes[0].texto == "Art. 1. Um.\n§ 1º Dois."
    assert partes[0].secao == "SEÇÃO I - A" and partes[1].secao == "SEÇÃO I - A"


def test_hash_do_corpus_muda_com_o_conteudo(trechos):
    alterado = list(trechos)
    alterado[0] = type(trechos[0])(trechos[0].id, trechos[0].artigo, trechos[0].fonte,
                                   trechos[0].secao, trechos[0].texto + " x")
    assert hash_corpus(trechos) == hash_corpus(list(trechos))
    assert hash_corpus(trechos) != hash_corpus(alterado)


def test_corpus_vazio_ou_sem_artigo(tmp_path):
    with pytest.raises(ErroConfiguracao, match="Nenhum arquivo"):
        carregar_corpus(tmp_path)
    (tmp_path / "a.txt").write_text("sem artigos aqui", encoding="utf-8")
    with pytest.raises(ErroConfiguracao, match="Nenhum artigo reconhecido"):
        carregar_corpus(tmp_path)


# ---------- embeddings ----------

def test_extrair_vetores_ordena_por_indice_e_le_tokens():
    dados = {"data": [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}],
             "usage": {"prompt_tokens": 7, "total_tokens": 7}}
    vetores, tokens = extrair_vetores(dados, 2)
    assert vetores == [[1.0, 0.0], [0.0, 1.0]] and tokens == 7


@pytest.mark.parametrize("dados", [{}, {"data": [{"index": 0}]}, {"data": []},
                                   {"data": [{"index": 0, "embedding": []}]}])
def test_resposta_de_embeddings_invalida(dados):
    with pytest.raises(ErroResposta):
        extrair_vetores(dados, 1)


def test_chamar_embeddings_traduz_falhas_de_rede(monkeypatch, servico):
    import requests

    def quebra(*a, **k):
        raise requests.exceptions.ConnectionError()
    monkeypatch.setattr(requests, "post", quebra)
    with pytest.raises(ErroServico) as erro:
        embeddings.chamar_embeddings({"model": "m", "input": ["a"]}, servico)
    assert erro.value.transitorio and "conexão" in str(erro.value)


def test_chamar_embeddings_credencial_recusada(monkeypatch, servico):
    import requests

    class R:
        status_code = 401

        def json(self):
            return {}
    monkeypatch.setattr(requests, "post", lambda *a, **k: R())
    with pytest.raises(ErroServico) as erro:
        embeddings.chamar_embeddings({"model": "m", "input": ["a"]}, servico)
    assert erro.value.fatal and "sk-chave-de-teste" not in str(erro.value)


def test_endpoint_de_embeddings_fica_no_mesmo_servidor(servico):
    assert embeddings.url_embeddings(servico).endswith("/v1/embeddings")


# ---------- índice ----------

def test_indice_tem_um_vetor_por_trecho(indice, trechos):
    assert len(indice.vetores) == len(trechos) == 14
    assert indice.hash_corpus == hash_corpus(trechos) and indice.tokens_indexacao


def test_indice_vai_e_volta_do_arquivo(indice, trechos, tmp_path):
    caminho = salvar_indice(indice, tmp_path / "i.json")
    lido = carregar_indice(caminho)
    assert lido.trechos == indice.trechos and lido.vetores == indice.vetores
    conferir_indice(lido, trechos, "modelo-falso")


def test_indice_desatualizado_ou_de_outro_modelo_e_recusado(indice, trechos):
    outro = list(trechos[:-1])
    with pytest.raises(ErroConfiguracao, match="corpus mudou"):
        conferir_indice(indice, outro, "modelo-falso")
    with pytest.raises(ErroConfiguracao, match="gerado com"):
        conferir_indice(indice, trechos, "outro-modelo")


def test_indice_ausente_ou_corrompido(tmp_path):
    with pytest.raises(ErroConfiguracao, match="Rode 'python src/assistente_p2.py indexar'"):
        carregar_indice(tmp_path / "nao_existe.json")
    ruim = tmp_path / "ruim.json"
    ruim.write_text("{nao e json", encoding="utf-8")
    with pytest.raises(ErroConfiguracao, match="ilegível"):
        carregar_indice(ruim)


def test_indexacao_repete_falha_transitoria_e_para_na_fatal(trechos, servico):
    chamadas = {"n": 0}

    def instavel(corpo, servico):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise ErroServico("timeout", transitorio=True)
        return embeddings_falsos(corpo, servico)
    construir_indice(trechos, servico, "m", chamar=instavel,
                     params=ParametrosFluxo(espera_base_s=0), dormir=lambda s: None)
    assert chamadas["n"] == 2

    def fatal(corpo, servico):
        raise ErroServico("credencial", fatal=True)
    with pytest.raises(ErroServico):
        construir_indice(trechos, servico, "m", chamar=fatal, dormir=lambda s: None)


# ---------- recuperação e contexto ----------

def test_cosseno():
    assert cosseno([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosseno([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosseno([0, 0], [1, 1]) == 0.0


def test_recupera_o_trecho_mais_parecido(indice):
    pergunta = "Em quantos dias letivos posso pedir segunda chamada se faltei a avaliacao?"
    itens = ordenar(indice, vetor_falso(pergunta), 3)
    # o embedding de teste é grosseiro: basta o artigo certo estar entre os primeiros
    assert 110 in [i.trecho.artigo for i in itens[:2]]
    assert [i.score for i in itens] == sorted((i.score for i in itens), reverse=True)


def test_recuperador_devolve_k_itens_com_consumo(indice, servico):
    recuperador = Recuperador(indice, servico, chamar=embeddings_falsos)
    r = recuperador("trancamento de matricula", 2)
    assert len(r.itens) == 2 and r.tokens and r.latencia_s > 0
    assert all(i.trecho.artigo in range(149, 156) for i in r.itens)


def test_contexto_traz_fonte_e_texto_na_ordem_do_ranking(indice):
    itens = ordenar(indice, vetor_falso("segunda chamada"), 2)
    contexto = compor_contexto(itens)
    assert contexto.startswith("[1] ROD, Art. ") and "\n\n[2] ROD, Art. " in contexto
    assert "(rod_" in contexto and itens[0].trecho.texto in contexto


@pytest.mark.parametrize("texto, esperado", [
    ("Art. 99", [99]), ("Arts. 97 e 98", [97, 98]), ("Arts. 149 a 155", list(range(149, 156))),
    ("Art. 99, II e Art. 100", [99, 100]), ("Art. 155, §§ 1º a 4º", [155]),
    ("sem citação", []), ("Arts. 98, 99 e 100", [98, 99, 100]),
])
def test_extrair_artigos(texto, esperado):
    assert extrair_artigos(texto) == esperado


def test_indicadores_de_uso_do_contexto(indice):
    itens = ordenar(indice, vetor_falso("media parcial aprovado"), 3)
    artigos = {i.trecho.artigo for i in itens}
    ok = indicadores_de_uso(f"Veja o Art. {sorted(artigos)[0]}.", itens, (sorted(artigos)[0],))
    assert ok["recuperou_fonte"] is True and ok["citacao_no_contexto"] is True
    fora = indicadores_de_uso("Conforme o Art. 12.", itens, (999,))
    assert fora["recuperou_fonte"] is False and fora["citacao_no_contexto"] is False
    ausente = indicadores_de_uso("Não tenho informação suficiente.", itens, ())
    assert ausente["recuperou_fonte"] == "" and ausente["citacao_no_contexto"] == ""


# ---------- configuração e prompt ----------

def test_configuracoes_rag_do_projeto():
    _, configs = carregar_configuracoes()
    assert configs["E"].rag and configs["E"].top_k == 3 and not configs["E"].ativa
    assert configs["F"].rag and configs["F"].top_k == 1
    assert not configs["A"].rag and "rag" not in configs["A"].parametros()
    assert configs["E"].parametros()["top_k"] == 3
    rag = carregar_rag()
    assert rag.modelo_embedding == "text-embedding-3-small"


def test_top_k_sem_rag_e_rejeitado_e_padrao_e_3():
    with pytest.raises(ErroConfiguracao, match="top_k só faz sentido"):
        montar_config_geracao("X", {"top_k": 2})
    assert montar_config_geracao("X", {"rag": True}).top_k == 3
    with pytest.raises(ErroConfiguracao, match="top_k"):
        montar_config_geracao("X", {"rag": True, "top_k": 0})
    with pytest.raises(ErroConfiguracao, match="rag deve ser"):
        montar_config_geracao("X", {"rag": "sim"})


def test_prompt_com_rag_traz_contexto_antes_da_pergunta_e_regra_de_recusa(caso, servico):
    config = ConfigGeracao(nome="E", rag=True, top_k=3)
    mensagens = montar_mensagens(caso, config, contexto="[1] ROD, Art. 99 (x.txt)\nTexto.")
    assert "SOMENTE o contexto" in mensagens[0]["content"]
    assert "Não tenho informação suficiente" in mensagens[0]["content"]
    usuario = mensagens[1]["content"]
    assert usuario.index("Contexto recuperado") < usuario.index("Pergunta:")
    assert usuario.endswith(caso.pergunta)
    with pytest.raises(ErroConfiguracao):
        montar_corpo(caso, config, servico)          # RAG sem contexto não é enviado


def test_prompt_sem_rag_continua_sem_contexto(caso, config_a):
    assert montar_mensagens(caso, config_a)[1]["content"] == caso.pergunta


def test_com_rag_so_vai_o_contexto_recuperado_e_a_pergunta(indice, servico):
    """O gabarito (resposta esperada, referência e artigos) nunca vai ao modelo. O texto do
    ROD vai, mas só pelo contexto recuperado, que pode coincidir com a resposta esperada."""
    _, configs = carregar_configuracoes()
    for caso in carregar_casos():
        contexto = compor_contexto(ordenar(indice, vetor_falso(caso.pergunta), 3))
        mensagens = montar_corpo(caso, configs["E"], servico, contexto=contexto)["messages"]
        sistema, usuario = mensagens[0]["content"], mensagens[1]["content"]
        assert caso.resposta_esperada not in sistema and caso.referencia not in sistema
        assert usuario == f"Contexto recuperado do ROD:\n{contexto}\n\nPergunta: {caso.pergunta}"
        assert "relevancia" not in usuario.lower() and "gabarito" not in usuario.lower()


# ---------- fluxo com RAG ----------

def chamar_falso(corpo, servico):
    return RespostaModelo("Aprovado com média 7,0 (Art. 99).", 1.0, 300, 20, 320)


def test_fluxo_com_rag_registra_recuperacao_e_indicadores(indice, servico):
    caso = Caso("C01", "resposta", "Qual a media parcial minima para ser aprovado?",
                "7,0", "Art. 99, II", "direta", (99,))
    config = ConfigGeracao(nome="E", rag=True, top_k=3)
    recuperador = Recuperador(indice, servico, chamar=embeddings_falsos)
    linha = executar_fluxo(caso, config, servico, "x", chamar=chamar_falso,
                           recuperador=recuperador)
    assert linha["situacao_final"] == "concluido"
    recuperados = json.loads(linha["recuperados"])
    assert len(recuperados) == 3 and {"artigo", "fonte", "score"} <= set(recuperados[0])
    assert linha["tokens_embedding"] != "" and linha["contexto_chars"] > 0
    assert linha["recuperou_fonte"] is (99 in [r["artigo"] for r in recuperados])
    assert json.loads(linha["artigos_citados"]) == [99]
    assert linha["citacao_no_contexto"] is (99 in [r["artigo"] for r in recuperados])
    assert json.loads(linha["parametros"])["rag"] is True


def test_fluxo_sem_rag_nao_preenche_campos_de_rag(caso, config_a, servico):
    linha = executar_fluxo(caso, config_a, servico, "x", chamar=chamar_falso)
    assert linha["recuperados"] == "" and linha["recuperou_fonte"] == ""


def test_fluxo_com_rag_sem_indice_falha_com_mensagem(caso, servico):
    config = ConfigGeracao(nome="E", rag=True, top_k=3)
    linha = executar_fluxo(caso, config, servico, "x", chamar=chamar_falso)
    assert linha["situacao_final"] == "falha" and "indexar" in linha["erro"]


def test_falha_na_recuperacao_encerra_o_caso_sem_chamar_o_modelo(indice, caso, servico):
    config = ConfigGeracao(nome="E", rag=True, top_k=3)

    def quebra(corpo, servico):
        raise ErroServico("Sem conexão com o serviço.", transitorio=True)
    recuperador = Recuperador(indice, servico, ParametrosFluxo(max_tentativas=2, espera_base_s=0),
                              chamar=quebra, dormir=lambda s: None)
    sinal = {}
    chamado = []
    linha = executar_fluxo(caso, config, servico, "x", chamar=lambda *a: chamado.append(1),
                           recuperador=recuperador, sinal=sinal, dormir=lambda s: None)
    assert linha["situacao_final"] == "falha" and not chamado
    assert sinal["servico_falhou"] is True and "conexão" in linha["erro"]


# ---------- avaliação da recuperação ----------

def test_metricas_de_recuperacao(indice):
    casos = [
        Caso("A", "resposta", "segunda chamada", "x", "Art. 110", "direta", (110,)),
        Caso("B", "resposta", "media parcial aprovado", "x", "Art. 99", "direta", (999,)),
        Caso("C", "ausente", "bolsa de monitoria", "x", "Não consta", "ausente", ()),
    ]
    rankings = {c.id: ordenar(indice, vetor_falso(c.pergunta), 5) for c in casos}
    r = avaliar_ranking(casos, rankings)
    assert r["resumo"]["casos_com_gabarito"] == 2 and r["resumo"]["casos_sem_gabarito"] == 1
    assert r["resumo"]["hit@5"] == 0.5          # A acerta; B tem gabarito impossível
    assert r["casos"][1]["hit@5"] is False and r["casos"][2]["hit@3"] is None
    assert r["resumo"]["top1_max_sem_resposta"] is not None
    texto = renderizar_markdown(r, "modelo-falso", 14)
    assert "hit@k" in texto and "recall@k" in texto and "MRR" in texto


def test_recall_considera_todos_os_artigos_de_referencia(indice):
    caso = Caso("M", "resposta", "trancamento de matricula", "x", "Arts. 149 a 155", "combinada",
                (149, 150, 151, 152, 153, 154, 155))
    r = avaliar_ranking([caso], {"M": ordenar(indice, vetor_falso(caso.pergunta), 5)})
    assert 0 < r["casos"][0]["recall@3"] <= 0.43      # no máximo 3 dos 7 artigos de referência


# ---------- comandos ----------

@pytest.fixture
def api_de_embeddings_falsa(monkeypatch):
    monkeypatch.setattr(embeddings, "chamar_embeddings", embeddings_falsos)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    monkeypatch.setattr("config.load_dotenv", lambda *a, **k: None)


def _configuracoes_em(tmp_path):
    texto = (cli.ARQUIVO_PADRAO.read_text(encoding="utf-8")
             .replace('arquivo_indice = "corpus/indice.json"', 'arquivo_indice = "indice_teste.json"'))
    caminho = tmp_path / "configuracoes.toml"
    caminho.write_text(texto, encoding="utf-8")
    return caminho


def test_indexar_recuperar_e_avaliar_recuperacao(tmp_path, monkeypatch, capsys,
                                                 api_de_embeddings_falsa):
    destino = tmp_path / "indice_teste.json"
    monkeypatch.setattr(cli, "RAIZ_PROJETO", tmp_path)
    (tmp_path / "corpus").mkdir()
    import shutil
    from corpus import PASTA_PADRAO
    for arq in PASTA_PADRAO.glob("*.txt"):
        shutil.copy(arq, tmp_path / "corpus" / arq.name)
    config = _configuracoes_em(tmp_path)

    assert cli.main(["indexar", "--configuracoes", str(config)]) == 0
    assert destino.exists() and "14 vetores" in capsys.readouterr().out

    assert cli.main(["recuperar", "Em quantos dias pedir segunda chamada?", "--k", "2",
                     "--configuracoes", str(config)]) == 0
    saida = capsys.readouterr().out
    assert "1. ROD, Art." in saida and "Contexto enviado ao modelo" in saida

    assert cli.main(["avaliar-recuperacao", "--configuracoes", str(config),
                     "--saida", str(tmp_path / "res")]) == 0
    saida = capsys.readouterr().out
    assert "hit@k" in saida and list((tmp_path / "res").glob("recuperacao_*.md"))


def test_executar_com_rag_sem_indice_orienta(tmp_path, monkeypatch, capsys,
                                             api_de_embeddings_falsa):
    monkeypatch.setattr(cli, "RAIZ_PROJETO", tmp_path)
    config = _configuracoes_em(tmp_path)
    assert cli.main(["executar", "--configs", "A", "E", "--configuracoes", str(config),
                     "--saida", str(tmp_path / "res")]) == 1
    erro = capsys.readouterr().err
    assert "indexar" in erro and "Traceback" not in erro


def test_dry_run_com_rag_mostra_contexto_sem_chamar_nada(capsys):
    assert cli.main(["executar", "--dry-run", "--configs", "A", "E"]) == 0
    saida = capsys.readouterr().out
    assert "Configuração E" in saida and "Contexto recuperado do ROD" in saida
    assert "28 chamadas" in saida


def test_listar_mostra_rag(capsys):
    cli.main(["listar"])
    assert "E (desligada) [RAG, k=3]" in capsys.readouterr().out
