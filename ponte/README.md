# Ponte IoT da STIMGRASP

**Estado:** testada com a placa `STIMGRASP-34`; perfis e paradas aplicados pelo gêmeo foram confirmados pelo estado informado. A forma de onda na carga foi conferida no osciloscópio de forma pontual, sem medição registrada. Resultados em [docs/experimentos.md](../docs/experimentos.md).

A ponte é a única dona da conexão com a placa. Não a execute junto com o app STIMGRASP, porque o módulo BLE aceita uma conexão por vez.

## Arquivos

| Arquivo | Papel |
|---|---|
| `protocolo.py` | Limites, validação e codificação do protocolo JSON. Mesmas regras de `FesLimits`/`validateChannelFields` do app e do README do firmware. |
| `ponte.py` | Enlace BLE (bleak, característica FFE1, blocos de 20 B a cada 25 ms). Fila com uma requisição pendente e ponte com o MQTT do IoT Agent. |
| `test_ponte.py` | 11 testes sem hardware, com um transporte falso que responde no formato do firmware: `python -m unittest -v`. |
| `medir_direto.py` | Linha de base do ensaio: os mesmos comandos direto por BLE, sem FIWARE (ver `../docs/experimentos.md`). Exige a ponte parada. |

## Contrato MQTT (`pel220fes`, dispositivo `stimgrasp-ble01`)

**Telemetria `/json/pel220fes/<id>/attrs`:**
- frequência: a cada 1 s e logo após cada comando;
- campos: `st`, `fc`, `b`, `a`, `f`, `w`, `i` (mA), `rx` (instante de recepção no PC) e `ln`;
- `ln` vale `connected`, `no_response` ou `disconnected`.

**Comandos (`/pel220fes/<id>/cmd`) e respostas (`.../cmdexe`):**

| Comando | Valor | Tradução para a placa | `cmdexe` |
|---|---|---|---|
| `configureChannel` | `id\|f\|w\|i\|r\|t` (i em 0,1 mA) | `{"ch":1,"f":..,"w":..,"i":..,"r":..,"t":..}` e, em seguida, `{"st":1}` | `id\|valid`, `id\|limited\|461`, `id\|invalid`, `id\|rejected\|motivo` ou `id\|timeout` |
| `stopStimulation` | `id` | `{"stop":1}` | `id\|valid` ou `id\|timeout` |
| `queryStatus` | `id` | `{"st":1}` | `id\|<estado>` ou `id\|timeout` |

**Proteções da ponte:**
- validação idêntica à do firmware;
- limites de uso: `--i-max` (padrão 461 = 46,1 mA, o máximo da placa), `--w-max` (padrão 500 µs) e `--f-max` (padrão 50 Hz);
- duração finita obrigatória quando `i > 0`, salvo `--permitir-continuo`;
- sem rota de emergência pela rede.

A placa não devolve o identificador do pedido, por isso a ponte mantém um pedido pendente por vez. A resposta da placa não traz `r` nem `t`; o gêmeo os registra a partir do perfil solicitado.

## Executar com a placa física (Windows)

Com a plataforma ativa (`docker compose up -d` na pasta do projeto), a placa ligada e o app STIMGRASP desconectado:

```powershell
cd ponte
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python ponte.py --ble --mqtt localhost:1884
```

Use `--endereco <MAC>` para escolher a placa. Sem ele, a ponte procura pelo prefixo `STIMGRASP`. Só pode haver uma ponte por computador: uma segunda instância recusa iniciar.

Primeiro ensaio sugerido: somente leitura, acompanhando o estado na página sem clicar em Aplicar. Depois disso, aplicar perfis com a saída na carga de 1 kΩ e comparar com o osciloscópio.

## Três níveis de evidência

1. **Comando aceito:** `valid` ou `limited` na resposta da placa.
2. **Estado informado:** a consulta seguinte informa f, w e i iguais aos solicitados. Esse é o "confirmado" do gêmeo.
3. **Saída elétrica medida:** o osciloscópio na carga registra período, largura e amplitude.

Os dois primeiros não demonstram o terceiro. Perda de BLE ou de rede aparece como `sem_confirmacao` e nunca é interpretada como parada.
