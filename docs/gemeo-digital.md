# Gêmeo digital (canvas)

| Bloco | Conteúdo |
|---|---|
| Pergunta de pesquisa | É possível integrar um estimulador elétrico funcional físico a um gêmeo digital baseado em FIWARE, com confirmação de estado e interrupção automática da estimulação, mantendo latências compatíveis com os prazos de bancada (RF4)? |
| Questão complementar | Qual é a latência adicional do caminho via FIWARE em relação ao comando direto por BLE? |
| Decisão apoiada | Aplicar, manter ou interromper um perfil de estimulação na bancada |
| Entidade física | STIMGRASP, canal 1, carga resistiva de 1 kΩ |
| Entidade virtual | estado-sombra da placa; modelo do pulso bifásico (período, carga por fase, ciclo útil, admissibilidade `2w + 6 950 µs ≤ 1/f`); perfil confirmado vigente |
| Dados | estado, falha, bateria, máscara de canal ativo e f, w, i aceitos, a cada 1 s; resposta de cada comando |
| Conexões | BLE → MQTT → IoT Agent → Orion, nos dois sentidos |
| Serviços | prévia do perfil, aplicação com identificador e confirmação, parada, regras automáticas, histórico e painel |
| Sincronização | telemetria de 1 s; regras avaliadas a cada 0,5 s e a cada notificação; dado com mais de 3 s não decide |
| Limitações | a onda é reconstruída dos parâmetros, não medida; sem enlace o gêmeo não comanda; a parada pela rede não substitui as proteções locais da placa |

## Níveis de confirmação

O sistema confirma o que o firmware informa, não a saída elétrica.

| Grandeza | Origem | Observada por |
|---|---|---|
| Parâmetros solicitados | operador ou ensaio | gêmeo (`StimulationProfile`) |
| Parâmetros aceitos e informados | firmware (`{"st":1}`: f, w, i alvo) | telemetria |
| Estado operacional | firmware (IDLE, STARTING, RUNNING, STOPPING, FAULT; máscara `on`) | telemetria |
| Forma de onda reconstruída | cálculo a partir de f, w, i | página do gêmeo |
| Forma de onda na carga | saída física | osciloscópio, verificação pontual feita pelo operador |
| Corrente entregue | saída física | não medida pelo sistema (`electricalMeasurement=not_measured`) |

"Parada confirmada" significa que a telemetria informou o canal inativo. É uma confirmação lógica. Os tempos de parada são latências de confirmação da parada, não instantes de interrupção elétrica.

Em FAULT, o firmware inibe a saída na hora (`trip_locked`), mas mantém a máscara `on` com o último valor até um novo perfil válido. Nesse estado, `channelActive` não indica saída; por isso a regra A1 só age em RUNNING.

## Rastreabilidade das regras

Código: `painel/app/regras.py`, função `avaliar`. Testes: `painel/app/test_regras.py`, 6 testes. Desde 15/12/2026, só uma regra interrompe a estimulação: a A1, de bateria. Ela era a A5 do conjunto anterior, de seis regras; as outras cinco foram removidas e a regra foi renomeada.

| Regra | Condição exata | Ação | Teste unitário | Ensaio em bancada | Resultado |
|---|---|---|---|---|---|
| A1 | RUNNING com canal ativo e bateria ≤ limiar (padrão 0,15) | parar | `test_a1_limiar_padrao_15`, `test_a1_limiar_elevado`, `test_a1_sem_bateria_informada`, `test_fault_nao_dispara` | 10 ciclos em 14/12/2026, com o limiar elevado para 1,0 (sem descarga real da bateria), na versão anterior da regra, então chamada A5 ("abaixo de") | 10/10 paradas confirmadas pela telemetria |

Os testes `test_normal_sem_alerta` e `test_parada_nao_estimulando_sem_alerta` cobrem os casos sem alerta.

Com o automático desligado, a regra é avaliada e o alerta aparece na página, mas nenhum comando sai. O modo e o limiar ficam na entidade `DigitalTwin` do Orion e são relidos na subida do serviço.

## Classificação

**Fluxo de dados (Kritzinger et al., 2018).** Três coisas são distintas:

- uma ação iniciada pelo operador;
- a transmissão automatizada dessa ação ao dispositivo;
- uma ação decidida pelo próprio sistema.

Em modo manual, o comando do operador é transmitido sem intervenção humana pela cadeia gêmeo → Orion → IoT Agent → MQTT → ponte → BLE. Mas a decisão é humana. O projeto adota um critério conservador: o sentido digital → físico conta como automático só quando a ação é originada pelo próprio sistema. Automação do fluxo de dados não é autonomia decisória. A autonomia é avaliada à parte, pela maturidade.

| Modo | Físico → digital | Digital → físico | Classe |
|---|---|---|---|
| Automático ligado | automático, 1 s | parada decidida pela regra A1, sem operador; configuração sempre pelo operador | gêmeo digital |
| Automático desligado | automático, 1 s | só por decisão do operador, com transmissão automatizada | sombra digital (critério conservador) |
| Painel Grafana | automático, via histórico | nenhum | sombra digital (somente leitura) |

**Definição (ISO/IEC 30173:2023, 3.1.1).** Evidências em [experimentos.md](experimentos.md):

| Exigência | Evidência |
|---|---|
| Representação digital de uma entidade-alvo | estado-sombra, modelo do pulso e perfil vigente do canal 1 |
| Conexões de dados | MQTT e NGSI-v2 nos dois sentidos; comandos confirmados pela telemetria |
| Convergência | f, w e i informados iguais aos pedidos em cada perfil confirmado (convergência lógica; a saída foi conferida no osciloscópio de forma pontual) |
| Taxa apropriada | telemetria de 1 s para decisões de bancada de segundos (perfis de 5 s) |

**Maturidade (Ristvej et al., 2026, níveis 0 a 6, Seção 3.1).** Os níveis são apresentados como fases sucessivas: cada nível traz perguntas a responder antes de passar ao seguinte. Por isso, aqui um nível só conta como atingido se os anteriores também forem.

| Nível (nome no artigo) | Classificação | Implementado e evidência | Limitações e o que falta |
|---|---|---|---|
| 2 Desenvolvimento e descritivo | atingido | captura, histórico e visualização: estado a cada 1 s, MySQL, Grafana, página | — |
| 3 Diagnóstico integrativo | parcial | monitoramento de condição e detecção de anomalia por limiar (regra A1, bateria) | não identifica causas; não observa a saída elétrica |
| 4 Preditivo e analítico | não demonstrado | a prévia calcula período, carga e admissibilidade a partir dos parâmetros: é cálculo determinístico, não previsão de estados futuros | nenhuma previsão validada contra o comportamento físico |
| 5 Otimização | não atingido | — | recomendação ou otimização de parâmetros |
| 6 Autônomo | não atingido (elemento isolado) | execução automática de uma ação (parada) por regra fixa | o nível pressupõe os anteriores, algoritmos de aprendizado e a escolha do cenário de ação |

## Perguntas que derrubam projetos

- **Como saber que o gêmeo errou?** O resultado de cada comando (`divergente`, `sem_confirmacao`) compara o pedido com o informado. A saída física só é conferida no osciloscópio pelo operador.
- **E se o gêmeo sair do ar?** A placa termina a estimulação pela duração finita, obrigatória na ponte e no gêmeo. O botão da placa continua disponível.
- **Quem pode mandar comandos?** Qualquer cliente que alcance a página e a API do gêmeo (8082), o Orion (1027) ou o MQTT (1884); a API de provisionamento do IoT Agent (4042) também está exposta. Não há autenticação. Detalhes em [modelo-ameacas.md](modelo-ameacas.md).
