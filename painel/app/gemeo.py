"""Gemeo digital do canal 1 da STIMGRASP.

Recebe notificacoes do Orion, reconstrui a forma de onda a partir dos
parametros informados e envia configureChannel/stopStimulation
pelo caminho Orion -> IoT Agent -> MQTT -> ponte -> placa. Cada comando tem
identificador, prazo e verificacao solicitado x informado.

Controle automatico (regras.py): com ele ligado, o gemeo para a placa sozinho
quando o canal estimula com a bateria igual ou abaixo do limiar (regra A1).
O modo fica na entidade DigitalTwin do Orion e sobrevive a reinicios.
"""
import argparse
import json
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, '/work/ponte')
import protocolo as p  # noqa: E402  (montado de ../ponte; mesmas regras da ponte)
import regras  # noqa: E402
from plataforma import (ROOT, IOTA, KEY, ORION, attr, create, database, grafana_headers, http, iso, number,  # noqa: E402
                        retry, update, values)  # noqa: E402

DEVICES = {'stimgrasp-ble01': 'urn:ngsi-ld:Stimulator:StimGrasp-BLE-01'}
TWINS = {'stimgrasp-ble01': 'urn:ngsi-ld:DigitalTwin:StimGrasp-BLE-01'}
SOURCES = {'stimgrasp-ble01': 'physical_ble'}
# Limites de uso do gemeo (a ponte aplica os seus): corrente total da placa, w <= 500 us, f <= 50 Hz.
I_CAP = int(os.getenv('GEMEO_I_MAX', str(p.I_MAX)))  # 0,1 mA
W_CAP = int(os.getenv('GEMEO_W_MAX', '500'))         # us, largura de cada fase
F_CAP = int(os.getenv('GEMEO_F_MAX', '50'))          # Hz
PORT = int(os.getenv('GEMEO_PORT', '8082'))
EVIDENCE = ROOT / 'evidencias-gemeo'
WEB = Path(__file__).with_name('gemeo_web')

lock = threading.Condition()
shadow = {entity: {} for entity in DEVICES.values()}   # ultimo estado notificado (keyValues)
seen_at = {entity: 0.0 for entity in DEVICES.values()}
commands = deque(maxlen=40)
pending = {}
counter = {'n': 0}
# Controle automatico: modo e limiar ficam no Orion (entidade DigitalTwin) e sao lidos na subida,
# para que um reinicio nao desligue nem religue o automatico sem ninguem pedir.
auto = {device: {'on': True, 'limits': regras.Limites(bateria_min=float(os.getenv('GEMEO_BAT_MIN', '0.15'))),
                 'alerts': [], 'lastAction': None, 'actedAt': 0.0}
        for device in DEVICES}
AUTO_COOLDOWN_S = 5


# -- modelo -------------------------------------------------------------------
def metrics(f, w, i, r, t):
    period_us = 1_000_000 / f
    return {
        'periodMs': round(period_us / 1000, 3),
        'chargePerPhaseUc': round(i / 10 * w / 1000, 3),
        'dutyCycle': round(2 * w / period_us, 4),
        'slotUs': p.slot_us(w),
        'frameUs': p.frame_us(f),
        'admissible': p.slot_us(w) <= p.frame_us(f),
        'currentMa': i / 10,
        'plateauMs': max(0, t - 2 * r) if t else None,
    }


def check_profile(f, w, i, r, t):
    reason = p.validate(1, f, w, i, r, t)
    if reason:
        return reason
    if i > I_CAP:
        return f'i={i / 10:.1f} mA acima do limite do gemeo ({I_CAP / 10:.1f} mA)'
    if w > W_CAP:
        return f'w={w} us acima do limite do gemeo ({W_CAP} us)'
    if f > F_CAP:
        return f'f={f} Hz acima do limite do gemeo ({F_CAP} Hz)'
    if i > 0 and t == 0:
        return 'duracao continua (t=0) nao permitida pelo gemeo'
    return None


def profile_args(body):
    try:
        return tuple(int(body[k]) for k in ('f', 'w', 'i', 'r', 't'))
    except (KeyError, TypeError, ValueError):
        raise ValueError('informe f, w, i, r e t inteiros')


# -- plataforma ---------------------------------------------------------------
def setup():
    http(ORION, '/version')
    with database() as connection, connection.cursor() as cursor:
        columns = ('recvTimeTs', 'recvTime', 'fiwareServicePath', 'entityId', 'entityType',
                   'attrName', 'attrType', 'attrValue', 'attrMd')
        definition = ','.join(f'`{column}` TEXT' for column in columns)
        for name in ('Stimulator', 'StimulationProfile', 'StimulationEvent', 'DigitalTwin'):
            cursor.execute(f'CREATE TABLE IF NOT EXISTS `{name}` ({definition})')
    existing = http(ORION, '/v2/subscriptions?limit=1000')
    for path in sorted((ROOT / 'subscriptions').glob('*.json')):
        body = json.loads(path.read_text())
        old = next((s for s in existing if s.get('description') == body['description']), None)
        if old:
            http(ORION, '/v2/subscriptions/' + old['id'], 'PATCH', body, (204,))
        else:
            http(ORION, '/v2/subscriptions', 'POST', body, (201,))
    group = json.loads((ROOT / 'modelo-dados/iota-grupo.json').read_text())
    if not any(item.get('apikey') == KEY for item in http(IOTA, '/iot/services').get('services', [])):
        http(IOTA, '/iot/services', 'POST', group, (201,))
    provisioned = {item.get('device_id'): item.get('entity_name')
                   for item in http(IOTA, '/iot/devices').get('devices', [])}
    for item in json.loads((ROOT / 'modelo-dados/iota-dispositivos.json').read_text())['devices']:
        create({'id': item['entity_name'], 'type': 'Stimulator',
                'dataSource': attr('Text', SOURCES[item['device_id']]),
                'electricalMeasurement': attr('Text', 'not_measured'), 'linkState': attr('Text', 'unknown')})
        registered = provisioned.get(item['device_id'])
        if registered and registered != item['entity_name']:
            # Telemetria anterior ao cadastro gera autoprovisionamento com outro nome; refazer.
            http(IOTA, '/iot/devices/' + item['device_id'] + '?apikey=' + KEY, 'DELETE', None, (204,))
            http(ORION, '/v2/entities/' + quote(registered, safe='') + '?type=Stimulator', 'DELETE', None, (204, 404))
            registered = None
        if registered:
            http(IOTA, '/iot/devices/' + item['device_id'] + '?apikey=' + KEY, 'PUT',
                 {key: item[key] for key in ('apikey', 'attributes', 'commands', 'static_attributes')}, (204,))
        else:
            http(IOTA, '/iot/devices', 'POST', {'devices': [item]}, (201,))
    for device, entity in DEVICES.items():
        twin = auto[device]
        create({'id': TWINS[device], 'type': 'DigitalTwin', 'refStimulator': attr('Relationship', entity),
                'automaticControl': attr('Boolean', True),
                'batteryThreshold': number(twin['limits'].bateria_min, 'C62'),
                'lastRule': attr('Text', 'nenhuma'), 'lastReason': attr('Text', 'nenhuma'),
                'lastActionAt': number(0, 'SEC')})
        stored = values(TWINS[device])
        twin['on'] = stored.get('automaticControl', True) is not False
        if isinstance(stored.get('batteryThreshold'), (int, float)):
            twin['limits'].bateria_min = float(stored['batteryThreshold'])
        merge(values(entity))
    modes = ', '.join(f"{d}: {'ligado' if t['on'] else 'desligado'}" for d, t in auto.items())
    print(f'Gemeo: tabelas, subscricoes, dispositivo BLE e DigitalTwin provisionados (automatico {modes}).',
          flush=True)


def merge(data):
    entity = data.get('id')
    if entity not in shadow:
        return
    with lock:
        shadow[entity].update({k: v for k, v in data.items() if k not in ('id', 'type')})
        seen_at[entity] = time.time()
        lock.notify_all()


def wait_for(predicate, timeout, entity):
    """Espera uma condicao no estado-sombra; consulta o Orion se a notificacao atrasar."""
    deadline = time.monotonic() + timeout
    with lock:
        while True:
            result = predicate(shadow[entity])
            if result:
                return result
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            lock.wait(min(remaining, .5))
            if time.monotonic() > deadline - timeout + 1:  # fallback por consulta direta
                lock.release()
                try:
                    merge(values(entity))
                except Exception:
                    pass
                finally:
                    lock.acquire()


def new_id():
    counter['n'] += 1
    return 'Gemeo-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + f'-{counter["n"]:03d}'


def command(device, name, command_id, value):
    entity = DEVICES[device]
    http(ORION, '/v2/entities/' + quote(entity, safe='') + '/attrs?type=Stimulator', 'PATCH',
         {name: attr('command', value)}, (204,))


def record(entry):
    EVIDENCE.mkdir(exist_ok=True)
    with (EVIDENCE / 'comandos.jsonl').open('a', encoding='utf-8') as log:
        log.write(json.dumps(entry, ensure_ascii=False) + '\n')


def apply_profile(device, f, w, i, r, t):
    entity = DEVICES[device]
    command_id = new_id()
    sent = time.time()
    m = metrics(f, w, i, r, t)
    profile = 'urn:ngsi-ld:StimulationProfile:' + command_id
    create({'id': profile, 'type': 'StimulationProfile', 'refStimulator': attr('Relationship', entity),
            'commandId': attr('Text', command_id), 'channel': number(1),
            'requestedFrequency': number(f, 'HTZ'), 'requestedPulseWidth': number(w, 'B98'),
            'requestedCurrent': number(i / 10, '4K'), 'rampTime': number(r, 'C26'),
            'requestedDuration': number(t, 'C26'), 'period': number(m['periodMs'], 'C26'),
            'chargePerPhase': {'type': 'Number', 'value': m['chargePerPhaseUc'],
                               'metadata': {'unitText': attr('Text', 'uC')}},
            'dutyCycle': number(m['dutyCycle'], 'C62'), 'slotTime': number(m['slotUs'], 'B98'),
            'admissible': attr('Boolean', m['admissible']), 'requestedAt': number(round(sent, 3), 'SEC'),
            'profileStatus': attr('Text', 'pendente'), 'dataSource': attr('Text', SOURCES[device])})
    entry = {'commandId': command_id, 'device': device, 'command': 'configureChannel',
             'requested': {'f': f, 'w': w, 'i': i, 'r': r, 't': t}, 'sentAt': iso(sent), 'outcome': 'pendente'}
    with lock:
        pending[device] = entry
        commands.appendleft(entry)
    baseline = shadow[entity].get('receivedAt') or 0  # evita comparar relogios do PC e do Docker
    threading.Thread(target=follow_profile, args=(device, entry, profile, sent, baseline), daemon=True).start()
    command(device, 'configureChannel', command_id, f'{command_id}|{f}|{w}|{i}|{r}|{t}')
    return entry


def bridge_answer(entity, name, command_id, timeout):
    def answered(s):
        info = s.get(name + '_info')
        if isinstance(info, str) and info.startswith(command_id + '|'):
            return info.split('|')[1:]
        return None
    return wait_for(answered, timeout, entity)


def follow_profile(device, entry, profile, sent, baseline):
    entity = DEVICES[device]
    req = entry['requested']
    answer = bridge_answer(entity, 'configureChannel', entry['commandId'], 12)
    bridge = answer[0] if answer else 'sem_resposta'
    reported = None
    if bridge in ('valid', 'limited'):
        expected_i = int(answer[1]) if bridge == 'limited' and len(answer) > 1 else req['i']

        def matches(s):
            if (s.get('receivedAt') or 0) <= baseline or s.get('reportedFrequency') is None:
                return None
            snap = {'f': s.get('reportedFrequency'), 'w': s.get('reportedPulseWidth'),
                    'i': round((s.get('reportedCurrent') or 0) * 10), 'state': s.get('reportedState')}
            entry['_last'] = snap
            return snap if (snap['f'], snap['w'], snap['i']) == (req['f'], req['w'], expected_i) else None
        reported = wait_for(matches, 4, entity)
        if reported:
            outcome = 'limitado' if bridge == 'limited' else 'confirmado'
        else:
            reported = entry.pop('_last', None)
            outcome = 'divergente' if reported else 'sem_confirmacao'
    elif bridge in ('invalid', 'rejected'):
        outcome = 'rejeitado'
    else:
        outcome = 'sem_confirmacao'
    entry.pop('_last', None)
    accepted_ms = round((time.time() - sent) * 1000)
    # Segunda parte da pergunta central: o perfil aceito colocou o canal em estimulação?
    stimulation = None
    if outcome in ('confirmado', 'limitado') and req['i'] > 0:
        running = wait_for(lambda s: s if (s.get('receivedAt') or 0) > baseline
                           and s.get('reportedState') == 'RUNNING' and s.get('channelActive') is True
                           else None, 5, entity)
        stimulation = {'observed': bool(running),
                       'ms': round((time.time() - sent) * 1000) if running else None}
    finish(device, entry, outcome, bridge, reported, sent, answer, profile, accepted_ms, stimulation)


def stop(device, trigger='manual', alert=None):
    entity = DEVICES[device]
    command_id = new_id()
    sent = time.time()
    entry = {'commandId': command_id, 'device': device, 'command': 'stopStimulation',
             'sentAt': iso(sent), 'outcome': 'pendente', 'trigger': trigger}
    if alert:
        entry.update(rule=alert.regra, ruleReason=alert.motivo)
    with lock:
        pending[device] = entry
        commands.appendleft(entry)
    baseline = shadow[entity].get('receivedAt') or 0

    def follow():
        answer = bridge_answer(entity, 'stopStimulation', command_id, 12)
        bridge = answer[0] if answer else 'sem_resposta'
        if bridge == 'valid':
            off = wait_for(lambda s: s if (s.get('receivedAt') or 0) > baseline and s.get('channelActive') is False
                           else None, 12, entity)
            outcome = 'confirmado' if off else 'divergente'
            reported = {'state': off.get('reportedState')} if off else None
        else:
            outcome, reported = ('rejeitado' if bridge == 'invalid' else 'sem_confirmacao'), None
        finish(device, entry, outcome, bridge, reported, sent, answer, None)
    threading.Thread(target=follow, daemon=True).start()
    command(device, 'stopStimulation', command_id, command_id)
    return entry


def finish(device, entry, outcome, bridge, reported, sent, answer, profile, latency=None, stimulation=None):
    entity = DEVICES[device]
    if latency is None:
        latency = round((time.time() - sent) * 1000)
    entry.update(outcome=outcome, bridgeResult=bridge, reported=reported, latencyMs=latency,
                 bridgeDetail='|'.join(answer[1:]) if answer and len(answer) > 1 else None)
    if stimulation is not None:
        entry.update(stimulating=stimulation['observed'], timeToStimulationMs=stimulation['ms'])
    req = entry.get('requested', {})
    event = {'id': 'urn:ngsi-ld:StimulationEvent:' + entry['commandId'], 'type': 'StimulationEvent',
             'refStimulator': attr('Relationship', entity), 'requestId': attr('Text', entry['commandId']),
             'eventType': attr('Text', entry['command']), 'eventTime': number(round(sent, 3), 'SEC'),
             'bridgeResult': attr('Text', bridge), 'outcome': attr('Text', outcome),
             'latency': number(latency, 'C26'), 'dataSource': attr('Text', SOURCES[device]),
             'electricalMeasurement': attr('Text', 'not_measured'),
             'trigger': attr('Text', entry.get('trigger', 'manual'))}
    if entry.get('rule'):
        event.update(rule=attr('Text', entry['rule']), ruleReason=attr('Text', entry['ruleReason']))
    if profile:
        event['refStimulationProfile'] = attr('Relationship', profile)
        event.update({'requestedFrequency': number(req['f'], 'HTZ'), 'requestedPulseWidth': number(req['w'], 'B98'),
                      'requestedCurrent': number(req['i'] / 10, '4K')})
    if reported and 'f' in reported:
        event.update({'reportedFrequency': number(reported['f'], 'HTZ'),
                      'reportedPulseWidth': number(reported['w'], 'B98'),
                      'reportedCurrent': number(reported['i'] / 10, '4K')})
    if reported and reported.get('state'):
        event['reportedState'] = attr('Text', reported['state'])
    if stimulation is not None:
        event['stimulating'] = attr('Boolean', stimulation['observed'])
        if stimulation['ms'] is not None:
            event['timeToStimulation'] = number(stimulation['ms'], 'C26')
    try:
        create(event)
        if profile:
            update(profile, {'profileStatus': attr('Text', outcome)})
    except Exception as error:
        entry['platformError'] = str(error)
    with lock:
        pending.pop(device, None)
        lock.notify_all()
    record(entry)
    print(f"{entry['command']} {entry['commandId']}: {outcome} ({bridge}, {latency} ms)", flush=True)


# -- controle automatico ------------------------------------------------------
def persist_twin(device, attributes):
    try:
        update(TWINS[device], attributes)
    except Exception as error:
        print(f'DigitalTwin {device}: falha ao gravar no Orion ({error})', flush=True)


def evaluate(device, now=None):
    """Avalia a regra sobre o estado-sombra e decide; chamado com o lock adquirido."""
    now = now or time.time()
    twin = auto[device]
    twin['alerts'] = regras.avaliar(shadow[DEVICES[device]], twin['limits'])
    action = regras.primeira_acao(twin['alerts'])
    if not (action and twin['on'] and device not in pending and now - twin['actedAt'] >= AUTO_COOLDOWN_S):
        return None
    twin['actedAt'] = now
    twin['lastAction'] = {'rule': action.regra, 'reason': action.motivo, 'at': iso(now)}
    return action


def auto_loop():
    while True:
        actions = []
        with lock:
            lock.wait(.5)  # acorda a cada notificacao (merge) ou a cada 0,5 s
            for device in DEVICES:
                action = evaluate(device)
                if action:
                    actions.append((device, action))
        for device, action in actions:
            print(f'Automatico {device}: {action.regra} -> parar ({action.motivo})', flush=True)
            try:
                stop(device, 'automatico', action)
            except Exception as error:
                print(f'Automatico {device}: parada nao enviada ({error})', flush=True)
            persist_twin(device, {'lastRule': attr('Text', action.regra), 'lastReason': attr('Text', action.motivo),
                                  'lastActionAt': number(round(time.time(), 3), 'SEC')})


def set_mode(device, on):
    with lock:
        auto[device]['on'] = bool(on)
    persist_twin(device, {'automaticControl': attr('Boolean', bool(on))})
    return auto[device]['on']


def set_limits(device, battery_min):
    if not 0 <= battery_min <= 1:
        raise ValueError('bateriaMin deve estar entre 0 e 1')
    with lock:
        auto[device]['limits'].bateria_min = battery_min
    persist_twin(device, {'batteryThreshold': number(battery_min, 'C62')})
    return battery_min


# -- HTTP ---------------------------------------------------------------------
def snapshot():
    now = time.time()
    with lock:
        devices = {}
        for device, entity in DEVICES.items():
            s = dict(shadow[entity])
            heard = seen_at[entity] if s.get('receivedAt') else 0
            twin = auto[device]
            devices[device] = {'entity': entity, 'source': SOURCES[device], 'state': s,
                               'ageS': None if not heard else round(now - heard, 1), 'pending': device in pending,
                               'automatic': {'on': twin['on'], 'batteryMin': twin['limits'].bateria_min,
                                             'alerts': [vars(a) for a in twin['alerts']],
                                             'lastAction': twin['lastAction']}}
        return {'iMax': I_CAP, 'devices': devices, 'commands': list(commands),
                'limits': {'fMin': p.F_MIN, 'fMax': min(F_CAP, p.F_MAX), 'wMin': p.W_MIN, 'wMax': min(W_CAP, p.W_MAX), 'wStep': p.W_STEP,
                           'rMax': p.R_MAX, 'rStep': p.R_STEP, 'tMax': p.T_MAX, 'ovh': p.SLOT_OVERHEAD_US}}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind='application/json'):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind + ('; charset=utf-8' if kind.startswith(('text', 'application/json')) else ''))
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        length = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(length) or b'{}')

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ('/', '/index.html'):
            return self.send(200, (WEB / 'index.html').read_bytes(), 'text/html')
        if path == '/saude':
            return self.send(200, {'ok': True})
        if path == '/estado':
            return self.send(200, snapshot())
        self.send(404, {'erro': 'rota inexistente'})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = self.body()
        except ValueError:
            return self.send(400, {'erro': 'JSON invalido'})
        if path == '/notificacao':
            for item in body.get('data', []):
                merge(item)
            return self.send(200, {'ok': True})
        if path == '/e-se':
            try:
                args = profile_args(body)
            except ValueError as error:
                return self.send(400, {'erro': str(error)})
            return self.send(200, {'valido': check_profile(*args) is None, 'motivo': check_profile(*args),
                                   'metricas': metrics(*args)})
        device = body.get('dispositivo')
        if path in ('/aplicar', '/parar'):
            if device not in DEVICES:
                return self.send(400, {'erro': 'dispositivo desconhecido'})
            if device in pending:
                return self.send(409, {'erro': 'ha um comando pendente para este dispositivo'})
            try:
                if path == '/parar':
                    return self.send(202, stop(device))
                args = profile_args(body)
                reason = check_profile(*args)
                if reason:
                    return self.send(400, {'erro': reason})
                return self.send(202, apply_profile(device, *args))
            except ValueError as error:
                return self.send(400, {'erro': str(error)})
            except RuntimeError as error:
                return self.send(502, {'erro': str(error)})
        self.send(404, {'erro': 'rota inexistente'})

    def do_PUT(self):
        path = urlparse(self.path).path
        try:
            body = self.body()
        except ValueError:
            return self.send(400, {'erro': 'JSON invalido'})
        device = body.get('dispositivo') or next(iter(DEVICES))
        if device not in DEVICES:
            return self.send(400, {'erro': 'dispositivo desconhecido'})
        if path == '/modo':
            if not isinstance(body.get('automatico'), bool):
                return self.send(400, {'erro': 'informe automatico true ou false'})
            return self.send(200, {'automatico': set_mode(device, body['automatico'])})
        if path == '/limites':
            try:
                return self.send(200, {'bateriaMin': set_limits(device, float(body['bateriaMin']))})
            except (KeyError, TypeError, ValueError) as error:
                return self.send(400, {'erro': f'bateriaMin invalido ({error})'})
        self.send(404, {'erro': 'rota inexistente'})


def serve():
    retry(setup)
    threading.Thread(target=auto_loop, daemon=True).start()
    server = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print(f'GEMEO PRONTO - http://localhost:{PORT}/ (onda reconstruida dos parametros; sem corrente medida)',
          flush=True)
    server.serve_forever()


# -- verificacao da plataforma ---------------------------------------------------
def verify(entity=DEVICES['stimgrasp-ble01'], hours=24):
    """Assinaturas, historico pelo Cygnus e as tres consultas do painel pelo Grafana (ultimas horas)."""
    subs = [s for s in http(ORION, '/v2/subscriptions?limit=1000')
            if s.get('description', '').startswith('PEL220 FES gemeo ')]
    if len(subs) != 5 or any(s.get('notification', {}).get('lastSuccessCode') != 200 for s in subs):
        raise RuntimeError('Subscricoes do gemeo sem HTTP 200.')
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(DISTINCT e.entityId) FROM StimulationEvent e JOIN StimulationEvent s"
                       " ON s.entityId = e.entityId AND s.attrName='refStimulator' AND s.attrValue=%s"
                       " WHERE e.attrName='outcome' AND CAST(e.recvTimeTs AS UNSIGNED) > %s",
                       [entity, int((time.time() - hours * 3600) * 1000)])
        events = cursor.fetchone()[0]
    if not events:
        raise RuntimeError(f'Nenhum evento da placa no MySQL nas ultimas {hours} h: aplique um perfil antes.')
    dashboard = http('http://grafana:3000', '/api/dashboards/uid/pel220-gemeo', headers=grafana_headers())['dashboard']
    rows = {}
    for panel in dashboard['panels']:
        query = dict(panel['targets'][0])
        name = sorted((ROOT / 'sql').glob(f"0{panel['id']}-*.sql"))[0]
        if name.read_text().strip() != query['rawSql'].strip():
            raise RuntimeError('SQL difere do target do painel: ' + name.name)
        query['rawSql'] = query['rawSql'].replace('${device:sqlstring}', "'" + entity + "'")
        query.update({'intervalMs': 1000, 'maxDataPoints': 1000})
        answer = http('http://grafana:3000', '/api/ds/query', 'POST',
                      {'queries': [query], 'from': str(int((time.time() - hours * 3600) * 1000)),
                       'to': str(int(time.time() * 1000))}, headers=grafana_headers())['results']['A']
        frames = answer.get('frames') or []
        count = len(frames[0]['data']['values'][0]) if frames and frames[0]['data']['values'] else 0
        if answer.get('error') or not count:
            raise RuntimeError('Consulta Grafana vazia: ' + name.name)
        rows[name.name] = count
    print(f'Historico: {events} eventos no MySQL, consultas Grafana {rows}.', flush=True)
    return {'eventsInMysql': events, 'grafanaRows': rows, 'subscriptionsHttp200': len(subs)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['servir', 'setup', 'verificar'])
    {'servir': serve, 'setup': lambda: retry(setup), 'verificar': verify}[parser.parse_args().action]()
