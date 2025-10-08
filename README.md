# 📈 Crypto Forecast Dashboard

Previsão de preços de criptomoedas com ingestão contínua, re‑treino automático e visualização interativa.  
Este projeto utiliza FastAPI, Streamlit, MLflow e PostgreSQL em containers Docker para entregar um sistema de previsão escalável e monitorável.

---

## 🚀 Tecnologias

- **FastAPI** — API para ingestão de dados e previsões
- **Streamlit** — Dashboard interativo para visualização de candles e estatísticas
- **MLflow** — Gerenciamento de modelos e experimentos
- **PostgreSQL** — Banco de dados relacional
- **Docker Compose** — Orquestração dos serviços

---
🐳 Deploy com Docker
1. Build e subida dos containers

---
🔁 Automação
Ingestão contínua
Roda a cada 15 minutos para buscar novos candles:
scheduler.add_job(ingest, 'interval', minutes=15)

---
Re‑treino automático
Executado diariamente às 03h:
scheduler.add_job(retrain, 'cron', hour=3)

---
📊 Dashboard
O dashboard permite:
Selecionar o ativo (ex: BTCUSDT, ADAUSDT)
Visualizar candles (open/close)
Ver estatísticas descritivas
Acompanhar os últimos candles

---
🧠 MLflow
Armazena modelos, métricas e artefatos
Interface web para comparar experimentos
Backend: SQLite (padrão) ou Postgres (opcional)

---

📌 Requisitos
Docker + Docker Compose
Python 3.10 (para desenvolvimento local)
Conta na Binance (se usar API real)

---
📚 Extensões futuras
Previsões no dashboard
Alertas de compra/venda
Backtests e métricas de erro
Integração com bots de trading

---
👨‍💻 Autor
Guilherme Jeronimo — Desenvolvedor e analista de dados apaixonado por cripto e automação.
