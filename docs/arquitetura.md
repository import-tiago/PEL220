# Arquitetura

Gêmeo digital do canal 1 do estimulador elétrico funcional STIMGRASP sobre a plataforma FIWARE. Tudo o que circula é real: a placa física, o enlace BLE e a plataforma. A forma de onda da página é reconstruída dos parâmetros informados pela placa; a corrente na carga não é medida pela plataforma.

```text
 Físico                       Borda (PC)                    Plataforma (Docker Compose)                 Aplicação
 STIMGRASP ──BLE FFE1──► ponte.py ──MQTT──► Mosquitto ──► IoT Agent JSON ──► Orion ──► Cygnus ──► MySQL ──► Grafana
 (carga 1 kΩ)  JSON+LF        │  ◄──cmd/cmdexe──            ◄──comando──────  ▲  │
 botão local de emergência    │                                              │  ▼ notificação (keyValues)
                              └ limites de bancada               PATCH de comando  serviço gemeo ── página :8082
                                                                                   regra A1, DigitalTwin
```

## Domínios (ISO/IEC 30141)

| Domínio | Componentes |
|---|---|
| Entidade física | STIMGRASP, canal 1, carga resistiva de 1 kΩ; osciloscópio para conferência |
| Sensoriamento e atuação | firmware da placa: estado, falha, bateria, canal ativo, configuração aceita; geração do pulso bifásico |
| Acesso e borda | `ponte/ponte.py` no PC: BLE (bleak), fila de uma requisição, validação e limites, MQTT |
| Serviço de plataforma | Mosquitto, IoT Agent JSON, Orion (NGSI-v2), Cygnus, MySQL, MongoDB |
| Aplicação e usuário | serviço `gemeo` (página, API, regras, controle automático) e Grafana |

## Fluxos

| Sentido | Caminho | Quando | Confirmação |
|---|---|---|---|
| Físico → digital | placa → ponte → MQTT `/attrs` → IoT Agent → Orion → notificação → gêmeo; Orion → Cygnus → MySQL | a cada 1 s e após cada comando | `receivedAt` e idade do dado na página |
| Digital → físico, operador | página → `POST /aplicar` ou `/parar` → PATCH de comando no Orion → IoT Agent → MQTT `/cmd` → ponte → placa | clique | `cmdexe` da ponte e telemetria seguinte com f, w, i iguais (ou canal inativo) |
| Digital → físico, automático | regra A1 dispara → `stopStimulation` pelo mesmo caminho | sem pessoa, com o controle automático ligado | igual à parada manual; evento com `trigger=automatico` e `rule` |

## Requisitos

| Id | Requisito | Valor |
|---|---|---|
| RF1 | Mostrar estado, falha, bateria, canal ativo e f, w, i aceitos | telemetria a cada 1 s |
| RF2 | Mostrar a forma de onda do perfil antes de aplicar | par bifásico, trem e envelope |
| RF3 | Configurar e parar o canal pela plataforma, com identificador | um comando pendente por vez |
| RF4 | Confirmar cada comando pelo estado informado | resposta da ponte ≤ 12 s; telemetria ≤ 4 s; estimulação ≤ 5 s |
| RF5 | Parar a placa sem pessoa quando a bateria fica igual ou abaixo do limiar | regra A1 (limiar configurável, 15 % por padrão) |
| RF6 | Guardar o histórico e responder às perguntas do painel | 4 painéis, SQL versionado |
| RNF1 | Segurança elétrica de bancada | f ≤ 50 Hz, w ≤ 500 µs, i ≤ 46,1 mA, duração finita; emergência local |
| RNF2 | Reprodutibilidade | um comando (`docker compose up -d --build`); versões fixas |
| RNF3 | Honestidade do dado | dado parado é sinalizado (idade > 3 s ou > 5 s na página); sem medida não se mostra valor inventado |
| RNF4 | Persistência do modo | o modo automático sobrevive a reinícios (entidade DigitalTwin) |

## Versões

| Componente | Versão |
|---|---|
| Orion Context Broker | 4.1.0 |
| IoT Agent JSON | 3.7.0 (distroless) |
| Eclipse Mosquitto | 2.0.18 |
| Cygnus NGSI | 3.11.0 |
| MySQL | 8.0 |
| MongoDB | 6.0 |
| Grafana | 10.4.0 |
| Serviço do gêmeo | Python 3.12, PyMySQL 1.1.1 |
| Ponte | Python 3.11, bleak 0.22.3, paho-mqtt 2.1.0 |

Decisões e alternativas: [decisoes.md](decisoes.md). Dispositivo e protocolo: [dispositivos.md](dispositivos.md).
