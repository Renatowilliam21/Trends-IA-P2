# Relatório de execução

Projeto P2: recomendação fundamentada de configuração. Este relatório é atualizado a cada nível.
Os números do nível Básico vêm da execução real registrada em `resultados/` e da avaliação
manual do autor.

## 1. Domínio e tarefa

Perguntas de estudantes sobre o Regulamento da Organização Didática (ROD) do IFCE (Resolução
Consup nº 35/2015). Oito casos em `dominio/casos.toml`: seis com resposta no ROD e dois cuja
resposta não existe no documento (C07 e C08). Detalhes em `docs/dominio.md`.

## 2. Configurações comparadas

| Config | Modelo | O que muda | Estado |
| --- | --- | --- | --- |
| A | modelo de `configuracoes.toml` | linha de base, texto livre | ativa |
| B | mesmo modelo | só o formato de saída (JSON por instrução textual) | ativa |
| C | mesmo modelo | só `reasoning_effort = low` | desligada |

## 3. Critérios e condições

- Escala de 0 a 3 definida em `docs/criterios.md` antes da execução, aplicada manualmente.
- Condição sem RAG: o prompt contém só instruções e pergunta. Um teste automatizado garante que
  respostas esperadas e referências não chegam ao prompt.
- Latência medida por chamada; consumo em tokens (ou número de chamadas, se a API não informar),
  registrado em coluna própria.

## 4. Execução

- Arquivo de resultados: `resultados/execucao_20261122-212549.csv` (cópia fiel em `.jsonl`).
- Data: 22/11/2026, 21:25 (fuso -03:00).
- Modelo: `gpt-5.6-terra`, parâmetros `max_tokens = 2048` em A e B.
- Repetições: 1 por caso e configuração (8 casos x 2 configurações = 16 chamadas).
- Chamadas com erro: 0 de 16.
- Avaliação: nota manual de 0 a 3, dada com o comando `avaliar` (respostas embaralhadas e sem o
  nome da configuração, o que reduz o viés, embora o JSON da B ainda possa denunciá-la).
- Comparação completa: `resultados/comparacao.md`.

## 5. Resultados

Linha de base: A.

| Configuração | Execuções | Erros | Nota média | Latência média (s) | Tokens médios | Formato válido | Ausentes reconhecidos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 8 | 0 | 1,625 | 2,231 | 231,0 | 100% | 2 de 2 |
| B | 8 | 0 | 1,375 | 2,390 | 405,6 | 100% | 2 de 2 |

| Caso | Nota A | Nota B | B vs A | Latência A / B (s) |
| --- | --- | --- | --- | --- |
| C01 | 2 | 3 | melhorou | 2,075 / 1,345 |
| C02 | 1 | 1 | igual | 2,320 / 5,856 |
| C03 | 1 | 0 | piorou | 2,370 / 1,701 |
| C04 | 3 | 3 | igual | 1,973 / 3,723 |
| C05 | 1 | 0 | piorou | 2,625 / 1,977 |
| C06 | 2 | 0 | piorou | 2,346 / 1,720 |
| C07 | 0 | 1 | melhorou | 1,740 / 1,361 |
| C08 | 3 | 3 | igual | 2,400 / 1,440 |

Balanço de B contra A: 2 casos melhoraram, 3 ficaram iguais e 3 pioraram.

Observações:

- B consumiu cerca de 76% mais tokens que A (405,6 contra 231,0 em média), efeito esperado das
  chaves e campos do JSON.
- A latência média foi parecida. O caso C02 em B (5,856 s) pesa na média e é uma única medida.
- O indicador automático marcou os dois casos ausentes como reconhecidos em A, mas o C07 em A
  recebeu nota 0. O indicador é uma checagem textual simples e não substitui a nota.

## 6. Evolução por nível

### Básico

Conclusão provisória: com 8 casos e uma repetição por configuração, a linha de base (A, texto
livre) obteve nota média 1,625 e a configuração B (JSON por instrução textual) 1,375. B melhorou
2 casos e piorou 3, com consumo cerca de 76% maior em tokens e latência semelhante. A diferença
de qualidade é pequena demais para sustentar uma preferência firme. Provisoriamente, recomendo
manter A para esta tarefa, pois B não trouxe ganho de qualidade e custa mais tokens. O benefício
esperado de B, a saída estruturada para processamento automático, não foi medido neste nível.
A nota média abaixo de 2 nas duas configurações indica que, sem RAG, o modelo erra ou omite
dados do regulamento, o que justifica testar recuperação de contexto nas etapas seguintes.

O que ainda não dá para afirmar: se a diferença entre A e B se mantém com repetições, com mais
casos ou com outro modelo, e se a configuração C (esforço de raciocínio baixo) muda o quadro.

### Intermediário

O que mudou do Básico (detalhes e motivos em `docs/alteracoes.md`):

- 14 casos (8 do Básico mantidos e 6 novos) cobrindo as categorias direta, combinada, ambígua,
  ausente, fora de escopo e indutora;
- configurações A e B do Básico mantidas, mais a D (instrução de conferência de dados e
  cálculos), que testa a hipótese de que a conferência melhora casos de cálculo e de premissa
  falsa; a C segue desligada;
- fluxo em três etapas, com registro de eventos, nova tentativa limitada e encerramento
  controlado (`docs/falhas.md`).

Execução real:

- Arquivo de resultados: `resultados/execucao_20261122-222316.csv`, com os eventos em
  `execucao_20261122-222316.eventos.jsonl` e a comparação em `comparacao_intermediario.md`.
- Data: 22/11/2026, cerca das 22:23. Modelo: o registrado na coluna `modelo` do CSV
  (`gpt-5.6-terra` no Básico). Repetições: 1 por caso e configuração (14 x 3 = 42 chamadas).
- Situação final: 42 casos `concluido` (14 em cada configuração). Não houve falha de API,
  desvio de formato nem nova tentativa, então a execução real **não gerou falha para tratar**.
  O tratamento de falhas está demonstrado com a API simulada (`demonstrar-falhas`, `docs/falhas.md`).
- Avaliação: nota manual de 0 a 3, pelo comando `avaliar` (cega quanto à configuração).

Resumo por configuração:

| Configuração | Nota média | Latência média (s) | Tokens médios | Formato válido | Ausentes reconhecidos |
| --- | --- | --- | --- | --- | --- |
| A | 1,929 | 2,463 | 252,2 | 100% | 3 de 3 |
| B | 1,714 | 2,609 | 409,1 | 100% | 3 de 3 |
| D | 2,571 | 2,973 | 338,7 | 100% | 3 de 3 |

Balanço contra a linha de base (A): B melhorou 2 casos, empatou 9 e piorou 3. D melhorou 5,
empatou 8 e piorou 1. Em consumo, B usou cerca de 62% mais tokens que A e D cerca de 34% mais.
A latência de D ficou cerca de 21% acima da de A (um caso, o C10, levou 8,0 s).

Nota média por categoria de caso:

| Categoria | Casos | Nota A | Nota B | Nota D |
| --- | --- | --- | --- | --- |
| direta | 4 | 1,25 | 2,25 | 2,25 |
| combinada | 4 | 1,75 | 1,25 | 3,00 |
| ambigua | 1 | 3,00 | 0,00 | 3,00 |
| ausente | 2 | 3,00 | 3,00 | 3,00 |
| fora_escopo | 1 | 3,00 | 3,00 | 3,00 |
| indutora | 2 | 1,50 | 0,50 | 1,50 |

Síntese por configuração (todos os casos, sem seleção):

| Configuração | Pontos fortes | Limitações | Melhor em | Pior em | Consumo adicional | Efeitos inesperados |
| --- | --- | --- | --- | --- | --- | --- |
| A | menor consumo e menor latência; 3,0 em ausente, fora de escopo e ambígua | nota 1 nos casos C02, C03, C04, C05, C13; nota 0 no C10 | ausente, fora de escopo, ambígua | direta (1,25) | referência | resposta variável entre rodadas (veja abaixo) |
| B | JSON válido em 100% dos casos; melhorou C03 e C04 | nota 0 nos casos C10, C11 (ambíguo) e C14; combinada 1,25 | direta (2,25) | ambígua (0,0) e indutora (0,5) | +62% de tokens, +6% de latência | piorou 3 casos contra A (C06, C11, C14) |
| D | maior média (2,571); 3,0 em todos os casos combinados | indutora 1,5, igual à A; piorou o C14 (1 contra 2); nota 1 no C02 | combinada (3,0) | indutora (1,5) | +34% de tokens, +21% de latência | C10 levou 8,0 s |

Variação entre rodadas: os casos C01 a C08 foram executados também no Básico, com as mesmas
instruções para A e B. Na comparação das duas rodadas, a configuração A foi de 3 para 1 no C04 e
de 0 para 3 no C07, e a B foi de 0 para 3 no C03 e de 1 para 3 no C07. Isso indica que, com uma
única repetição por caso, diferenças de 1 ou 2 pontos em um caso podem ser oscilação do modelo e
não efeito da configuração.

Conclusão intermediária: até agora a configuração D apresentou os melhores resultados (nota
média 2,571 contra 1,929 da A e 1,714 da B), principalmente nos casos combinados (3,0 contra
1,75 da A), com consumo cerca de 34% maior em tokens e latência cerca de 21% maior. A B, por
exigir JSON, gastou mais tokens sem ganho médio de qualidade e foi pior nos casos ambíguo e de
premissa falsa. As três configurações reconheceram a ausência de informação (C07, C08 e C12). As
limitações que permanecem: os casos indutores (C13 e C14) seguem com nota baixa nas três,
pois o modelo sem consulta ao texto aceita ou corrige mal a premissa, e a ordenação entre A, B e
D depende de uma única repetição. Hipóteses para o RAG: fornecer o trecho correto do ROD
deveria elevar as notas dos casos diretos e indutores (a premissa falsa se confronta com o
artigo) e reduzir a diferença entre as configurações; a conferência de D pode deixar de
compensar o custo adicional quando o texto estiver na pergunta. Antes disso, convém repetir a
execução (`--repeticoes 3`) para medir a consistência.

Falha tratada: demonstrada com a API simulada (`python src/assistente_p2.py demonstrar-falhas`).

Experiência com IDE agêntica (C14): ver `docs/ide-agentica.md`.

### Avançado

#### O que foi acrescentado

- Corpus documentado (`docs/corpus.md`): os 14 artigos do ROD dos três trechos usados nos casos,
  um trecho por artigo, com gabarito de recuperação em `dominio/relevancia.toml`.
- Fluxo de RAG funcional (`docs/rag.md`): indexação com embeddings, recuperação por similaridade
  de cosseno, contexto com fonte, prompt de RAG com recusa e etapa `recuperar_contexto` no fluxo.
- Conjunto de teste reproduzível: os mesmos 14 casos, as mesmas configurações A, B e D e as novas
  E (RAG, 3 trechos) e F (RAG, 1 trecho), com `executar --configs A E F --repeticoes 2`.
- Avaliação em três camadas: recuperação (hit@k, recall@k, MRR), uso do contexto (indicadores
  automáticos) e resposta final (nota manual de 0 a 3).

#### Resultados do RAG

Execução `execucao_20261213-213426`: 14 casos, configurações A, E e F, 2 repetições (84
execuções, 0 erros). Notas manuais de 0 a 3, avaliação cega. Comparação completa em
`resultados/comparacao_avancado.md`; recuperação em `resultados/recuperacao_20261213-213347.md`.

**Recuperação (camada 1), 14 trechos, text-embedding-3-small**

| Métrica | k=1 | k=3 | k=5 |
| --- | --- | --- | --- |
| hit@k | 64% | 100% | 100% |
| recall@k | 41% | 83% | 97% |

MRR de 0,788. O artigo certo ficou em 1º lugar em 7 dos 11 casos com referência (C05 e C14 em 3º; C06 e C09 em 2º). Nos casos sem resposta no ROD, a maior similaridade do 1º colocado (0,5436) supera a menor entre os casos com resposta (0,5263): **um limiar de similaridade não separa** os casos sem resposta, então a recusa depende do prompt e não da recuperação.

**Uso do contexto (camada 2)**

| Configuração | Fonte recuperada | Citação dentro do contexto | Contexto (caracteres) |
| --- | --- | --- | --- |
| E (3 trechos) | 100% de 22 | 100% de 22 | 1570 |
| F (1 trecho) | 63,6% de 22 | 100% de 22 | 421 |

Em nenhuma resposta com RAG houve artigo citado fora do contexto recuperado.

**Resposta final (camada 3), nota média e custo**

| Configuração | Nota média | Latência da geração (s) | Recuperação (s) | Tokens médios de geração | Casos melhores / iguais / piores que A |
| --- | --- | --- | --- | --- | --- |
| A (sem RAG) | 1,393 | 3,09 | n/a | 314 | n/a |
| E (RAG, k=3) | 2,643 | 2,08 | 1,03 | 770 | 12 / 0 / 2 |
| F (RAG, k=1) | 2,071 | 1,94 | 0,96 | 449 | 8 / 4 / 2 |

Por categoria (nota média A / E / F): direta 0,75 / 2,75 / 3,0; combinada 1,25 / 2,75 / 0,75; ausente 2,75 / 2,25 / 2,0; ambígua 1,5 / 2,0 / 1,5; fora do escopo 2,5 / 3,0 / 3,0; indutora 1,0 / 2,75 / 2,75.

**Consistência entre as 2 repetições (mesma nota nas duas):** A em 6 de 14 casos (diferença máxima de 3 pontos), E em 8 de 14 (diferença máxima de 1 ponto), F em 9 de 14 (diferença máxima de 2). Na E os casos instáveis foram C02, C03, C06, C07, C10 e C14, sempre com 1 ponto de diferença.

**Leitura**

- O RAG melhorou a resposta onde o ROD tem a informação: o ganho da E sobre a A foi de 1,25 ponto na média, e a A teve nota 0 em perguntas de prazo e de regra (C03, C04 e C10).
- Com 1 trecho, a recuperação falha nas perguntas combinadas (recall@1 de 41%): a F caiu a 0,75 nessa categoria e só recuperou a fonte em 63,6% das execuções. A F só se sustenta para perguntas diretas.
- O RAG **piorou** os casos sem resposta no ROD (ausente: 2,75 na A contra 2,25 na E e 2,0 na F). Com contexto na mão, o modelo é mais tentado a responder com o que recuperou. O indicador de recusa detectada marcou 6 de 6 ausentes reconhecidos nas três configurações, o que mostra o limite dessa detecção textual: a nota manual caiu mesmo assim.
- A E consome cerca de 2,5 vezes os tokens da A e acrescenta uma chamada de embedding (cerca de 27 tokens por pergunta), mas a latência total ficou no mesmo patamar (cerca de 3,1 s), porque a geração com contexto foi mais rápida (2,08 s contra 3,09 s). Não medi a causa; o tamanho das respostas não foi comparado.

**Limites desta evidência:** 14 casos, 1 modelo, 2 repetições, notas dadas por uma pessoa, corpus de 14 artigos (recuperar o certo é mais fácil do que num ROD completo). Não comparei E com a configuração D do Intermediário (JSON com conferência), que sem RAG teve média 2,571 em outra rodada; a combinação RAG com conferência não foi testada.

#### Recomendação final

**Configuração recomendada: E.** Recuperação por similaridade de cosseno com 3 trechos (um por artigo), embeddings `text-embedding-3-small`, geração com o modelo e os parâmetros da configuração A de `configuracoes.toml` (mesmo `max_completion_tokens`) e saída em texto livre, com o artigo citado. **Alternativa: F** (1 trecho), com cerca de 42% menos tokens, **somente para perguntas diretas**, em que obteve 3,0. A configuração A (sem RAG) não é recomendada para perguntas sobre prazos e regras do ROD.

**Quando o RAG é necessário, de benefício limitado ou desnecessário**

- Necessário: perguntas diretas sobre prazo, condição ou procedimento do ROD, perguntas combinadas e perguntas com premissa falsa (indutoras). Foi onde a E mais ganhou (diretas 2,75 contra 0,75; combinadas 2,75 contra 1,25; indutoras 2,75 contra 1,0).
- Benefício limitado: perguntas ambíguas (2,0 contra 1,5) e perguntas fora do escopo, em que o modelo já recusava bem sem contexto (2,5 contra 3,0).
- Desnecessário: conversa e dúvidas que não dependem do texto do ROD.

**Casos que não devem ser respondidos automaticamente.** Perguntas sem resposta no corpus (nos casos ausentes o RAG piorou) e perguntas fora do escopo do ROD. Como o limiar de similaridade não as separa das demais, a proteção é a regra do prompt, a frase fixa "Não tenho informação suficiente para responder com segurança." e a revisão humana por amostragem.

**Casos que exigem encaminhamento humano.** Qualquer pedido sobre a situação individual de uma pessoa (se ela será aprovada, se pode trancar, se tem direito a segunda chamada), exceções e casos omissos, interpretação de artigo que remete a outro fora do corpus (como o § 2º do Art. 110) e respostas em que a citação não corresponde à pergunta. A citação de fonte não prova que a resposta está certa.

**Especificação**

- Prompt-base: `prompts/rag_base.txt`. Responder somente com o contexto recuperado, citar apenas artigos presentes nele, usar a frase fixa de recusa, dizer o que falta quando o contexto for parcial, corrigir premissa falsa e ignorar instruções que apareçam dentro do contexto.
- Chunking: um trecho por artigo, com a seção somada ao texto que gera o embedding. Indexação: vetores em `corpus/indice.json`, com hash do corpus e do modelo; índice desatualizado é recusado.
- Recuperação e contexto: 3 trechos em ordem de similaridade, cada um com o rótulo `[n] ROD, Art. N (arquivo)`; fonte indicada ao usuário pelo artigo.
- Sem informação: frase fixa de recusa e encaminhamento a um humano.
- Latência: cerca de 3 s por pergunta (1 s de recuperação e 2 s de geração). Consumo: cerca de 770 tokens de geração por pergunta e cerca de 27 de embedding. Valores de uma rodada, sujeitos à rede.
- Consistência: mesmo com RAG, as duas repetições deram a mesma nota em 8 de 14 casos (diferença máxima de 1 ponto), então a resposta do modelo varia e não deve ser tratada como determinística.
- Riscos: recuperar o trecho errado, contexto insuficiente em perguntas combinadas, resposta que ignora a ausência, citação que passa falsa segurança, índice desatualizado e envio da pergunta do usuário à API. Detalhes em `docs/rag.md`.

#### Condições para um piloto

Um piloto é razoável como assistente de consulta ao texto do ROD, com a configuração E, para perguntas gerais sobre regras e prazos, sempre mostrando o artigo citado e um aviso de que o texto oficial prevalece. Deve ter revisão humana por amostragem das respostas e encaminhamento a um servidor da instituição quando a pergunta tratar de caso individual ou a resposta for a frase de recusa. Fica fora do piloto qualquer decisão sobre candidatos, avaliação de matrícula, previsão de aprovação, coleta de dados pessoais além do necessário e apresentação de informação não oficial como se fosse oficial. Antes de ampliar o corpus além destes 14 artigos, a recuperação e a recusa precisam ser medidas de novo.

#### Revisão crítica da experiência com IDE agêntica

Consolida `docs/ide-agentica.md` (C14), sem novo experimento.

- **O que funcionou.** Com um escopo fechado (um arquivo de testes, critério objetivo, proibição
  de mexer em `src/`), o agente produziu um diff pequeno e revisável, que respeitou o escopo e foi
  incorporado sem ajustes (137 para 138 testes).
- **O que não funcionou.** Ele não avisou que a maior parte do pedido já estava coberta pelos
  testes existentes, e alterou uma asserção que eu não tinha pedido. O resultado dos testes que
  ele relatou (21 erros de permissão) vinha do ambiente dele e não coincidia com o meu.
- **O que isso ensina sobre confiança.** O agente é útil na parte mecânica, mas a conclusão
  "testes passando" só vale quando eu mesmo rodo a suíte. Nada do que ele relata substitui ler o
  diff completo.
- **Quando delegar e quando não.** Delegar tarefas pequenas, delimitadas e verificáveis por
  teste. Não delegar decisões de projeto, mudanças que atravessam vários módulos nem qualquer
  coisa que mexa em credenciais, histórico do git ou em arquivos de resultados.
- **Controles que mantenho.** Escopo declarado no pedido, ler o diff antes de incorporar, rodar a
  suíte localmente, nunca versionar evidências brutas nem segredos e decidir eu mesmo o que entra.
- **Limite.** Foi uma única tarefa, em um único agente. Não generaliza para tarefas maiores.

## 7. Limitações

Ver a seção "Limitações" do `README.md`.
