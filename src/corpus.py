"""Corpus do RAG: leitura dos trechos do ROD e divisão em um trecho por artigo."""
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from config import RAIZ_PROJETO
from erros import ErroConfiguracao

PASTA_PADRAO = RAIZ_PROJETO / "corpus"
INICIO_ARTIGO = re.compile(r"^Art\.\s*(\d+)\s*[º°]?\s*\.?", re.IGNORECASE)
CABECALHO = re.compile(r"^(SEÇÃO|SECAO|CAPÍTULO|CAPITULO|TÍTULO|TITULO)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Trecho:
    """Uma unidade do corpus: um artigo do ROD com o seu número e a sua origem."""

    id: str
    artigo: int
    fonte: str          # nome do arquivo de origem
    secao: str          # cabeçalho da seção em que o artigo aparece (pode ser vazio)
    texto: str          # texto do artigo, com parágrafos e incisos

    def texto_indexado(self):
        """Texto que vira embedding: a seção ajuda a separar assuntos parecidos."""
        return f"{self.secao}\n{self.texto}" if self.secao else self.texto

    def rotulo(self):
        return f"ROD, Art. {self.artigo} ({self.fonte})"


def dividir_por_artigo(texto, fonte):
    """Divide o texto em um Trecho por artigo.

    Cada trecho vai da linha 'Art. N.' até antes do próximo artigo. Cabeçalhos de seção ou
    capítulo não entram no texto do artigo anterior: o último visto vira o campo 'secao' do
    artigo seguinte. Linhas antes do primeiro artigo (fonte e descrição) são ignoradas.
    """
    trechos, atual, secao = [], None, ""

    def fechar():
        if atual is not None:
            corpo = "\n".join(atual["linhas"]).strip()
            trechos.append(Trecho(f"{Path(fonte).stem}#art{atual['artigo']}", atual["artigo"],
                                  fonte, atual["secao"], corpo))

    for linha in texto.splitlines():
        if CABECALHO.match(linha.strip()):
            fechar()
            atual, secao = None, linha.strip()
            continue
        achado = INICIO_ARTIGO.match(linha.strip())
        if achado:
            fechar()
            atual = {"artigo": int(achado.group(1)), "secao": secao, "linhas": [linha.rstrip()]}
        elif atual is not None:
            atual["linhas"].append(linha.rstrip())
    fechar()
    return trechos


def carregar_corpus(pasta=PASTA_PADRAO):
    """Lê todos os .txt da pasta, em ordem alfabética, e devolve a lista de trechos."""
    pasta = Path(pasta)
    arquivos = sorted(pasta.glob("*.txt"))
    if not arquivos:
        raise ErroConfiguracao(f"Nenhum arquivo .txt encontrado na pasta do corpus: {pasta}")
    trechos = []
    for arquivo in arquivos:
        try:
            texto = arquivo.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            raise ErroConfiguracao(f"Não foi possível ler {arquivo.name} (use UTF-8).")
        achados = dividir_por_artigo(texto, arquivo.name)
        if not achados:
            raise ErroConfiguracao(f"Nenhum artigo reconhecido em {arquivo.name} "
                                   "(cada artigo deve começar com 'Art. N.').")
        trechos.extend(achados)
    repetidos = {t.id for t in trechos if sum(o.id == t.id for o in trechos) > 1}
    if repetidos:
        raise ErroConfiguracao("Artigo repetido no corpus: " + ", ".join(sorted(repetidos)))
    return trechos


def hash_corpus(trechos):
    """Identifica o conteúdo do corpus; muda se qualquer artigo mudar."""
    resumo = hashlib.sha256()
    for t in trechos:
        resumo.update(t.id.encode("utf-8"))
        resumo.update(t.texto_indexado().encode("utf-8"))
    return resumo.hexdigest()[:16]
