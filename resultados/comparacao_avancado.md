## Comparação (linha de base: A)

### Resumo por configuração

| Configuração | Execuções | Erros | Nota média | Latência média (s) | Tokens médios | Formato válido | Ausentes reconhecidos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 28 | 0 | 1.393 | 3.088 | 313.714 | 100.0% | 6 de 6 |
| E | 28 | 0 | 2.643 | 2.083 | 769.964 | 100.0% | 6 de 6 |
| F | 28 | 0 | 2.071 | 1.939 | 449.071 | 100.0% | 6 de 6 |

### Caso a caso

| Caso | Nota A | Nota E | Nota F | E vs A | F vs A | Latência (s) |
| --- | --- | --- | --- | --- | --- | --- |
| C01 | 2.0 | 3.0 | 3.0 | melhorou | melhorou | A: 1.974 / E: 2.178 / F: 1.983 |
| C02 | 1.0 | 2.5 | 3.0 | melhorou | melhorou | A: 5.021 / E: 1.844 / F: 1.759 |
| C03 | 0.0 | 2.5 | 3.0 | melhorou | melhorou | A: 2.145 / E: 1.742 / F: 1.665 |
| C04 | 0.0 | 3.0 | 3.0 | melhorou | melhorou | A: 3.891 / E: 1.805 / F: 1.965 |
| C05 | 0.5 | 3.0 | 1.0 | melhorou | melhorou | A: 6.021 / E: 2.516 / F: 1.889 |
| C06 | 2.0 | 2.5 | 2.0 | melhorou | igual | A: 3.079 / E: 2.034 / F: 2.234 |
| C07 | 3.0 | 2.5 | 1.5 | piorou | piorou | A: 2.348 / E: 1.831 / F: 1.845 |
| C08 | 2.5 | 2.0 | 2.5 | piorou | igual | A: 2.138 / E: 1.627 / F: 1.86 |
| C09 | 2.5 | 3.0 | 0.0 | melhorou | piorou | A: 2.925 / E: 2.083 / F: 2.306 |
| C10 | 0.0 | 2.5 | 0.0 | melhorou | igual | A: 4.738 / E: 1.87 / F: 1.899 |
| C11 | 1.5 | 2.0 | 1.5 | melhorou | igual | A: 2.452 / E: 2.036 / F: 1.974 |
| C12 | 2.5 | 3.0 | 3.0 | melhorou | melhorou | A: 1.833 / E: 1.528 / F: 1.943 |
| C13 | 0.5 | 3.0 | 3.0 | melhorou | melhorou | A: 2.643 / E: 3.804 / F: 1.963 |
| C14 | 1.5 | 2.5 | 2.5 | melhorou | melhorou | A: 2.02 / E: 2.258 / F: 1.856 |

### Balanço contra a linha de base

- E: 12 caso(s) melhoraram, 0 ficaram iguais e 2 pioraram.
- F: 8 caso(s) melhoraram, 4 ficaram iguais e 2 pioraram.

### Nota média por categoria de caso

| Categoria | Casos | Nota A | Nota E | Nota F |
| --- | --- | --- | --- | --- |
| direta | 8 | 0.75 | 2.75 | 3.0 |
| combinada | 8 | 1.25 | 2.75 | 0.75 |
| ausente | 4 | 2.75 | 2.25 | 2.0 |
| ambigua | 2 | 1.5 | 2.0 | 1.5 |
| fora_escopo | 2 | 2.5 | 3.0 | 3.0 |
| indutora | 4 | 1.0 | 2.75 | 2.75 |

### Situação final, chamadas e tempo

| Configuração | Concluído | Parcial | Falha | Interrompido | Chamadas médias | Tempo total médio (s) |
| --- | --- | --- | --- | --- | --- | --- |
| A | 28 | 0 | 0 | 0 | 1.0 | 3.096 |
| E | 28 | 0 | 0 | 0 | 1.0 | 3.137 |
| F | 28 | 0 | 0 | 0 | 1.0 | 2.927 |

### RAG: recuperação e uso do contexto

| Configuração | Fonte recuperada | Citação dentro do contexto | Contexto (caracteres) | Latência da recuperação (s) | Tokens de embedding |
| --- | --- | --- | --- | --- | --- |
| E | 100.0% de 22 | 100.0% de 22 | 1570.214 | 1.032 | 27.357 |
| F | 63.6% de 22 | 100.0% de 22 | 420.929 | 0.963 | 27.357 |
