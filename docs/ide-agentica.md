# Experiência com IDE agêntica (C14)

Experiência prática, feita pelo autor em 13/12/2026, na branch `feature/ide-agentica`: delegar uma tarefa delimitada a uma IDE com recursos agênticos, revisar o diff, testar e decidir.

## Tarefa delegada

Ampliar os testes de `src/formato.py` com mais desvios de JSON, alterando apenas `tests/test_formato.py`.

Escolhi essa tarefa porque ela é pequena, tem um critério objetivo de verificação (`python -m pytest`) e permite ver se o agente respeita o escopo.

## Registro

| Item | Conteúdo |
| --- | --- |
| Ferramenta e versão | VS Code com GitHub Copilot Chat em modo Agent, modelo Copilot Fusion (plano gratuito) |
| Tarefa delegada | Acrescentar testes de desvios de JSON em `tests/test_formato.py` |
| Instrução resumida | Descrevi o projeto e o papel de `src/formato.py` (validação da resposta em JSON, função `processar`) e citei os testes existentes e o comando `python -m pytest`. Pedi testes para chaves extras, `certeza` inválida, `informacao_ausente` como texto, `fundamento` com tipo errado, resposta vazia, JSON com texto antes e depois e lista no lugar de objeto. Restringi a alteração a `tests/test_formato.py`, proibi mexer em `src/formato.py` e instalar dependências, e pedi que, se um teste revelasse erro, ele apenas relatasse |
| Alteração produzida | `git diff --stat`: 1 arquivo, 8 inserções e 1 remoção (`tests/test_formato.py`). Um teste novo, `test_json_com_texto_antes_e_depois`, e a asserção de `test_json_que_nao_e_objeto` reforçada para conferir a mensagem "não é um objeto JSON" |
| Resultado da revisão | Li o diff completo. O teste novo cobre um caso que não existia (JSON cercado por texto antes e depois, diferente do bloco de código). A asserção reforçada é coerente com `formato.py`, que devolve o motivo "a resposta não é um objeto JSON" para listas. Só o arquivo pedido foi alterado, sem dependência nova e sem mudança em `src/` |
| Problemas identificados | (1) O agente não avisou que 6 dos 7 desvios que pedi já estavam cobertos por `test_json_fora_do_contrato` e `test_json_que_nao_e_objeto`. Ele acrescentou só o que faltava, mas ficou implícito. O erro de calibragem foi do meu pedido, que listou exemplos já testados, e a ferramenta não o questionou. (2) O agente alterou um teste existente (a asserção reforçada) sem que eu pedisse; ficou dentro do arquivo permitido, mas era uma mudança não solicitada. (3) O relatório do agente trouxe 21 erros de `PermissionError` na suíte completa e a ausência de pytest no Python do sistema. Esses problemas eram do ambiente dele, não do código: na minha máquina a suíte passou |
| Correções feitas | Nenhuma alteração no diff. Verifiquei por conta própria a suíte completa no meu ambiente, em vez de aceitar o resultado relatado pelo agente |
| Teste utilizado | `python -m pytest -q` no ambiente virtual do projeto. Antes: 137 passaram, 1 deselecionado. Depois: 138 passaram, 1 deselecionado. O agente relatou 22 passados em `tests/test_formato.py` e, na suíte completa do ambiente dele, 117 passados e 21 erros de permissão |
| Decisão | Incorporar sem ajustes. O diff é pequeno, o teste novo cobre um caso real, o escopo foi respeitado e a suíte passa na minha máquina. Não incorporo nada além disso: os casos de vários desvios simultâneos e de `fundamento` nulo com `certeza` válida ficam como melhoria futura |

## O que aprendi

- O agente foi útil para a parte mecânica (escrever o teste e encontrar o ponto onde inseri-lo), mas não substituiu a revisão: só ao ler o diff e o arquivo existente percebi que a maior parte do pedido já estava coberta.
- Um pedido com lista de exemplos sem checar o que já existe produz pouca mudança. Antes de delegar, vale ler os testes atuais.
- O resultado dos testes relatado pelo agente não era o mesmo que o meu, por diferenças de ambiente. Por isso rodei o pytest eu mesmo.

## Antes de incorporar

- [x] li o diff completo e entendi cada alteração
- [x] a alteração respeita o escopo pedido e não mexeu em arquivos alheios
- [x] verifiquei dependências novas (nenhuma)
- [x] `python -m pytest` passa; comparei o comportamento antes e depois (137 e 138 testes)
- [x] corrigi ou descartei o que não era adequado (nada precisou ser descartado)
