# Experimentos

## Perguntas

1. Pergunta principal: o caminho FIWARE configura o estimulador, confirma o estado e interrompe a estimulação, de forma manual e automática, dentro dos prazos de bancada do RF4 (resposta da ponte em até 12 s, telemetria em até 4 s, estimulação em até 5 s)?
2. Questão complementar: qual é a latência adicional do caminho via FIWARE em relação aos mesmos comandos enviados direto por BLE?
3. Quanto tempo o gêmeo leva, ciclo a ciclo, entre a condição da regra passar a valer e a parada ser confirmada?

Os prazos do RF4 são prazos de projeto da bancada, definidos para o encerramento dos comandos no gêmeo. Não são requisitos clínicos nem vêm de norma.

## Configuração

- Placa STIMGRASP (canal 1) na carga de 1 kΩ, osciloscópio na saída. Nunca em pessoa.
- Placa alimentada por fonte de bancada, e não pela bateria. O firmware calcula a bateria informada pela tensão de alimentação, linear entre 3000 mV (0 %) e 4200 mV (100 %); nos ensaios, essa leitura reflete a tensão da fonte.
- Perfil: 20 Hz, 200 µs por fase, 5 mA, sem rampa, duração 5 s; parada 1 s depois do início observado.
- PC Windows 11 com Docker Desktop; plataforma nas versões de [arquitetura.md](arquitetura.md).
- Telemetria e consulta de estado a cada 1 s nos dois caminhos.

## Métricas

| Métrica | Início | Fim |
|---|---|---|
| Aceitação | envio do comando de configuração | estado informado com f, w e i pedidos |
| Início da estimulação | envio do comando de configuração | estado RUNNING com o canal ativo |
| Confirmação da parada | envio do comando de parada | canal informado como inativo (confirmação lógica; sem medida do instante elétrico) |
| Detecção (automático) | mudança do limiar da regra A1 | envio da parada pelo gêmeo |
| Parada automática total | mudança do limiar da regra A1 | canal informado como inativo; soma de detecção e confirmação **do mesmo ciclo** |

Estatísticas: n, mediana (`statistics.median`), p95 (posto mais próximo), mínimo e máximo. Taxa de sucesso: ciclos com resultado `confirmado` ou `limitado` sobre as tentativas. Um ciclo entra nas latências só se foi confirmado e não tem observação de falha de procedimento.

## Configurações comparadas

| Configuração | Como | n previsto |
|---|---|---|
| BLE direto (linha de base) | `ponte/medir_direto.py`, sem FIWARE | 30 |
| FIWARE, parada manual | `ferramentas/ensaio_gemeo.py manual` | 30 |
| FIWARE, parada automática | `ferramentas/ensaio_gemeo.py automatico` (regra A1 provocada pelo limiar) | 10 |

## Procedimento

```powershell
# 1. linha de base: ponte e app desligados
cd ponte
.venv\Scripts\python medir_direto.py --ciclos 30 --saida ..\painel\execucao-gemeo\ensaio-AAAAMMDD
# 2. caminho FIWARE: plataforma (docker compose up -d --build) e ponte BLE no ar, controle automático ligado
cd ..
python ferramentas\ensaio_gemeo.py manual --ciclos 30 --saida painel\execucao-gemeo\ensaio-AAAAMMDD
python ferramentas\ensaio_gemeo.py automatico --ciclos 10 --saida painel\execucao-gemeo\ensaio-AAAAMMDD
# 3. resumo, tabela do artigo e gráfico
python -m pip install -r ferramentas\requirements.txt   # matplotlib, usado só no gráfico
python ferramentas\resumir.py painel\execucao-gemeo\ensaio-AAAAMMDD
```

## Ameaças à validade

- Uma placa, um PC e uma sessão: os tempos valem para esta bancada.
- O período de 1 s da telemetria entra nos dois caminhos e domina o tempo até a estimulação.
- A detecção e a parada automática total comparam o relógio do PC (mudança do limiar) com o do contêiner (envio e confirmação). Em 14/12/2026, com a mesma pilha no ar, a diferença entre os dois relógios foi estimada pela virada de segundo do cabeçalho `Date` das respostas HTTP do gêmeo: entre −31 e +15 ms em 12 bordas. A confirmação da parada usa só o relógio do contêiner.
- A condição da A1 foi criada pela mudança do limiar, avaliada em até 0,5 s. Numa queda real de bateria, a condição só seria vista na telemetria seguinte, até 1 s depois.
- A regra A1 foi provocada pelo limiar, não por bateria realmente baixa. O ensaio foi feito com a versão anterior da regra, então chamada A5 e com o critério "abaixo de"; os registros de 14/12/2026 trazem `rule=A5`. Com limiar 1,0 e bateria abaixo de 100%, os critérios < e ≤ dão o mesmo resultado; a regra atual para com bateria igual ou abaixo de 15% e não foi reensaiada em bancada.

## Comparabilidade dos caminhos

| Aspecto | BLE direto | FIWARE |
|---|---|---|
| Relógio | PC (`time.monotonic`) | contêiner do gêmeo (`time.time`) |
| Consulta de estado | logo após o comando e a cada 1 s (`--periodo`) | a ponte consulta logo após o comando e a cada 1 s, sem alinhamento com o comando |
| Condição inicial | placa parada, mesmo perfil | idem |
| Critério de início | RUNNING com canal ativo | idem |
| Critério de parada | canal informado inativo | idem |
| Manutenção antes da parada | 1 s após o início observado | 1 s (manual); A1 provocada logo após o início (automático) |

A aceitação e a confirmação da parada usam os mesmos critérios nos dois caminhos e podem ser comparadas. O início não pode: a linha de base só consulta de novo 1 s após a aceitação, e no FIWARE a consulta periódica da ponte cai em fase aleatória. A diferença medida é a do caminho completo de comando e confirmação, não só o processamento do Orion e do IoT Agent. Cada caminho tem uma única sessão e não há teste estatístico.

## Resultados

Sessão de 14/12/2026, placa `STIMGRASP-34` na carga de 1 kΩ, bateria informada entre 98 % e 95 % (leitura da tensão da fonte de bancada; não consta dos CSV). Dados em [ensaio-20261214](../painel/execucao-gemeo/ensaio-20261214/) (`resumo.csv`, `sucesso.csv`, `comparacao.csv`); tabela e gráfico no artigo (`artigo/main.tex` e `artigo/figuras/latencias.png`).

| Caminho | Métrica | n | Mediana (ms) | p95 (ms) | Faixa (ms) |
|---|---|---|---|---|---|
| BLE direto | aceitação | 29 | 375 | 391 | 344–421 |
| BLE direto | início | 29 | 1547 | 1594 | 1531–1609 |
| BLE direto | confirmação da parada | 29 | 344 | 375 | 250–375 |
| FIWARE manual | aceitação | 30 | 408 | 451 | 391–456 |
| FIWARE manual | início | 30 | 901 | 1017 | 834–2158 |
| FIWARE manual | confirmação da parada | 30 | 420 | 547 | 266–558 |
| FIWARE automático | aceitação | 10 | 426 | 446 | 411–446 |
| FIWARE automático | início | 10 | 1062 | 2160 | 1028–2160 |
| FIWARE automático | detecção | 10 | 424 | 496 | 261–496 |
| FIWARE automático | confirmação da parada | 10 | 378 | 395 | 372–395 |
| FIWARE automático | parada automática total | 10 | 806 | 871 | 637–871 |

| Caminho | Tentativas | Confirmados | Válidos nas latências | Taxa |
|---|---|---|---|---|
| BLE direto | 30 | 29 | 29 | 96,7 % |
| FIWARE manual | 30 | 30 | 30 | 100 % |
| FIWARE automático | 10 | 10 | 10 | 100 % |

| Métrica | BLE direto | FIWARE manual | Diferença | Relativa |
|---|---|---|---|---|
| Aceitação (mediana) | 375 ms | 408 ms | +33 ms | +8,8 % |
| Confirmação da parada (mediana) | 344 ms | 420 ms | +76 ms | +22,1 % |

Valores gerados por `ferramentas/resumir.py` (`resumo.csv`, `sucesso.csv`, `comparacao.csv`, `tabela.tex` e o gráfico `artigo/figuras/latencias.png`). Os CSV brutos não foram alterados.

- No BLE direto, no ciclo 27 a placa recusou a configuração. O motivo não foi gravado; a ferramenta passou a gravá-lo. Esse ciclo fica fora das latências.
- Pergunta principal: todos os ciclos válidos ficaram muito abaixo dos prazos do RF4. O maior tempo observado foi 2158 ms, um início pelo FIWARE, contra 5 s de prazo.
- Questão complementar: o caminho FIWARE acrescentou 33 ms (+8,8 %) à mediana da aceitação e 76 ms (+22,1 %) à da confirmação da parada. A dispersão da parada também foi maior: p95 de 547 contra 375 ms.
- Q3: a parada automática total, calculada ciclo a ciclo, teve mediana de 806 ms (p95 871 ms, faixa 637–871 ms, n = 10). A versão anterior somava as medianas (424 + 378 ≈ 0,8 s); o resultado é próximo, mas o procedimento correto é o por ciclo.
- As taxas de sucesso descrevem esta sessão. Com 30 e 10 tentativas, não sustentam diferença de confiabilidade entre os caminhos.
- Uma primeira rodada automática foi descartada: o ensaio elevou o limiar antes do intervalo mínimo de 5 s entre ações do gêmeo, e a detecção mediu essa espera (paradas espaçadas de 5,0 a 5,5 s). Os dados estão preservados em `automatico-primeira-rodada/`, com a explicação em `LEIAME.md`.
