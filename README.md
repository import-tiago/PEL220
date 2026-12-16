# Gêmeo digital do STIMGRASP

**PEL 220 — Internet das Coisas e Gêmeos Digitais** · Centro Universitário FEI · Tiago de Paula Silva

Gêmeo digital do canal 1 do STIMGRASP, um estimulador elétrico funcional, implementado sobre a plataforma IoT FIWARE. O gêmeo confirma cada comando pelo estado informado pela placa e interrompe automaticamente a estimulação quando a bateria atinge o limiar configurado (15 % por padrão).

| Pasta | O quê |
|---|---|
| `painel/` | plataforma FIWARE, Grafana e serviço do gêmeo (detalhes do Compose em [painel/README.md](painel/README.md)) |
| `ponte/` | ponte BLE–MQTT, executada no PC |
| `modelo-dados/` | modelo de dados NGSI-v2 |
| `ferramentas/` | ensaio de bancada e resumo dos resultados |
| `docs/` | arquitetura, decisões, gêmeo digital, experimentos e segurança |
| `artigo/` | artigo (fontes LaTeX e `artigo.pdf`) |
| `apresentacao/` | slides e vídeo de demonstração em bancada |

## Subir

Requisitos: Docker Desktop e Python 3.11.

```powershell
docker compose up -d --build
```

Depois, ligue a placa e inicie a ponte BLE, como em [ponte/README.md](ponte/README.md).

| Endereço | O quê |
|---|---|
| <http://localhost:8082> | página do gêmeo |
| <http://localhost:3001/d/pel220-gemeo> | painel do Grafana |
| <http://localhost:1027> | Orion |

Para parar sem apagar os dados: `docker compose stop`.
