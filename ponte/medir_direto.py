"""Linha de base: os mesmos comandos do gemeo, enviados direto por BLE, sem FIWARE.

Mede, para cada ciclo, com as mesmas definicoes do gemeo:
  aceitacao  do envio de {"ch":..} ate um {"st":1} informar f, w e i pedidos;
  inicio     do envio de {"ch":..} ate o estado RUNNING com o canal ativo;
  parada     do envio de {"stop":1} ate o canal informado como inativo.
O estado e consultado com o mesmo periodo da telemetria da ponte (1 s), para que
a diferenca entre os dois caminhos seja a da plataforma, nao a da amostragem.

Usa a mesma reserva de instancia da ponte: a ponte MQTT precisa estar parada.
Bancada: carga de 1 kOhm, nunca em pessoa. Exemplo:
  .venv\\Scripts\\python medir_direto.py --ciclos 30 --saida ..\\painel\\execucao-gemeo\\ensaio-20261211
"""
import argparse
import asyncio
import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import protocolo as p
from ponte import BleakTransport, Sessao, single_instance

CAMPOS = ['instante', 'configuracao', 'ciclo', 'f', 'w', 'i', 't', 'resultado',
          'aceitacao_ms', 'inicio_ms', 'parada_ms', 'deteccao_ms', 'regra', 'observacao']


def ms(t0):
    return round((time.monotonic() - t0) * 1000)


async def estado(sessao):
    status = await sessao.request(p.STATUS_QUERY, 'estado', attempts=2)
    return None if status is None else p.channel_view(status, 1)


async def esperar(sessao, condicao, prazo, periodo, primeira_imediata=True):
    """Consulta o estado a cada periodo ate a condicao valer ou o prazo acabar."""
    limite = time.monotonic() + prazo
    if not primeira_imediata:
        await asyncio.sleep(periodo)
    while time.monotonic() < limite:
        view = await estado(sessao)
        if view is not None and condicao(view):
            return view
        await asyncio.sleep(periodo)
    return None


async def ciclo(sessao, n, perfil, args):
    f, w, i, r, t = perfil
    linha = dict(instante=datetime.now(timezone.utc).isoformat(timespec='milliseconds'), configuracao='ble_direto',
                 ciclo=n, f=f, w=w, i=i, t=t)
    t0 = time.monotonic()
    resposta = await sessao.request(p.encode_channel(1, f, w, i, r, t), 'resultado', attempts=2)
    if resposta is None or resposta.get('result') != 'valid':
        if resposta is None:
            return dict(linha, resultado='sem_confirmacao')
        return dict(linha, resultado='rejeitado', observacao=f"resposta da placa: {resposta.get('result')}")
    aceito = await esperar(sessao, lambda v: (v['f'], v['w'], v['i']) == (f, w, i), 4, args.periodo)
    if aceito is None:
        return dict(linha, resultado='divergente')
    linha.update(resultado='confirmado', aceitacao_ms=ms(t0))
    rodando = await esperar(sessao, lambda v: v['state'] == 'RUNNING' and v['active'], 5, args.periodo,
                            primeira_imediata=aceito['state'] == 'RUNNING' and aceito['active'])
    if rodando is None:
        return dict(linha, observacao='canal nao entrou em estimulacao')
    linha['inicio_ms'] = ms(t0)
    await asyncio.sleep(args.manter)
    t1 = time.monotonic()
    resposta = await sessao.request(p.STOP, 'resultado', attempts=2)
    parado = await esperar(sessao, lambda v: not v['active'], 12, args.periodo) if resposta else None
    if parado is None:
        return dict(linha, observacao='parada sem confirmacao')
    linha['parada_ms'] = ms(t1)
    return linha


async def principal(args):
    perfil = (args.f, args.w, args.i, 0, args.t)
    if p.validate(1, *perfil) or args.i > 100 or args.t == 0:
        raise SystemExit('Perfil fora do ensaio de bancada (i <= 10 mA, t finita).')
    transport = BleakTransport(args.endereco, args.nome)
    sessao = Sessao(transport)
    await transport.connect()
    await sessao.request(p.LIMITS_QUERY, 'limites')
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    arquivo = saida / 'ble_direto.csv'
    novo = not arquivo.exists()
    try:
        with arquivo.open('a', newline='', encoding='utf-8') as destino:
            escritor = csv.DictWriter(destino, CAMPOS)
            if novo:
                escritor.writeheader()
            for n in range(1, args.ciclos + 1):
                linha = await ciclo(sessao, n, perfil, args)
                escritor.writerow(linha)
                destino.flush()
                print(f"{n:>3} {linha.get('resultado')}: aceitacao {linha.get('aceitacao_ms')} ms, "
                      f"inicio {linha.get('inicio_ms')} ms, parada {linha.get('parada_ms')} ms "
                      f"{linha.get('observacao') or ''}", flush=True)
                await asyncio.sleep(args.intervalo)
    finally:
        await sessao.request(p.STOP, 'resultado', attempts=2)  # termina sempre parada
        await transport.close()
    print(f'Gravado em {arquivo}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--ciclos', type=int, default=30)
    parser.add_argument('--saida', required=True, help='pasta do ensaio (CSV ble_direto.csv)')
    parser.add_argument('--endereco', help='MAC BLE; sem ele procura pelo nome')
    parser.add_argument('--nome', default='STIMGRASP')
    parser.add_argument('--f', type=int, default=20)
    parser.add_argument('--w', type=int, default=200)
    parser.add_argument('--i', type=int, default=50, help='0,1 mA (50 = 5 mA)')
    parser.add_argument('--t', type=int, default=5000, help='duracao em ms')
    parser.add_argument('--manter', type=float, default=1.0, help='segundos estimulando antes de parar')
    parser.add_argument('--intervalo', type=float, default=1.0, help='segundos entre ciclos')
    parser.add_argument('--periodo', type=float, default=1.0, help='periodo de consulta do estado (o da ponte)')
    args = parser.parse_args()
    guard = single_instance('stimgrasp-ble01')
    if guard is None:
        raise SystemExit('A ponte esta rodando: encerre-a antes de medir a linha de base (a placa aceita um enlace).')
    asyncio.run(principal(args))


if __name__ == '__main__':
    main()
