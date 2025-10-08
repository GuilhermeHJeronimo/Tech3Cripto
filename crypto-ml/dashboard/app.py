import os
import streamlit as st
import pandas as pd
import psycopg2
from sqlalchemy import create_engine

# =============================
# CONFIGURAÇÃO DO BANCO DE DADOS
# =============================

# Tenta carregar do Streamlit secrets, mas só se existir o arquivo
PG_DSN = None
try:
    # Só tenta se o Streamlit encontrar secrets carregados
    if hasattr(st, "secrets") and "PG_DSN" in st.secrets:
        PG_DSN = st.secrets["PG_DSN"]
except Exception:
    # Ignora erro se o secrets.toml não existir
    pass

# Fallback para variável de ambiente (Docker ou local)
if not PG_DSN:
    PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@db:5432/crypto")

# Cria o engine SQLAlchemy
engine = create_engine(PG_DSN)
conn = psycopg2.connect(PG_DSN)

# =============================
# CONFIGURAÇÃO DO DASHBOARD
# =============================

st.set_page_config(page_title="Crypto Forecast Dashboard", layout="wide")
st.title("📈 Crypto Forecast Dashboard")

# =============================
# CONSULTA DE ATIVOS
# =============================

assets = pd.read_sql("SELECT symbol FROM dim_asset ORDER BY symbol", engine)
selected_asset = st.selectbox("Ativo", assets["symbol"].tolist())

# =============================
# CONSULTA DE CANDLES
# =============================

query = f"""
    SELECT ts_utc AS timestamp, open, high, low, close, volume
    FROM fact_candles c
    JOIN dim_asset a ON a.asset_id = c.asset_id
    WHERE a.symbol = '{selected_asset}'
    ORDER BY ts_utc
"""
df = pd.read_sql(query, engine)

# =============================
# VISUALIZAÇÃO
# =============================

st.subheader(f"Candles de {selected_asset}")
st.line_chart(df.set_index("timestamp")[["open", "close"]])

st.subheader("📊 Estatísticas")
st.write(df.describe())

st.subheader("🕒 Últimos candles")
st.dataframe(df.tail(20), use_container_width=True)
