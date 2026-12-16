"""Testes da regra do controle automatico (sem plataforma): python -m unittest test_regras"""
import unittest

from regras import PARAR, Limites, avaliar, primeira_acao


def estado(**extra):
    base = {'reportedState': 'RUNNING', 'channelActive': True, 'faultCode': 0, 'batteryFraction': 0.9,
            'reportedFrequency': 20, 'reportedPulseWidth': 500, 'reportedCurrent': 30.0}
    base.update(extra)
    return base


def regras_de(alertas):
    return [a.regra for a in alertas]


class Regras(unittest.TestCase):
    def test_normal_sem_alerta(self):
        self.assertEqual(avaliar(estado()), [])

    def test_parada_nao_estimulando_sem_alerta(self):
        self.assertEqual(avaliar(estado(reportedState='IDLE', channelActive=False, batteryFraction=0.1)), [])

    def test_fault_nao_dispara(self):
        # Em FAULT o firmware ja inibiu a saida e ignora a parada: nada a enviar.
        self.assertEqual(avaliar(estado(reportedState='FAULT', batteryFraction=0.1)), [])

    def test_a1_limiar_padrao_15(self):
        self.assertEqual(Limites().bateria_min, 0.15)
        self.assertEqual(avaliar(estado(batteryFraction=0.30)), [])
        self.assertEqual(avaliar(estado(batteryFraction=0.16)), [])
        alerta = primeira_acao(avaliar(estado(batteryFraction=0.15)))
        self.assertEqual((alerta.regra, alerta.acao), ('A1', PARAR))
        self.assertEqual(regras_de(avaliar(estado(batteryFraction=0.05))), ['A1'])

    def test_a1_limiar_elevado(self):
        limiar = Limites(bateria_min=0.95)  # como no ensaio de bancada
        self.assertEqual(regras_de(avaliar(estado(), limiar)), ['A1'])

    def test_a1_sem_bateria_informada(self):
        self.assertEqual(avaliar(estado(batteryFraction=None)), [])


if __name__ == '__main__':
    unittest.main()
