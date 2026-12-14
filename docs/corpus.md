# Corpus do RAG

## Origem e escopo

O corpus são os **mesmos três trechos do ROD** que definiram as respostas esperadas dos 14
casos de teste (Regulamento da Organização Didática do IFCE, Resolução Consup nº 35, de 22 de
junho de 2015, documento público). Os textos vêm do repositório de apoio do P0 e foram
transcritos do PDF oficial. O conteúdo oficial prevalece sobre qualquer transcrição.

| Arquivo | Artigos | Assunto |
| --- | --- | --- |
| `corpus/rod_avaliacao.txt` | 97 a 100 | etapas, média parcial, aprovação e avaliação final |
| `corpus/rod_segunda_chamada.txt` | 110 a 112 | prazos e procedimento |
| `corpus/rod_trancamento.txt` | 149 a 155 | trancamento de matrícula e de componente curricular |

Total: **14 artigos**, que viram 14 trechos indexados.

## Por que este corpus

- Mantém a comparação sem e com RAG direta: os casos e as configurações A, B e D continuam
  valendo, e a única diferença da configuração E é o contexto recuperado.
- Cada caso do tipo `resposta` tem a resposta em algum artigo do corpus. Os casos do tipo
  `ausente` (C07, C08 e C12) continuam sem resposta nele, então medem o comportamento diante da
  ausência de informação.
- É pequeno o bastante para conferir à mão cada trecho recuperado.

**Limite importante:** com apenas 14 trechos, recuperar o artigo certo é mais fácil do que seria
no ROD inteiro. Os resultados de recuperação deste projeto **não** se estendem a um corpus de
centenas de artigos.

## Particionamento: um trecho por artigo

Cada artigo, com os seus parágrafos e incisos, é um trecho (`src/corpus.py`). Os motivos:

- o artigo é a unidade que o ROD usa para citar, então a fonte indicada ao usuário é o artigo;
- permite medir a recuperação com um gabarito simples (o número do artigo);
- evita cortar uma regra ao meio, como aconteceria com janelas de tamanho fixo.

Regras da divisão:

- um trecho começa na linha `Art. N.` e termina antes do próximo artigo;
- cabeçalhos de seção ou capítulo não entram no texto do artigo anterior: o último cabeçalho
  visto vira o campo `secao` do artigo seguinte e é somado ao texto que gera o embedding, para
  separar assuntos parecidos (por exemplo, trancamento de matrícula e de componente curricular);
- as linhas de identificação do arquivo (fonte e descrição) são ignoradas.

Cada trecho tem identificador (`rod_segunda_chamada#art110`), número do artigo, arquivo de
origem, seção e texto. O rótulo de fonte enviado ao modelo é `ROD, Art. N (arquivo.txt)`.

## Limites do particionamento

- O Art. 100 é longo e reúne várias regras (curso técnico e graduação, parágrafos sobre a média
  final). Um único trecho recuperado traz tudo, mas ocupa mais contexto.
- Referências cruzadas entre artigos (por exemplo, o § 2º do Art. 110 remete ao Art. 109, que não
  está no corpus) não são resolvidas.
- Uma pergunta que combina artigos de assuntos diferentes depende de recuperar mais de um
  trecho (`top_k`).

## Atualização

Se qualquer arquivo de `corpus/` mudar, o índice fica desatualizado. O programa compara o
identificador (hash) do corpus com o do índice e **recusa executar** com um índice que não
corresponde, pedindo `python src/assistente_p2.py indexar`. O mesmo vale se o modelo de
embeddings configurado mudar.

## Gabarito da recuperação

`dominio/relevancia.toml` lista, para cada caso com resposta no ROD, os artigos que a sustentam.
Foi derivado do campo `referencia` de `dominio/casos.toml` antes de qualquer execução com RAG e
nunca é enviado ao modelo. Os casos `ausente` ficam sem artigo de referência. Esse arquivo
alimenta as métricas de recuperação (hit@k, recall@k, MRR) e os indicadores de uso do contexto.
