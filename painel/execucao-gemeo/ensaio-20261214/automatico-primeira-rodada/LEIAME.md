# Primeira rodada do ensaio automático (14/12/2026)

Rodada descartada da análise. Nos ciclos 2 a 10, o limiar foi elevado antes de passar o intervalo mínimo de 5 s entre ações do gêmeo (`AUTO_COOLDOWN_S`). As paradas automáticas saíram de 5,0 a 5,5 s uma da outra, e a detecção mediu essa espera (1,4 a 2,9 s), não a reação da regra. Só o ciclo 1 mediu a detecção real (482 ms).

A ferramenta `ensaio_gemeo.py` passou a esperar 5,5 s desde a última ação antes de aplicar o perfil. A rodada válida está em `../fiware_automatico.csv`.
