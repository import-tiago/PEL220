# Dispositivo e protocolo

## STIMGRASP

Estimulador elétrico funcional de oito canais para uso domiciliar, desenvolvido no Centro Universitário FEI (Barelli; Avelino; Castro, *Sensors*, v. 23, n. 1, art. 10, 2023, DOI 10.3390/s23010010). O firmware foi reescrito pelo autor deste trabalho (firmware: [import-tiago/STIMGRASP](https://github.com/import-tiago/STIMGRASP), pasta `firmware/`, commit `e012a16` (release 2.1.0, 27/11/2026), a última alteração da pasta; a versão gravada na placa não foi lida da própria placa [a conferir]). Neste projeto usa-se só o canal 1, ligado a uma carga resistiva de 1 kΩ. A saída foi conferida no osciloscópio de forma pontual, durante o desenvolvimento, sem medição registrada.

- Pulso bifásico: +i durante w, −i durante w, sem interfase, repetido na frequência f.
- Faixas do firmware: f de 1 a 136 Hz; w de 180 a 49 670 µs (passo 10 µs); r de 0 a 9 000 ms (passo 100 ms); t de 0 a 3 600 000 ms (0 = contínuo); corrente total limitada pela placa a 46,1 mA.
- Restrição de tempo: `2w + 6 950 µs` precisa caber no período `1/f`.
- Estados: IDLE, STARTING, RUNNING, STOPPING, FAULT. Falhas: emergência, UART, DAC, temporização e outras (código numérico).
- Bateria informada em porcentagem; a placa **não mede a corrente entregue**: informa a configuração aceita e se o canal está ativo.

## Enlace

Módulo BLE HM-10/BT05, serviço FFE0, característica FFE1. JSON terminado em LF, 9 600 baud no lado serial. A ponte escreve em blocos de 20 bytes a cada 25 ms.

| Mensagem | Resposta |
|---|---|
| `{"ch":1,"f":..,"w":..,"i":..,"r":..,"t":..}` (i em 0,1 mA, r e t em ms) | `{"result":"valid"}`, `{"result":"valid","limited":1,"i":..}` ou `{"result":"invalid"}` |
| `{"st":1}` | estado, falha, bateria e configuração de cada canal |
| `{"stop":1}` | `{"result":"valid"}` |
| `{"lim":1}` | limites do firmware |

A placa não devolve identificador de pedido; por isso a ponte mantém uma requisição pendente por vez.

## Ponte (`ponte/ponte.py`)

Telemetria a cada 1 s e após cada comando. Comandos MQTT do IoT Agent (`configureChannel`, `stopStimulation`, `queryStatus`) e respostas `cmdexe` como `id|resultado`. Validação idêntica à do firmware e limites de bancada (f ≤ 50 Hz, w ≤ 500 µs, i ≤ 46,1 mA, duração finita). Uma única instância por computador. Contrato completo em [../ponte/README.md](../ponte/README.md).

## Três níveis de evidência

1. Comando aceito: `valid` ou `limited` na resposta da placa.
2. Estado informado: a consulta seguinte traz f, w e i pedidos ("confirmado" no gêmeo).
3. Saída elétrica: o osciloscópio na carga mostra o sinal do perfil.

Os níveis 1 e 2 vêm da plataforma; o nível 3 vem da bancada.
