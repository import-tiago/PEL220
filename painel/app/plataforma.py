"""Acesso comum a Orion, IoT Agent, MySQL e Grafana dentro da rede do Compose."""
import base64
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pymysql

ROOT = Path('/work')
TENANT = 'pel220_fes'
KEY = 'pel220fes'
ORION, IOTA = 'http://orion:1026', 'http://iot-agent:4041'
HEADERS = {'Content-Type': 'application/json', 'Fiware-Service': TENANT, 'Fiware-ServicePath': '/'}


def http(base, path, method='GET', body=None, allowed=(200,), headers=None):
    request_headers = dict(headers or HEADERS)
    if body is None:
        request_headers.pop('Content-Type', None)
    request = Request(base + path, method=method, headers=request_headers,
                      data=None if body is None else json.dumps(body).encode())
    try:
        with urlopen(request, timeout=10) as response:
            code, raw = response.status, response.read()
    except HTTPError as error:
        code, raw = error.code, error.read()
    if code not in allowed:
        raise RuntimeError(f'{method} {path}: HTTP {code}')
    return json.loads(raw) if raw else None


def attr(kind, value):
    return {'type': kind, 'value': value}


def number(value, unit=None):
    result = attr('Number', value)
    if unit:
        result['metadata'] = {'unitCode': attr('Text', unit)}
    return result


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def values(identifier):
    return http(ORION, '/v2/entities/' + quote(identifier, safe='') + '?options=keyValues')


def create(entity):
    http(ORION, '/v2/entities', 'POST', entity, (201, 422))
    observed = values(entity['id'])
    if observed.get('type') != entity['type']:
        raise RuntimeError('Tipo da entidade diverge do provisionado.')


def update(identifier, attributes):
    http(ORION, '/v2/entities/' + quote(identifier, safe='') + '/attrs', 'POST', attributes, (204,))


def database():
    return pymysql.connect(host='mysql-db', user='fes', database=TENANT,
                           password=Path('/run/fes/mysql-password').read_text(), autocommit=True,
                           charset='utf8mb4', connect_timeout=5, read_timeout=15)


def grafana_headers():
    auth = base64.b64encode(b'admin:pel220lab').decode()
    return {'Authorization': 'Basic ' + auth, 'Content-Type': 'application/json'}


def retry(action):
    for attempt in range(60):
        try:
            return action()
        except Exception as error:
            if attempt == 59:
                raise
            print(f'Aguardando {getattr(action, "__name__", "plataforma")} ({type(error).__name__})...', flush=True)
            time.sleep(2)
