# Modelo NGSI-v2 — gêmeo do canal 1

Tenant e banco: `pel220_fes`. Service path: `/`. Projeto Compose: `pel220-fes`. Grupo do IoT Agent: chave `pel220fes` (`iota-grupo.json`); dispositivos em `iota-dispositivos.json`.

| Dispositivo | Entidade | `dataSource` |
|---|---|---|
| `stimgrasp-ble01` | `urn:ngsi-ld:Stimulator:StimGrasp-BLE-01` | `physical_ble` |

| Tipo | Identificador e papel | Relações |
|---|---|---|
| Stimulator | Estado informado pela placa através da ponte | — |
| StimulationProfile | `urn:ngsi-ld:StimulationProfile:Gemeo-<instante>-<n>`; perfil solicitado e grandezas calculadas | `refStimulator` |
| StimulationEvent | `urn:ngsi-ld:StimulationEvent:Gemeo-<instante>-<n>`; resultado do comando | `refStimulator`, `refStimulationProfile` |
| DigitalTwin | `urn:ngsi-ld:DigitalTwin:StimGrasp-BLE-01`; modo do controle automático e última ação | `refStimulator` |

Um JSON de exemplo por tipo: `Stimulator.json`, `StimulationProfile.json`, `StimulationEvent.json` e `DigitalTwin.json`. Em 30/11/2026 os três primeiros foram enviados por POST (HTTP 201) e lidos por GET (HTTP 200) no tenant separado `pel220_fes_exemplos`. Em 14/12/2026 o `DigitalTwin.json` foi criado por POST (HTTP 201) e os outros três foram reenviados com `options=upsert` (HTTP 204). A leitura por GET devolveu HTTP 200 para os quatro, com todos os atributos do JSON. O tenant de exemplos não tem registro no IoT Agent, então nenhum comando chega à placa.

**Smart Data Models.** Os tipos foram definidos para este projeto. O `Stimulator` tem atributos equivalentes aos do tipo [`Device`](https://github.com/smart-data-models/dataModel.Device/blob/master/Device/doc/spec.md) (`batteryLevel` de 0,0 a 1,0, `deviceState`, `dateLastValueReported`), mas os nomes não foram alinhados. Os demais tipos não têm correspondente direto no repositório `dataModel.Device` (consulta em 14/12/2026).

## Entidades e relacionamentos

```mermaid
erDiagram
    Stimulator ||--o{ StimulationProfile : "refStimulator"
    Stimulator ||--o{ StimulationEvent : "refStimulator"
    Stimulator ||--|| DigitalTwin : "refStimulator"
    StimulationProfile ||--o| StimulationEvent : "refStimulationProfile"
    Stimulator {
        Text id "urn:ngsi-ld:Stimulator:StimGrasp-BLE-01"
        Text reportedState "firmware"
        Number faultCode "firmware"
        Number batteryFraction "C62, firmware"
        Boolean channelActive "mascara on"
        Number reportedFrequency "HTZ, aceito"
        Number reportedPulseWidth "B98, aceito"
        Number reportedCurrent "4K, alvo, nao medido"
        Number receivedAt "SEC, ponte"
    }
    StimulationProfile {
        Text id "Gemeo-instante-n"
        Number requestedFrequency "HTZ"
        Number requestedPulseWidth "B98"
        Number requestedCurrent "4K"
        Number requestedDuration "C26"
        Text profileStatus "resultado"
    }
    StimulationEvent {
        Text id "Gemeo-instante-n"
        Text eventType "configureChannel ou stopStimulation"
        Text outcome "confirmado etc."
        Number latency "C26"
        Text trigger "manual ou automatico"
        Text rule "A1"
    }
    DigitalTwin {
        Text id "urn:ngsi-ld:DigitalTwin:StimGrasp-BLE-01"
        Boolean automaticControl "modo"
        Number batteryThreshold "C62"
        Text lastRule "ultima acao"
    }
```

Um evento de `stopStimulation` não tem perfil (`refStimulationProfile` ausente). Os relacionamentos são atributos `Relationship` do NGSI-v2; o Orion não verifica a integridade referencial.

## Stimulator (origem: ponte via MQTT)

| Atributo | Tipo | Unidade | Origem |
|---|---|---|---|
| `reportedState` (IDLE, STARTING, RUNNING, STOPPING, FAULT) | Text | — | Informado pelo firmware |
| `faultCode` | Number | — | Informado pelo firmware |
| `batteryFraction` | Number | C62 | Medida pela placa (percentual filtrado) |
| `channelActive` | Boolean | — | Informado: bit 1 da máscara `on` do firmware. Em FAULT a máscara mantém o último valor até o rearme e não indica saída |
| `reportedFrequency` | Number | HTZ | Informado pelo firmware: último valor aceito |
| `reportedPulseWidth` | Number | B98 (µs) | Informado pelo firmware |
| `reportedCurrent` | Number | 4K (mA) | Informado: corrente alvo, não medida |
| `receivedAt` | Number | SEC | Recepção na ponte |
| `linkState` | Text | — | Calculado pela ponte |
| `channel`, `dataSource`, `electricalMeasurement=not_measured` | — | — | Estático |
| `configureChannel`, `stopStimulation`, `queryStatus` | command | — | Comando |

## StimulationProfile (origem: gêmeo)

| Atributo | Unidade | Origem |
|---|---|---|
| `requestedFrequency`, `requestedPulseWidth`, `requestedCurrent` | HTZ, B98, 4K | Comando |
| `rampTime`, `requestedDuration` | C26 (ms) | Comando |
| `period`, `dutyCycle`, `slotTime` (`2w + 6950`) | C26, C62, B98 | Calculado |
| `chargePerPhase` | µC (`unitText`) | Calculado |
| `admissible`, `profileStatus`, `commandId`, `channel`, `dataSource` | — | Calculado ou estático |
| `requestedAt` | SEC | Gêmeo |

## StimulationEvent (origem: gêmeo)

| Atributo | Unidade |
|---|---|
| `requestId`, `eventType`, `bridgeResult`, `outcome` | — |
| `eventTime` | SEC |
| `latency` | C26 (até a aceitação) |
| `stimulating` | — (canal entrou em estimulação: estado RUNNING com canal ativo) |
| `timeToStimulation` | C26 (do envio até a estimulação) |
| f, w e i solicitados e informados | HTZ, B98, 4K |
| `reportedState` | — |
| `trigger` (`manual` ou `automatico`), `rule` (A1), `ruleReason` | — |

`outcome`: `confirmado`, `limitado`, `divergente`, `rejeitado` ou `sem_confirmacao`.

## DigitalTwin (origem: gêmeo)

| Atributo | Unidade | Papel |
|---|---|---|
| `automaticControl` | — | Ligado: o gêmeo envia `stopStimulation` sem operador quando uma regra de parada dispara. Desligado: só alerta. |
| `batteryThreshold` | C62 | Limiar da regra A1 (padrão 0,15) |
| `lastRule`, `lastReason` | — | Última regra que fez o gêmeo agir |
| `lastActionAt` | SEC | Instante da última ação automática |

O gêmeo lê `automaticControl` e `batteryThreshold` ao subir: um reinício não muda o modo.

Regra (`../painel/app/regras.py`). Matriz de rastreabilidade em [../docs/gemeo-digital.md](../docs/gemeo-digital.md).

| Regra | Condição | Ação |
|---|---|---|
| A1 | RUNNING com o canal ativo e bateria igual ou abaixo do limiar (padrão 0,15) | parar |

## Ciclo de vida

| Tipo | Cria | Atualiza | Apaga |
|---|---|---|---|
| Stimulator | Gêmeo, no provisionamento | Ponte via IoT Agent; IoT Agent nos atributos de comando | Ninguém |
| StimulationProfile | Gêmeo, a cada aplicação | Gêmeo, no resultado | Ninguém |
| StimulationEvent | Gêmeo, ao concluir o comando | — | Ninguém |
| DigitalTwin | Gêmeo, no provisionamento | Gêmeo: modo, limiar e última ação | Ninguém |

Consultas usadas: `q=refStimulator==<id>` (perfis de uma placa) e `q=outcome==divergente` (eventos a revisar).

## Subscrições (`../painel/subscriptions/`)

- quatro `normalized`, sem throttling, para o Cygnus: Stimulator (disparada por `receivedAt` e `linkState`), StimulationProfile, StimulationEvent e DigitalTwin;
- uma `keyValues` para o serviço do gêmeo, com os atributos de estado e de comando.

Não há SQL de inserção: o histórico vem só do caminho MQTT → Orion → Cygnus.
