# Decisões de arquitetura

| Decisão | Escolha | Alternativa | Por quê | Custo |
|---|---|---|---|---|
| Enlace com a placa | BLE do módulo HM-10 já existente na placa, com ponte no PC | ESP32 como gateway Wi-Fi ao lado da placa | não altera o hardware nem o firmware de comunicação; usa o mesmo enlace do app | o PC é ponto único de falha; Docker no Windows não acessa BLE, por isso a ponte roda fora do Compose |
| Protocolo até a plataforma | MQTT com IoT Agent JSON | HTTP direto ao Orion | mensagens pequenas; o broker desacopla a ponte da plataforma; comandos com `cmd`/`cmdexe` prontos no IoT Agent | mais dois serviços (Mosquitto e IoT Agent) no caminho de cada comando; se o broker cai, a plataforma perde a placa |
| Modelo de contexto | Orion NGSI-v2 | NGSI-LD (Orion-LD) | é a versão usada nas aulas e suportada pelo IoT Agent JSON e pelo Cygnus da disciplina | identificadores no estilo `urn:ngsi-ld` sem a semântica do LD |
| Confirmação de comando | pelo estado informado na telemetria seguinte | aceitar o HTTP 204 do Orion ou o `cmdexe` | o 204 só diz que o Orion encaminhou; a placa não devolve o identificador do pedido | um pedido pendente por vez; até 1 s a mais por esperar a telemetria |
| Gêmeo | serviço web no Compose (Python, página sem build) | cena 3D (Godot), como na Aula 10 | o objeto é um sinal elétrico: a forma de onda em osciloscópio é a representação útil | sem visualização 3D da bancada |
| Ação automática | regra que só **para** a placa (A1) | regras que também configuram ou religam | parar é a ação segura; configurar sem pessoa não tem justificativa clínica nem de bancada | o gêmeo não otimiza nem retoma sozinho |
| Emergência | local: botão da placa | parada pela rede | a rede pode falhar exatamente quando a parada é necessária | a parada pela rede é uma camada a mais, nunca a única |
| Modo automático | persistido no Orion (entidade DigitalTwin) | variável em memória | um reinício do serviço não deve ligar nem desligar o automático sem pedido | uma entidade e uma subscrição a mais |
| Histórico | Cygnus → MySQL, um registro por atributo | QuantumLeap/CrateDB | é a cadeia das aulas; o Grafana lê MySQL nativamente | SQL com pivô por atributo |
