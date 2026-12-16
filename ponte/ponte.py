"""Ponte IoT da STIMGRASP: BLE <-> MQTT do IoT Agent JSON.

Unica dona da conexao com a placa: nao executar junto com o app STIMGRASP.
Uma requisicao pendente por vez. Telemetria de {"st":1} a cada periodo; comandos
configureChannel, stopStimulation e queryStatus chegam do IoT Agent por MQTT e
voltam por cmdexe como "id|resultado". A emergencia continua local (botao/app).
"""
import argparse
import asyncio
import json
import socket
import time
import zlib

import paho.mqtt.client as mqtt

import protocolo as p

FFE1 = '0000ffe1-0000-1000-8000-00805f9b34fb'
CHUNK, CHUNK_DELAY = 20, 0.025


class LineBuffer:
    def __init__(self, sink):
        self.sink, self.data = sink, b''

    def feed(self, chunk):
        self.data += bytes(chunk)
        while b'\n' in self.data:
            line, self.data = self.data.split(b'\n', 1)
            self.sink(line.decode(errors='replace').strip('\r'))


class BleakTransport:
    """Enlace BLE com o modulo HM-10/BT05 da placa: notificacoes e escrita na FFE1."""
    def __init__(self, address=None, name='STIMGRASP'):
        self.address, self.name = address, name
        self.client = None
        self.on_line = self.on_disconnect = lambda *a: None

    @property
    def connected(self):
        return self.client is not None and self.client.is_connected

    async def connect(self):
        from bleak import BleakClient, BleakScanner
        if self.address:
            device = await BleakScanner.find_device_by_address(self.address, timeout=10)
        else:
            device = await BleakScanner.find_device_by_filter(
                lambda d, ad: (d.name or ad.local_name or '').upper().startswith(self.name.upper()), timeout=10)
        if device is None:
            raise ConnectionError('STIMGRASP nao encontrada no scan BLE')
        buffer = LineBuffer(lambda line: self.on_line(line))
        self.client = BleakClient(device, disconnected_callback=lambda _: self.on_disconnect())
        await self.client.connect()
        await self.client.start_notify(FFE1, lambda _, data: buffer.feed(data))
        print(f'BLE conectado: {device.name} {device.address}', flush=True)

    async def send(self, line):
        raw = (line + '\n').encode()
        for start in range(0, len(raw), CHUNK):
            await self.client.write_gatt_char(FFE1, raw[start:start + CHUNK], response=False)
            await asyncio.sleep(CHUNK_DELAY)

    async def close(self):
        if self.client:
            await self.client.disconnect()


class Sessao:
    """Fila serial: uma requisicao pendente; respostas classificadas por tipo."""
    def __init__(self, transport):
        self.transport = transport
        self.lock = asyncio.Lock()
        self.waiting = None  # (tipo, future)
        transport.on_line = self._line

    def _line(self, line):
        kind, data = p.decode(line)
        if self.waiting and kind == self.waiting[0] and not self.waiting[1].done():
            self.waiting[1].set_result(data)

    async def request(self, line, kind, timeout=1.5, attempts=1):
        async with self.lock:
            for _ in range(attempts):
                if not self.transport.connected:
                    return None
                future = asyncio.get_running_loop().create_future()
                self.waiting = (kind, future)
                try:
                    await self.transport.send(line)
                    return await asyncio.wait_for(future, timeout)
                except (asyncio.TimeoutError, ConnectionError, OSError):
                    continue
                finally:
                    self.waiting = None
            return None


class Ponte:
    def __init__(self, transport, args):
        self.transport, self.args = transport, args
        self.sessao = Sessao(transport)
        self.loop = None
        base = f'/{args.chave}/{args.dispositivo}'
        self.topic_cmd = base + '/cmd'
        self.topic_attrs = f'/json/{args.chave}/{args.dispositivo}/attrs'
        self.topic_cmdexe = f'/json/{args.chave}/{args.dispositivo}/cmdexe'
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='ponte-' + args.dispositivo)
        self.mqtt.on_connect = lambda c, u, f, rc, pr: c.subscribe(self.topic_cmd, qos=1)
        self.mqtt.on_message = self._mqtt_message
        transport.on_disconnect = lambda: self.loop.call_soon_threadsafe(self._publish_link, 'disconnected')

    # -- MQTT ----------------------------------------------------------------
    def _publish(self, topic, payload):
        self.mqtt.publish(topic, json.dumps(payload, separators=(',', ':')), qos=1)

    def _publish_link(self, state):
        self._publish(self.topic_attrs, {'ln': state, 'rx': round(time.time(), 3)})

    def _mqtt_message(self, client, userdata, message):
        try:
            payload = json.loads(message.payload)
        except ValueError:
            return
        for command, value in payload.items():
            asyncio.run_coroutine_threadsafe(self.command(command, str(value)), self.loop)

    # -- placa ---------------------------------------------------------------
    async def telemetry(self):
        status = await self.sessao.request(p.STATUS_QUERY, 'estado', attempts=2)
        if status is None:
            self._publish_link('no_response' if self.transport.connected else 'disconnected')
            return None
        view = p.channel_view(status, 1)
        payload = {'st': view['state'], 'fc': view['fault'], 'a': view['active'],
                   'f': view['f'], 'w': view['w'], 'i': view['i'] / 10,
                   'rx': round(time.time(), 3), 'ln': 'connected'}
        if view['battery'] is not None:
            payload['b'] = view['battery']
        self._publish(self.topic_attrs, payload)
        return view

    def _check_bench(self, f, w, i, r, t):
        reason = p.validate(1, f, w, i, r, t)
        if reason:
            return reason
        if i > self.args.i_max:
            return f'i={i} acima do limite {self.args.i_max} (0,1 mA)'
        if w > self.args.w_max:
            return f'w={w} us acima do limite {self.args.w_max} us'
        if f > self.args.f_max:
            return f'f={f} Hz acima do limite {self.args.f_max} Hz'
        if i > 0 and t == 0 and not self.args.permitir_continuo:
            return 'duracao continua (t=0) bloqueada na ponte'
        return None

    async def command(self, name, value):
        request_id, _, rest = value.partition('|')
        if name == 'configureChannel':
            try:
                f, w, i, r, t = (int(x) for x in rest.split('|'))
            except ValueError:
                return self._reply(name, request_id, 'rejected', 'formato id|f|w|i|r|t')
            reason = self._check_bench(f, w, i, r, t)
            if reason:
                return self._reply(name, request_id, 'rejected', reason)
            result = await self.sessao.request(p.encode_channel(1, f, w, i, r, t), 'resultado', attempts=2)
            await self.telemetry()
            if result is None:
                return self._reply(name, request_id, 'timeout')
            if result.get('result') != 'valid':
                return self._reply(name, request_id, 'invalid')
            if result.get('limited'):
                return self._reply(name, request_id, 'limited', str(result.get('i')))
            return self._reply(name, request_id, 'valid')
        if name == 'stopStimulation':
            result = await self.sessao.request(p.STOP, 'resultado', attempts=2)
            await self.telemetry()
            return self._reply(name, request_id, 'timeout' if result is None else result.get('result', 'invalid'))
        if name == 'queryStatus':
            view = await self.telemetry()
            return self._reply(name, request_id, 'timeout' if view is None else view['state'])
        return self._reply(name, request_id, 'rejected', 'comando desconhecido')

    def _reply(self, name, request_id, outcome, detail=None):
        text = '|'.join(x for x in (request_id, outcome, detail) if x is not None)
        self._publish(self.topic_cmdexe, {name: text})
        print(f'{name} {text}', flush=True)

    # -- laco ----------------------------------------------------------------
    async def run(self):
        self.loop = asyncio.get_running_loop()
        host, _, port = self.args.mqtt.partition(':')
        self.mqtt.connect_async(host, int(port or 1883), 30)
        self.mqtt.loop_start()
        try:
            while True:
                if not self.transport.connected:
                    try:
                        await self.transport.connect()
                        await self.sessao.request(p.LIMITS_QUERY, 'limites')
                    except Exception as error:  # scan vazio ou placa ocupada
                        print(f'Sem enlace com a placa ({type(error).__name__}: {error}); nova tentativa em 3 s',
                              flush=True)
                        self._publish_link('disconnected')
                        await asyncio.sleep(3)
                        continue
                await self.telemetry()
                await asyncio.sleep(self.args.periodo)
        finally:
            self.mqtt.loop_stop()
            await self.transport.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ble', action='store_true', help='aceito por compatibilidade; o enlace e sempre BLE')
    parser.add_argument('--endereco', help='MAC BLE; sem ele procura pelo prefixo do nome')
    parser.add_argument('--nome', default='STIMGRASP')
    parser.add_argument('--mqtt', default='localhost:1884')
    parser.add_argument('--chave', default='pel220fes')
    parser.add_argument('--dispositivo', default='stimgrasp-ble01', help='device_id no IoT Agent')
    parser.add_argument('--i-max', type=int, default=p.I_MAX, help='limite de corrente em 0,1 mA (padrao 461 = 46,1 mA)')
    parser.add_argument('--w-max', type=int, default=500, help='limite da largura de fase em us')
    parser.add_argument('--f-max', type=int, default=50, help='limite de frequencia em Hz')
    parser.add_argument('--permitir-continuo', action='store_true')
    parser.add_argument('--periodo', type=float, default=1.0)
    args = parser.parse_args()
    transport = BleakTransport(args.endereco, args.nome)
    args.dispositivo = args.dispositivo or 'stimgrasp-ble01'
    guard = single_instance(args.dispositivo)
    if guard is None:
        raise SystemExit(f'Outra ponte de {args.dispositivo} ja esta rodando neste computador. '
                         'Encerre-a antes (duas pontes disputam o MQTT e uma responde timeout sem a placa).')
    print(f'Ponte {args.dispositivo}: MQTT {args.mqtt}, limites {args.i_max / 10:.1f} mA, '
          f'{args.w_max} us, {args.f_max} Hz', flush=True)
    asyncio.run(Ponte(transport, args).run())


def single_instance(device):
    """Reserva uma porta local por dispositivo; devolve None se outra ponte ja a usa.

    Duas pontes do mesmo dispositivo usam o mesmo client_id MQTT: o Mosquitto derruba
    uma a cada conexao da outra, e a que nao tem a placa responde timeout aos comandos.
    """
    port = 47000 + zlib.crc32(device.encode()) % 1000
    guard = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
        guard.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        guard.bind(('127.0.0.1', port))
        guard.listen(1)
    except OSError:
        guard.close()
        return None
    return guard


if __name__ == '__main__':
    main()
