"""Nova tentativa limitada para falhas transitórias, compartilhada pelo modelo e pelos embeddings."""
from erros import ErroAssistente, ErroServico

ESPERA_MAXIMA_S = 8.0


def consultar_modelo(corpo, servico, params, chamar, dormir, ao_tentar):
    """Etapa 2. Devolve (resposta, tentativas). Repete só falhas transitórias, no máximo
    params.max_tentativas vezes, com espera crescente. Levanta o último erro se esgotar."""
    ultimo = None
    for tentativa in range(1, params.max_tentativas + 1):
        try:
            resposta = chamar(corpo, servico)
        except ErroServico as erro:
            ao_tentar(tentativa, erro)
            ultimo = (erro, tentativa)
            if not erro.transitorio or tentativa == params.max_tentativas:
                break
            dormir(min(params.espera_base_s * 2 ** (tentativa - 1), ESPERA_MAXIMA_S))
        except ErroAssistente as erro:
            ao_tentar(tentativa, erro)
            ultimo = (erro, tentativa)
            break
        else:
            ao_tentar(tentativa, None)
            return resposta, tentativa
    erro, tentativas = ultimo
    erro.tentativas = tentativas
    raise erro
