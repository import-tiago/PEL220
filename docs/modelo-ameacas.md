# Segurança e confiabilidade

## Fronteiras de confiança

1. Placa ↔ ponte: BLE sem pareamento autenticado (módulo HM-10).
2. Ponte ↔ plataforma: MQTT na porta 1884 do PC, sem usuário nem TLS.
3. Plataforma ↔ usuário: página e API do gêmeo (8082), Orion (1027), API de provisionamento do IoT Agent (4042), Cygnus (5051, 5081) e Grafana (3001), publicados em todas as interfaces do PC e sem autenticação de escrita, exceto a edição do Grafana.

## Entrada de comandos

| Caminho | Situação |
|---|---|
| Previsto pela aplicação | página ou API do gêmeo (8082) → Orion → IoT Agent → MQTT → ponte; o gêmeo gera o identificador, registra a origem e confirma pelo estado |
| Alternativo: Orion (1027) | atualização direta dos atributos de comando da entidade `Stimulator`; o comando chega à placa sem passar pelo gêmeo, sem registro de origem nem confirmação |
| Alternativo: MQTT (1884) | publicação direta no tópico de comandos do dispositivo; o broker aceita clientes anônimos (`allow_anonymous true`) |
| Restrição efetiva em todos os caminhos | a ponte valida cada comando com as faixas do firmware e os limites de bancada (f ≤ 50 Hz, w ≤ 500 µs, i ≤ 46,1 mA, duração finita), e o firmware valida de novo |

O gêmeo é a única entrada prevista, não a única possível. Sem autenticação, qualquer cliente que alcance essas portas pode comandar a placa dentro dos limites da ponte.

## STRIDE

| Ameaça | Exemplo no sistema | Defesa implementada | Verificação |
|---|---|---|---|
| Falsificação (S) | outro cliente publica telemetria em `/json/pel220fes/...` | nenhuma na rede | limitação declarada |
| Adulteração (T) | comando com corrente alta enviado ao Orion | validação e limites na ponte e no gêmeo (i ≤ 46,1 mA, w ≤ 500 µs, f ≤ 50 Hz, t finita) | testes da ponte (`test_ponte.py`) |
| Repúdio (R) | não saber quem parou a placa | rastreabilidade: cada comando do gêmeo tem identificador, origem (`manual`/`automatico`), regra e motivo, gravados no Orion, no MySQL e em `comandos.jsonl`; sem autenticação, identidade e integridade dos registros, isso não garante não repúdio, e comandos pelos caminhos alternativos não ficam registrados como eventos | painel 4 do Grafana; limitação declarada |
| Divulgação (I) | leitura do histórico | MySQL e MongoDB só na rede interna; usuário MySQL restrito ao banco | Compose |
| Negação de serviço (D) | broker ou PC fora do ar durante a estimulação | duração finita obrigatória; botão de emergência local | testes (`test_regras.py`) |
| Elevação de privilégio (E) | qualquer pessoa na rede comanda a placa | nenhuma | limitação declarada |

## Pontos únicos de falha

| Falha | Efeito | O que protege |
|---|---|---|
| PC ou ponte | sem telemetria e sem comando | a placa termina pela duração `t`; botão local |
| Mosquitto ou IoT Agent | idem, do lado da plataforma | idem; comando fica `sem_confirmacao`, nunca tratado como parada |
| Orion | sem estado no gêmeo e sem comando | idem |
| Serviço do gêmeo | sem regras automáticas | idem; ao voltar, o modo é relido do Orion |
| BLE | `linkState` desconectado | idem |

## Camadas de proteção

| Camada | Onde | O que faz | Depende da rede? |
|---|---|---|---|
| Proteções locais do firmware | placa | validação de faixas, duração `t`, inibição imediata em falha (`trip_locked`) | não |
| Parada de emergência | placa | byte NUL (inibe sem rampa) e botão S1 | não |
| Limites de bancada | ponte | recusa perfis acima de f, w, i ou sem duração finita | só a ponte |
| Controle supervisório | gêmeo | confirmação de cada comando pelo estado; alertas | sim |
| Interrupção automática remota | gêmeo | regra A1 envia `stopStimulation` | sim |

A interrupção remota é uma camada adicional e não substitui as proteções locais. A validação ficou restrita ao laboratório, com carga resistiva de 1 kΩ e sem participação de pacientes. Ela não constitui evidência de segurança ou eficácia clínica.
