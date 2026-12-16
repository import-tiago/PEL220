"""Regra do controle automatico do gemeo (funcao pura, sem plataforma).

A regra A1 olha o estado-sombra da placa e devolve um alerta com acao
'parar' quando o canal estimula com a bateria igual ou abaixo do limiar.
Com o controle automatico ligado, o gemeo envia stopStimulation sozinho;
com ele desligado, o alerta aparece, mas nenhum comando sai (sombra digital).
A parada de emergencia continua local, no botao da placa: a regra e uma
camada a mais, nunca a unica protecao.
"""
from dataclasses import dataclass

PARAR = 'parar'


@dataclass
class Limites:
    bateria_min: float = 0.15  # fracao da carga; para com bateria <= limiar


@dataclass(frozen=True)
class Alerta:
    regra: str
    acao: str
    motivo: str


def estimulando(estado):
    return estado.get('reportedState') == 'RUNNING' and estado.get('channelActive') is True


def avaliar(estado, limites=None):
    """Retorna a lista de alertas ativos (vazia ou so a A1)."""
    limites = limites or Limites()
    if not estimulando(estado):
        return []
    bateria = estado.get('batteryFraction')
    if bateria is not None and bateria <= limites.bateria_min:
        return [Alerta('A1', PARAR, f'bateria em {bateria:.0%}, igual ou abaixo de {limites.bateria_min:.0%}')]
    return []


def primeira_acao(alertas):
    return next((a for a in alertas if a.acao == PARAR), None)
