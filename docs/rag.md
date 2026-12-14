# RAG: arquitetura, decisões e avaliação (nível Avançado)

## O que muda em relação à condição sem RAG

Nas configurações A, B e D o modelo recebe só as instruções e a pergunta. Nas configurações
**E** e **F** ele recebe também os trechos do ROD mais próximos da pergunta, com a fonte de cada
um, e é instruído a responder **somente** com esse contexto. A configuração E difere da A em
uma coisa (o contexto recuperado) e a F difere da E em outra (quantos trechos: 1 em vez de 3).

## Fluxo

```
Indexação (uma vez, comando "indexar")
  corpus/*.txt --> um trecho por artigo --> embedding de cada trecho --> corpus/indice.json

Cada caso (configurações com rag = true)
  1. preparar pergunta (valida e normaliza)
  2. recuperar contexto: embedding da pergunta --> similaridade de cosseno com cada trecho
                         --> k trechos mais próximos (k = top_k da configuração)
  3. consultar modelo: instruções de RAG + contexto com fontes + pergunta
  4. organizar resposta: valida o formato e confere as citações contra o contexto
```

A recuperação é uma etapa própria do fluxo rastreável (`recuperar_contexto`), com início,
resultado, duração e erro registrados em `execucao_*.eventos.jsonl`, e tem a mesma nova
tentativa limitada das falhas transitórias que a chamada ao modelo.

## Decisões técnicas

| Componente | Escolha | Motivo e limite |
| --- | --- | --- |
| Particionamento | um trecho por artigo | cita a fonte naturalmente e permite gabarito simples; ver `docs/corpus.md` |
| Embeddings | OpenAI `text-embedding-3-small`, pela API REST com `requests` | mesma credencial e mesma forma de chamada do restante do projeto; o modelo fica em `[rag]` de `configuracoes.toml` |
| Indexação | vetores em `corpus/indice.json`, com hash do corpus e nome do modelo | para 14 trechos não há necessidade de banco vetorial; o índice é um arquivo versionado e reproduzível |
| Recuperação | similaridade de cosseno, `top_k` trechos, em Python puro | simples de auditar; sem dependência nova; sem limiar de similaridade por padrão |
| Composição do contexto | trechos na ordem do ranking, cada um com o rótulo `[n] ROD, Art. N (arquivo)` | o modelo e o usuário veem a fonte; a ordem do ranking põe o mais provável primeiro |
| Indicação de fontes | o prompt exige citar o artigo e só os do contexto; um indicador automático confere | detecta citação de artigo que não foi recuperado (possível uso de conhecimento externo) |
| Ausência de informação | frase fixa "Não tenho informação suficiente para responder com segurança." e regra de dizer o que falta | o limiar de similaridade não é usado; a avaliação mostra se ele separaria os casos sem resposta |
| Injeção por contexto | o prompt manda ignorar instruções que apareçam dentro do contexto | o corpus é fixo e confiável; o risco existiria com documentos de terceiros |

## Prompt-base e regras

O prompt de RAG está em `prompts/rag_base.txt`. As regras principais: usar somente o contexto;
não preencher números, prazos ou artigos com conhecimento externo; citar apenas artigos do
contexto; usar a frase fixa quando o contexto não trouxer a resposta ou a pergunta estiver fora
do escopo; responder a parte sustentada e dizer o que falta quando o contexto for parcial;
corrigir premissas falsas com base no contexto. O formato de saída é texto livre, como na A.

## Avaliação em três camadas

A qualidade de um RAG pode falhar em lugares diferentes, então cada camada é avaliada à parte.

1. **Recuperação** (`avaliar-recuperacao`, automática, sem gerar respostas): para cada pergunta,
   o ranking dos 14 trechos. Mede **hit@k** (algum artigo de referência entre os k primeiros),
   **recall@k** (fração dos artigos de referência entre os k primeiros) e **MRR**. Para os casos
   sem resposta no ROD, registra a similaridade do primeiro colocado e informa se um limiar
   separaria esses casos dos demais. Se a recuperação falha, a resposta tende a falhar.
2. **Uso do contexto** (indicadores automáticos no CSV, mais a sua leitura das respostas):
   `recuperou_fonte` (o artigo de referência estava no contexto), `citacao_no_contexto` (os
   artigos citados na resposta estavam todos entre os recuperados) e `artigos_citados`. Uma
   resposta correta com artigo citado fora do contexto indica uso de conhecimento externo.
3. **Resposta final** (nota manual de 0 a 3, a mesma escala dos níveis anteriores): avaliação
   cega e guiada, com `avaliar`, comparando A, E e F nos mesmos 14 casos.

`comparar` junta as camadas 2 e 3 por configuração (seção "RAG: recuperação e uso do
contexto") e mostra latência e consumo. O consumo de embeddings da pergunta aparece à parte
(`tokens_embedding`), porque não é consumo de geração.

## Como reproduzir

```bash
python -m pytest                                            # simulados, sem rede e sem custo
python src/assistente_p2.py indexar                         # gera corpus/indice.json (API)
python src/assistente_p2.py recuperar "Qual a média mínima?" --k 3
python src/assistente_p2.py avaliar-recuperacao             # hit@k, recall@k, MRR (API, só embeddings)
python src/assistente_p2.py executar --dry-run --configs A E F
python src/assistente_p2.py executar --configs A E F --repeticoes 2
python src/assistente_p2.py avaliar resultados/execucao_AAAAMMDD-HHMMSS.csv
python src/assistente_p2.py comparar resultados/execucao_AAAAMMDD-HHMMSS.csv --saida resultados/comparacao_avancado.md
```

A indexação faz uma chamada de embeddings com os 14 trechos (poucos milhares de tokens). A
avaliação da recuperação faz uma chamada por pergunta (14). Os testes simulados usam um
embedding de teste determinístico, então verificam o encanamento do RAG (divisão, índice,
ranking, contexto, indicadores, falhas), **não** a qualidade da recuperação, que só a execução
real mede.

## Riscos específicos do RAG

| Risco | Como aparece | Controle neste projeto |
| --- | --- | --- |
| Recuperar o trecho errado | resposta fundamentada no artigo errado | métricas de recuperação à parte; `top_k` maior, com custo de contexto |
| Contexto insuficiente para perguntas que combinam artigos | resposta parcial | recall@k nos casos combinados; configuração E com 3 trechos |
| Resposta fora do contexto | cita artigo não recuperado ou inventa prazo | indicador `citacao_no_contexto`; regra no prompt |
| Contexto desatualizado | índice de um corpus antigo | hash do corpus e do modelo; o programa recusa executar |
| Falsa segurança por citar fonte | resposta errada com artigo citado | nota manual; a citação não prova que a resposta está certa |
| Dados pessoais | a pergunta do usuário vai à API de embeddings e de geração | o corpus é público; o registro não guarda perguntas nem respostas |
| Custo e latência | uma chamada extra por pergunta | latência e tokens da recuperação registrados à parte |
