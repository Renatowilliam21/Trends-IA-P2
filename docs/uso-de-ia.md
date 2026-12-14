# Uso de IA no desenvolvimento

**Ferramenta usada no desenvolvimento:** Claude (Anthropic), em conversa de chat com acesso a
terminal, para esta versão de referência.
**Serviço de LLM da aplicação:** OpenAI, por API REST.

## O que a IA fez

- Propôs a estrutura do repositório, as configurações A, B e C e os casos de teste.
- Escreveu o código, os testes simulados e a documentação.
- Redigiu a primeira versão da escala de avaliação.

## O que foi verificado por uma pessoa

- Os testes simulados rodam sem rede e sem custo (`python -m pytest`).
- As respostas esperadas dos casos foram conferidas contra o texto do ROD.
- A execução real, as notas e a conclusão provisória são feitas por quem avalia, não pela IA.

## Intermediário

A IDE agêntica pedida em C14 é uma experiência do próprio autor e está registrada em
`docs/ide-agentica.md`. A conversa com Claude usada para montar esta referência não substitui
esse registro.

## Avançado

O código do RAG (corpus, embeddings, índice, recuperação, contexto, avaliação da recuperação e
testes simulados) e a documentação em `docs/rag.md` e `docs/corpus.md` foram escritos com o
apoio do Claude, em conversa de chat com acesso a terminal, a partir das decisões do autor:
embeddings da OpenAI, o corpus dos três trechos do P0 e um trecho por artigo. As execuções com
a API, as notas, a leitura dos resultados e a recomendação final são do autor. A revisão crítica
da IDE agêntica (C14) consolida o registro já feito em `docs/ide-agentica.md`.

## Observação

Quem reaproveitar este material para a própria entrega deve descrever aqui o seu uso de IA
com as próprias palavras, o que aceitou, o que corrigiu e o que recusou.
