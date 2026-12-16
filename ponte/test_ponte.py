"""Testes da ponte sem hardware: python -m unittest -v

O transporte falso responde com mensagens no formato do firmware; nao simula a placa.
"""
import argparse
import asyncio
import json
import unittest

import protocolo as p
from ponte import Ponte, Sessao


class ProtocoloTest(unittest.TestCase):
    def test_faixas(self):
        self.assertIsNone(p.validate(1, 30, 300, 50, 500, 10000))
        self.assertIn('f=', p.validate(1, 137, 300, 50, 0, 0))
        self.assertIn('passo', p.validate(1, 30, 305, 50, 0, 0))
        self.assertIn('slot', p.validate(1, 100, 2000, 50, 0, 0))  # 2*2000+6950 > 10000
        self.assertIn('r=', p.validate(1, 30, 300, 50, 150, 0))

    def test_codifica(self):
        self.assertEqual(p.encode_channel(1, 10, 500, 100, 1000, 0),
                         '{"ch":1,"f":10,"w":500,"i":100,"r":1000,"t":0}')

    def test_decodifica_mensagens_assincronas(self):
        self.assertEqual(p.decode('START')[0], 'ignorada')
        self.assertEqual(p.decode('{"power":"off"}')[0], 'ignorada')
        self.assertEqual(p.decode('{"result":"valid"}')[0], 'resultado')

    def test_visao_do_canal(self):
        view = p.channel_view({'st': 2, 'fault': 0, 'bat': 97, 'on': 1,
                               'f': [30] + [0] * 7, 'w': [300] + [0] * 7, 'i': [50] + [0] * 7})
        self.assertEqual((view['state'], view['active'], view['battery'], view['i']), ('RUNNING', True, 0.97, 50))


class TransporteFalso:
    """Responde como o firmware: resultado para ch/stop e estado para st. Pode ficar mudo."""
    def __init__(self):
        self.on_line = self.on_disconnect = lambda *a: None
        self.connected, self.mudo, self.enviados = True, False, []
        self.canal = {'f': 0, 'w': 0, 'i': 0, 'on': 0}

    async def send(self, line):
        self.enviados.append(line)
        if self.mudo:
            return
        data = json.loads(line)
        if 'ch' in data:
            reply = {'result': 'valid'}
            i = data['i']
            if i > p.I_MAX:
                i, reply = p.I_MAX, {'result': 'valid', 'i': p.I_MAX, 'limited': True}
            self.canal = {'f': data['f'], 'w': data['w'], 'i': i, 'on': int(i > 0)}
        elif 'stop' in data:
            reply = {'result': 'valid'}
            self.canal['on'] = 0
        else:
            c = self.canal
            reply = {'st': 1 if c['on'] else 0, 'fault': 0, 'bat': 97, 'on': c['on'],
                     'f': [c['f']] + [0] * 7, 'w': [c['w']] + [0] * 7, 'i': [c['i']] + [0] * 7}
        asyncio.get_running_loop().call_soon(self.on_line, json.dumps(reply))

    async def close(self):
        pass


class PonteTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.transport = TransporteFalso()
        args = argparse.Namespace(chave='k', dispositivo='d', i_max=100, w_max=500, f_max=50, permitir_continuo=False)
        self.ponte = Ponte(self.transport, args)
        self.ponte.loop = asyncio.get_running_loop()
        self.sent = []
        self.ponte._publish = lambda topic, payload: self.sent.append((topic, payload))

    def cmdexe(self):
        return [payload for topic, payload in self.sent if topic.endswith('cmdexe')]

    async def test_configura_e_publica(self):
        await self.ponte.command('configureChannel', 'A1|30|300|50|500|5000')
        self.assertEqual(self.transport.enviados[0], '{"ch":1,"f":30,"w":300,"i":50,"r":500,"t":5000}')
        self.assertEqual(self.cmdexe()[-1], {'configureChannel': 'A1|valid'})
        attrs = [payload for topic, payload in self.sent if topic.endswith('attrs')][-1]
        self.assertEqual((attrs['f'], attrs['w'], attrs['i'], attrs['a']), (30, 300, 5.0, True))

    async def test_teto_de_bancada_e_continuo(self):
        await self.ponte.command('configureChannel', 'A2|30|300|150|500|5000')
        self.assertTrue(self.cmdexe()[-1]['configureChannel'].startswith('A2|rejected|i=150'))
        await self.ponte.command('configureChannel', 'A3|30|300|50|500|0')
        self.assertTrue(self.cmdexe()[-1]['configureChannel'].startswith('A3|rejected|duracao'))
        self.assertEqual(self.transport.enviados, [])  # nada chegou a placa

    async def test_limites_de_largura_e_frequencia(self):
        await self.ponte.command('configureChannel', 'A5|30|510|50|500|5000')
        self.assertTrue(self.cmdexe()[-1]['configureChannel'].startswith('A5|rejected|w=510'))
        await self.ponte.command('configureChannel', 'A6|51|300|50|500|5000')
        self.assertTrue(self.cmdexe()[-1]['configureChannel'].startswith('A6|rejected|f=51'))

    async def test_limitada_com_teto_alto(self):
        self.ponte.args.i_max = 1000
        await self.ponte.command('configureChannel', 'A4|30|300|500|0|2000')
        self.assertEqual(self.cmdexe()[-1], {'configureChannel': 'A4|limited|461'})

    async def test_timeout(self):
        self.transport.mudo = True
        sessao = Sessao(self.transport)
        self.assertIsNone(await sessao.request(p.STATUS_QUERY, 'estado', timeout=0.2, attempts=2))
        self.assertEqual(len(self.transport.enviados), 2)

    async def test_sem_enlace(self):
        self.transport.connected = False
        await self.ponte.command('configureChannel', 'A7|30|300|50|500|5000')
        self.assertEqual(self.cmdexe()[-1], {'configureChannel': 'A7|timeout'})
        self.assertEqual(self.transport.enviados, [])

    async def test_consulta_e_parada(self):
        await self.ponte.command('queryStatus', 'Q1')
        self.assertEqual(self.cmdexe()[-1], {'queryStatus': 'Q1|IDLE'})
        await self.ponte.command('stopStimulation', 'S1')
        self.assertEqual(self.cmdexe()[-1], {'stopStimulation': 'S1|valid'})


if __name__ == '__main__':
    unittest.main()
