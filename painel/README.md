# Executar a plataforma e o gêmeo

Na raiz do repositório ou nesta pasta:

```powershell
docker compose up -d --build
docker compose logs -f gemeo
```

Aguarde `GEMEO PRONTO`. O Compose:
- gera as credenciais em volume próprio (`credenciais` termina com código 0);
- inicia Mosquitto, IoT Agent JSON, Orion, MongoDB, Cygnus, MySQL e Grafana;
- inicia o serviço do gêmeo;
- provisiona as tabelas, as cinco subscrições, o dispositivo `stimgrasp-ble01` e a entidade `DigitalTwin` (modo do controle automático).

A placa é ligada pela ponte BLE, que roda no computador (`../ponte/README.md`).

| Serviço | Porta no computador |
|---|---:|
| Orion | 1027 |
| MQTT | 1884 |
| Grafana | 3001 |
| IoT Agent JSON | 4042 |
| Cygnus notificações / gerenciamento | 5051 / 5081 |
| Página e API do gêmeo | 8082 |

MongoDB e MySQL ficam só na rede interna. O usuário MySQL `fes` é restrito ao banco `pel220_fes`. As senhas ficam no volume `pel220-fes_credenciais`. Para parar sem apagar dados: `docker compose stop`. Não usar `down -v`.

## Página do gêmeo

<http://localhost:8082/>, em estilo de monitor:
- estado, canal, tempo restante e falha no topo; conexão e bateria (ícone) no cabeçalho. O tempo restante é uma contagem regressiva da duração escolhida, iniciada quando a placa informa que está estimulando (estado RUNNING); uma parada ou um novo perfil reinicia a contagem;
- três traçados do perfil ajustado, cada um na cor do parâmetro que representa: par bifásico, trem de pulsos (janela de 250 ms) e envelope de duração e rampa;
- frequência, largura de fase, corrente (passo de 1 mA), duração e rampa, com controle deslizante e botões − / +; a onda muda antes de aplicar, e um perfil fora dos limites mostra o motivo;
- botões Aplicar e Parar e tabela de comandos, com a origem de cada um (operador ou automático, com a regra);
- interruptor **Controle automático** no cabeçalho e faixa com o alerta da regra A1.

API: `GET /estado`, `POST /notificacao` (subscrição do Orion), `POST /e-se`, `POST /aplicar`, `POST /parar`, `PUT /modo` (`{"automatico": true|false}`) e `PUT /limites` (`{"bateriaMin": 0.15}`, limiar da regra A1).

## Controle automático

Regra em `app/regras.py` (testes: `python -m unittest test_regras`, na pasta `app`). Com o automático ligado, o gêmeo envia `stopStimulation` sem operador quando a placa estimula (RUNNING com o canal ativo) com bateria igual ou abaixo do limiar, de 15% por padrão (A1). Desligado, o alerta aparece e nenhum comando sai. O modo e o limiar ficam na entidade `urn:ngsi-ld:DigitalTwin:StimGrasp-BLE-01` e são lidos na subida. Detalhes em `../docs/gemeo-digital.md`.

Cada aplicação:
1. cria um `StimulationProfile`;
2. envia `configureChannel` com identificador;
3. espera a resposta da ponte (até 12 s) e uma telemetria posterior (até 4 s);
4. para perfis com corrente, espera até 5 s pelo estado RUNNING com o canal ativo e registra `stimulating` e `timeToStimulation`;
5. registra um `StimulationEvent` com resultado `confirmado`, `limitado`, `divergente`, `rejeitado` ou `sem_confirmacao`.

Limites: corrente até 46,1 mA (`GEMEO_I_MAX=461`), largura de fase até 500 µs (`GEMEO_W_MAX`) e frequência até 50 Hz (`GEMEO_F_MAX`). A duração precisa ser finita. A ponte aplica os mesmos limites.

## Verificação

Depois de aplicar ao menos um perfil à placa:

```powershell
docker compose exec gemeo python gemeo.py verificar
```

Verifica:
- as cinco subscrições do gêmeo com HTTP 200;
- eventos da placa no MySQL nas últimas 24 h, inseridos pelo Cygnus;
- as quatro consultas do painel pelo Grafana, com os SQLs de `sql/` iguais aos targets de `grafana/dashboards/gemeo.json` (a quarta exige ao menos uma parada automática nas últimas 24 h).

Todos os comandos ficam em `execucao-gemeo/comandos.jsonl`.

## Painel Grafana

<http://localhost:3001/d/pel220-gemeo>, sem login. Edição local: `admin` / `pel220lab`.

| Pergunta | Para quem | SQL |
|---|---|---|
| A placa passou a informar o perfil solicitado? | Pesquisador e engenheiro de firmware | `sql/01-comandos.sql` |
| Como variaram f, w e i informados? | Pesquisador | `sql/02-parametros.sql` |
| Qual era o estado da placa e do enlace? | Responsável pela bancada | `sql/03-estado.sql` |
| O gêmeo interrompeu a estimulação automaticamente? Por quê? | Responsável pela bancada | `sql/04-automatico.sql` |

Somente o Cygnus insere linhas históricas, uma por atributo. Os SQLs recompõem snapshots por recepção. Manter os quatro arquivos iguais aos targets do dashboard.

Ponte BLE: ver `../ponte/README.md`.
