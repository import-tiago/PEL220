"""Ensaio de bancada pelo caminho FIWARE, usando a API do gemeo (http://localhost:8082).

Modos:
  manual      N ciclos: aplicar um perfil, esperar a estimulacao, manter, parar pela pagina (API).
              Tempos medidos pelo gemeo: aceitacao (latencyMs), inicio (timeToStimulationMs)
              e parada (latencyMs do stopStimulation).
  automatico  N ciclos: aplicar, esperar a estimulacao e subir o limiar de bateria (regra A1)
              acima da bateria informada. O gemeo para a placa sozinho; mede-se o tempo da
              mudanca do limiar ate a acao (deteccao) e da acao ate o canal inativo (parada).
              O limiar original e restaurado ao fim de cada ciclo.

Precisa da plataforma e da ponte BLE no ar, com a placa na carga de 1 kOhm. Nunca em pessoa.
Exemplo: python ferramentas\\ensaio_gemeo.py manual --ciclos 30 --saida painel\\execucao-gemeo\\ensaio-20261211
"""
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

INTERVALO_ACOES_S = 5  # AUTO_COOLDOWN_S do gemeo
CAMPOS = ['instante', 'configuracao', 'ciclo', 'f', 'w', 'i', 't', 'resultado',
          'aceitacao_ms', 'inicio_ms', 'parada_ms', 'deteccao_ms', 'regra', 'observacao']


def api(base, path, method='GET', body=None):
    request = Request(base + path, method=method, headers={'Content-Type': 'application/json'},
                      data=None if body is None else json.dumps(body).encode())
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read() or b'{}')
    except HTTPError as error:
        raise RuntimeError(f'{method} {path}: HTTP {error.code} {error.read().decode(errors="replace")}')


def comando(base, command_id, prazo=30):
    """Espera o comando sair de 'pendente' e devolve a entrada do historico do gemeo."""
    limite = time.monotonic() + prazo
    while time.monotonic() < limite:
        for entrada in api(base, '/estado')['commands']:
            if entrada['commandId'] == command_id and entrada['outcome'] != 'pendente':
                return entrada
        time.sleep(.2)
    raise RuntimeError(f'{command_id} sem conclusao em {prazo} s')


def dispositivo(base):
    estado = api(base, '/estado')
    nome = next(iter(estado['devices']))
    return nome, estado['devices'][nome]


def esperar_livre(base, prazo=20):
    limite = time.monotonic() + prazo
    while time.monotonic() < limite:
        _, d = dispositivo(base)
        if not d['pending'] and not d['state'].get('channelActive'):
            return
        time.sleep(.3)
    raise RuntimeError('placa nao ficou livre (comando pendente ou canal ativo)')


def aplicar(base, nome, perfil):
    f, w, i, t = perfil
    enviado = api(base, '/aplicar', 'POST', {'dispositivo': nome, 'f': f, 'w': w, 'i': i, 'r': 0, 't': t})
    return comando(base, enviado['commandId'])


def ciclo_manual(base, nome, n, perfil, args):
    f, w, i, t = perfil
    linha = dict(instante=datetime.now(timezone.utc).isoformat(timespec='milliseconds'), configuracao='fiware_manual',
                 ciclo=n, f=f, w=w, i=i, t=t)
    esperar_livre(base)
    cfg = aplicar(base, nome, perfil)
    linha.update(resultado=cfg['outcome'], aceitacao_ms=cfg.get('latencyMs'), inicio_ms=cfg.get('timeToStimulationMs'))
    if cfg['outcome'] not in ('confirmado', 'limitado') or not cfg.get('stimulating'):
        return dict(linha, observacao='perfil sem estimulacao observada')
    time.sleep(args.manter)
    parada = comando(base, api(base, '/parar', 'POST', {'dispositivo': nome})['commandId'])
    if parada['outcome'] != 'confirmado':
        return dict(linha, observacao=f"parada {parada['outcome']}")
    return dict(linha, parada_ms=parada.get('latencyMs'))


def ciclo_automatico(base, nome, n, perfil, args):
    f, w, i, t = perfil
    linha = dict(instante=datetime.now(timezone.utc).isoformat(timespec='milliseconds'), configuracao='fiware_automatico',
                 ciclo=n, f=f, w=w, i=i, t=t)
    esperar_livre(base)
    _, d = dispositivo(base)
    if not d['automatic']['on']:
        raise SystemExit('Controle automatico desligado: ligue-o na pagina antes do ensaio.')
    original = d['automatic']['batteryMin']
    ultima = d['automatic'].get('lastAction')
    if ultima:  # o gemeo espera 5 s entre acoes; sem isso a deteccao mediria essa espera
        desde = time.time() - datetime.fromisoformat(ultima['at'].replace('Z', '+00:00')).timestamp()
        time.sleep(max(0.0, INTERVALO_ACOES_S + 0.5 - desde))
    cfg = aplicar(base, nome, perfil)
    linha.update(resultado=cfg['outcome'], aceitacao_ms=cfg.get('latencyMs'), inicio_ms=cfg.get('timeToStimulationMs'))
    if cfg['outcome'] not in ('confirmado', 'limitado') or not cfg.get('stimulating'):
        return dict(linha, observacao='perfil sem estimulacao observada')
    antes = {c['commandId'] for c in api(base, '/estado')['commands']}
    bateria = dispositivo(base)[1]['state'].get('batteryFraction')
    if bateria is None or bateria >= 1:
        raise SystemExit('Bateria informada ausente ou em 100 %: a regra A1 nao pode ser provocada pelo limiar.')
    try:
        t_limiar = time.time()
        api(base, '/limites', 'PUT', {'dispositivo': nome, 'bateriaMin': 1.0})
        limite = time.monotonic() + 15
        acao = None
        while acao is None and time.monotonic() < limite:
            acao = next((c for c in api(base, '/estado')['commands']
                         if c['commandId'] not in antes and c.get('trigger') == 'automatico'), None)
            time.sleep(.1)
        if acao is None:
            return dict(linha, observacao='o gemeo nao agiu em 15 s')
        acao = comando(base, acao['commandId'])
    finally:
        api(base, '/limites', 'PUT', {'dispositivo': nome, 'bateriaMin': original})
    enviado = datetime.fromisoformat(acao['sentAt'].replace('Z', '+00:00')).timestamp()
    linha.update(regra=acao.get('rule'), deteccao_ms=round((enviado - t_limiar) * 1000))
    if acao['outcome'] != 'confirmado':
        return dict(linha, observacao=f"parada automatica {acao['outcome']}")
    return dict(linha, parada_ms=acao.get('latencyMs'))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('modo', choices=['manual', 'automatico'])
    parser.add_argument('--ciclos', type=int, default=30)
    parser.add_argument('--saida', required=True, help='pasta do ensaio')
    parser.add_argument('--gemeo', default='http://localhost:8082')
    parser.add_argument('--f', type=int, default=20)
    parser.add_argument('--w', type=int, default=200)
    parser.add_argument('--i', type=int, default=5, help='mA inteiros (padrao 5 mA)')
    parser.add_argument('--t', type=int, default=5000, help='duracao em ms')
    parser.add_argument('--manter', type=float, default=1.0)
    parser.add_argument('--intervalo', type=float, default=1.0)
    args = parser.parse_args()
    if args.i > 10 or args.t == 0:
        raise SystemExit('Perfil fora do ensaio de bancada (i <= 10 mA, t finita).')
    perfil = (args.f, args.w, args.i * 10, args.t)
    nome, _ = dispositivo(args.gemeo)
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    arquivo = saida / f'fiware_{args.modo}.csv'
    novo = not arquivo.exists()
    executar = ciclo_manual if args.modo == 'manual' else ciclo_automatico
    try:
        with arquivo.open('a', newline='', encoding='utf-8') as destino:
            escritor = csv.DictWriter(destino, CAMPOS)
            if novo:
                escritor.writeheader()
            for n in range(1, args.ciclos + 1):
                linha = executar(args.gemeo, nome, n, perfil, args)
                escritor.writerow(linha)
                destino.flush()
                print(f"{n:>3} {linha.get('resultado')}: aceitacao {linha.get('aceitacao_ms')} ms, "
                      f"inicio {linha.get('inicio_ms')} ms, deteccao {linha.get('deteccao_ms')} ms, "
                      f"parada {linha.get('parada_ms')} ms {linha.get('observacao') or ''}", flush=True)
                time.sleep(args.intervalo)
    finally:
        try:
            if dispositivo(args.gemeo)[1]['state'].get('channelActive'):
                api(args.gemeo, '/parar', 'POST', {'dispositivo': nome})
        except Exception as error:
            print(f'Atencao: verifique a placa ({error})')
    print(f'Gravado em {arquivo}')


if __name__ == '__main__':
    main()
