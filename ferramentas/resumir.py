"""Resume um ensaio: estatisticas por configuracao, taxas de sucesso, comparacao e grafico.

Le os CSV da pasta do ensaio (ble_direto.csv, fiware_manual.csv, fiware_automatico.csv; subpastas
nao sao lidas) e grava na mesma pasta:
  resumo.csv       n, mediana, p95, minimo e maximo de cada tempo, por configuracao
  sucesso.csv      tentativas, ciclos confirmados, amostras validas e taxa de sucesso
  comparacao.csv   diferenca absoluta e relativa das medianas, FIWARE manual menos BLE direto
  tabela.tex       linhas da tabela de resultados (ms inteiros, espaco fino como separador de milhar)
e grava o grafico em artigo/figuras/latencias.png (pontos de cada ciclo e mediana, em ms), usado
pelo artigo e pelos slides.

Definicoes:
  aceitacao  envio da configuracao ate o estado informar f, w e i pedidos
  inicio     envio da configuracao ate RUNNING com o canal ativo (depende da fase da consulta de 1 s)
  parada     envio da parada ate o estado informar o canal inativo (confirmacao logica, nao eletrica)
  deteccao   mudanca do limiar da regra A1 ate o envio da parada pelo gemeo
  total      deteccao + parada do MESMO ciclo: da regra passar a valer ate a parada confirmada
Mediana: statistics.median (media dos dois centrais quando n e par). p95: posto mais proximo.
Exemplo: python ferramentas\\resumir.py painel\\execucao-gemeo\\ensaio-20261214
"""
import argparse
import csv
import math
import random
import statistics
from pathlib import Path

NOMES = {'ble_direto': 'BLE direto', 'fiware_manual': 'FIWARE manual', 'fiware_automatico': 'FIWARE automático'}
METRICAS = {'aceitacao_ms': 'Aceitação', 'inicio_ms': 'Início', 'parada_ms': 'Confirmação da parada',
            'deteccao_ms': 'Detecção da regra', 'total_ms': 'Parada automática total'}
# Paleta categórica de referência (slots 1 a 3 validam todos os pares para daltonismo; skill dataviz).
CORES = {'ble_direto': '#257de0', 'fiware_manual': '#f47230', 'fiware_automatico': '#00b894'}


def p95(valores):
    ordenados = sorted(valores)
    k = max(0, math.ceil(0.95 * len(ordenados)) - 1)  # metodo do posto mais proximo
    return ordenados[k]


def ler(pasta):
    linhas = []
    for arquivo in sorted(Path(pasta).glob('*.csv')):
        if arquivo.name in ('resumo.csv', 'sucesso.csv', 'comparacao.csv'):
            continue
        with arquivo.open(encoding='utf-8') as origem:
            linhas += list(csv.DictReader(origem))
    for l in linhas:  # total por ciclo, nunca a soma das medianas
        if l.get('deteccao_ms') and l.get('parada_ms'):
            l['total_ms'] = str(int(l['deteccao_ms']) + int(l['parada_ms']))
    return linhas


def valido(l):
    """Ciclo usado nas latencias: confirmado e sem observacao de falha no procedimento."""
    return l.get('resultado') in ('confirmado', 'limitado') and not l.get('observacao')


def resumir(linhas):
    resumo = []
    for config in NOMES:
        grupo = [l for l in linhas if l['configuracao'] == config]
        for metrica in METRICAS:
            valores = [int(l[metrica]) for l in grupo if valido(l) and l.get(metrica)]
            if not valores:
                continue
            resumo.append({'configuracao': config, 'metrica': metrica, 'ciclos': len(grupo), 'n': len(valores),
                           'mediana_ms': round(statistics.median(valores)), 'p95_ms': p95(valores),
                           'min_ms': min(valores), 'max_ms': max(valores)})
    return resumo


def sucesso(linhas):
    tabela = []
    for config in NOMES:
        grupo = [l for l in linhas if l['configuracao'] == config]
        if not grupo:
            continue
        confirmados = sum(l.get('resultado') in ('confirmado', 'limitado') for l in grupo)
        tabela.append({'configuracao': config, 'tentativas': len(grupo), 'confirmados': confirmados,
                       'validos': sum(valido(l) for l in grupo), 'taxa': round(confirmados / len(grupo), 3),
                       'falhas': '; '.join(f"ciclo {l['ciclo']}: {l.get('resultado')}"
                                           + (f" ({l['observacao']})" if l.get('observacao') else '')
                                           for l in grupo if not valido(l))})
    return tabela


def comparacao(resumo):
    por = {(r['configuracao'], r['metrica']): r for r in resumo}
    saida = []
    for metrica in ('aceitacao_ms', 'parada_ms'):
        b, f = por.get(('ble_direto', metrica)), por.get(('fiware_manual', metrica))
        if b and f:
            d = f['mediana_ms'] - b['mediana_ms']
            saida.append({'metrica': metrica, 'ble_mediana_ms': b['mediana_ms'], 'fiware_mediana_ms': f['mediana_ms'],
                          'diferenca_ms': d, 'diferenca_rel': round(d / b['mediana_ms'], 3)})
    return saida


def num(x):
    return f'{x:,}'.replace(',', '\\,')


def tabela(resumo):
    linhas = []
    for r in resumo:
        linhas.append(f"{NOMES[r['configuracao']]} & {METRICAS[r['metrica']]} & {r['n']} & {num(r['mediana_ms'])} & "
                      f"{num(r['p95_ms'])} & {num(r['min_ms'])}--{num(r['max_ms'])} \\\\ \\hline")
    return '\n'.join(linhas) + '\n'


def grafico(linhas, destino):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'font.size': 9,
                         'axes.edgecolor': '#666666', 'axes.labelcolor': '#191919', 'xtick.color': '#191919',
                         'ytick.color': '#666666', 'axes.spines.top': False, 'axes.spines.right': False})
    paineis = [('aceitacao_ms', ['ble_direto', 'fiware_manual']),
               ('parada_ms', ['ble_direto', 'fiware_manual', 'fiware_automatico'])]
    # FIWARE manual e automatico: os dois usam o caminho FIWARE; a legenda da figura diz isso
    rotulos = {'ble_direto': 'BLE\ndireto', 'fiware_manual': 'FIWARE\nmanual', 'fiware_automatico': 'FIWARE\nautom.'}
    figura, eixos = plt.subplots(1, 2, figsize=(3.45, 2.4), sharey=True, gridspec_kw={'width_ratios': [2, 3]})
    aleatorio = random.Random(1)  # dispersao horizontal fixa, so para separar pontos iguais
    for eixo, (metrica, configs) in zip(eixos, paineis):
        for x, config in enumerate(configs):
            valores = [int(l[metrica]) for l in linhas
                       if l['configuracao'] == config and valido(l) and l.get(metrica)]
            if not valores:
                continue
            xs = [x + aleatorio.uniform(-.17, .17) for _ in valores]
            eixo.scatter(xs, valores, s=10, color=CORES[config], alpha=.8, linewidths=.6, edgecolors='white', zorder=3)
            eixo.hlines(statistics.median(valores), x - .32, x + .32, color='#191919', linewidth=1.3, zorder=4)
        eixo.set_title({'aceitacao_ms': 'Aceitação', 'parada_ms': 'Confirmação\nda parada'}[metrica], fontsize=9, color='#191919')
        eixo.set_xticks(range(len(configs)))
        eixo.set_xticklabels([rotulos[c] for c in configs], fontsize=6.5)
        eixo.set_xlim(-.6, len(configs) - .4)
        eixo.grid(axis='y', color='#e6e6e6', linewidth=.5)
        eixo.set_axisbelow(True)
        eixo.tick_params(length=0)
    eixos[0].set_ylabel('Tempo (ms)')
    eixos[0].set_ylim(0, 1000)
    figura.tight_layout(pad=.3, w_pad=.6)
    figura.savefig(destino, dpi=300)


def gravar(caminho, linhas):
    with caminho.open('w', newline='', encoding='utf-8') as destino:
        escritor = csv.DictWriter(destino, list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('pasta')
    pasta = Path(parser.parse_args().pasta)
    linhas = ler(pasta)
    if not linhas:
        raise SystemExit(f'Nenhum CSV em {pasta}')
    resumo, taxas, comp = resumir(linhas), sucesso(linhas), comparacao(resumir(linhas))
    gravar(pasta / 'resumo.csv', resumo)
    gravar(pasta / 'sucesso.csv', taxas)
    if comp:
        gravar(pasta / 'comparacao.csv', comp)
    (pasta / 'tabela.tex').write_text(tabela(resumo), encoding='utf-8')
    grafico(linhas, Path(__file__).resolve().parent.parent / 'artigo' / 'figuras' / 'latencias.png')
    for r in resumo:
        print(f"{NOMES[r['configuracao']]:<18} {METRICAS[r['metrica']]:<24} n={r['n']:>3} "
              f"mediana {r['mediana_ms']:>5} ms  p95 {r['p95_ms']:>5} ms  ({r['min_ms']}-{r['max_ms']})")
    for t in taxas:
        print(f"{NOMES[t['configuracao']]:<18} {t['confirmados']}/{t['tentativas']} confirmados "
              f"({t['taxa']:.1%}), {t['validos']} validos  {t['falhas']}")
    for c in comp:
        print(f"{c['metrica']:<14} FIWARE manual - BLE direto: {c['diferenca_ms']:+} ms ({c['diferenca_rel']:+.1%})")


if __name__ == '__main__':
    main()
