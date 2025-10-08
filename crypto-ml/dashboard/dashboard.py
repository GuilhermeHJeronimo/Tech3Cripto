import os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import create_engine, text
import mlflow
import mlflow.sklearn

# =========================
# Configurações
# =========================
PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@localhost:5433/crypto")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
ASSETS = os.getenv("ASSETS", "BTCUSDT,ETHUSDT").split(",")
HORIZONS = os.getenv("HORIZONS", "1h,4h,1d").split(",")

engine = create_engine(PG_DSN)
mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

st.set_page_config(page_title="Crypto ML Dashboard", layout="wide")


# =========================
# Funções auxiliares
# =========================
def load_candles(symbol: str, limit: int = 200) -> pd.DataFrame:
    query = """
        SELECT ts_utc, open, high, low, close, volume
        FROM fact_candles fc
        JOIN dim_asset da ON fc.asset_id = da.asset_id
        WHERE da.symbol = :symbol
        ORDER BY ts_utc DESC
        LIMIT :limit
    """
    df = pd.read_sql(text(query), engine, params={"symbol": symbol, "limit": limit})
    return df.sort_values("ts_utc")


def load_best_run(symbol: str, horizon: str):
    """Carrega o melhor run (menor RMSE) do MLflow"""
    client = mlflow.tracking.MlflowClient()
    exp_name = f"crypto-{symbol}-{horizon}"
    experiment = client.get_experiment_by_name(exp_name)
    if not experiment:
        return None, {}, {}
    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        order_by=["metrics.rmse ASC"],
        max_results=1,
    )
    if not runs:
        return None, {}, {}
    run = runs[0]
    run_id = run.info.run_id
    model_uri = f"runs:/{run_id}/model"
    try:
        model = mlflow.sklearn.load_model(model_uri)
    except Exception:
        return None, {}, {}
    metrics = run.data.metrics
    params = run.data.params
    return model, metrics, params


def load_metrics_history(symbol: str, horizon: str, max_results: int = 50) -> pd.DataFrame:
    client = mlflow.tracking.MlflowClient()
    exp_name = f"crypto-{symbol}-{horizon}"
    experiment = client.get_experiment_by_name(exp_name)
    if not experiment:
        return pd.DataFrame()
    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        order_by=["start_time DESC"],
        max_results=max_results,
    )
    if not runs:
        return pd.DataFrame()
    data = []
    for run in runs:
        metrics = run.data.metrics or {}
        data.append({
            "run_id": run.info.run_id,
            "start_time": pd.to_datetime(run.info.start_time, unit="ms"),
            "rmse": metrics.get("rmse"),
            "mae": metrics.get("mae"),
            "r2": metrics.get("r2"),
        })
    df = pd.DataFrame(data)
    return df.sort_values("start_time")


def make_prediction(model, symbol: str):
    df = load_candles(symbol, limit=1)
    if df.empty or model is None:
        return None
    X = df[["open", "high", "low", "volume"]].values
    try:
        pred = model.predict(X)[0]
        return float(pred)
    except Exception:
        return None


def run_backtest(model, df, lookback: int = 50):
    """Backtest simples: previsões vs. valores reais nos últimos N candles"""
    if df.empty or model is None:
        return pd.DataFrame()

    X = df[["open", "high", "low", "volume"]].values
    y = df["close"].values

    preds, reals, times = [], [], []

    for i in range(-lookback, -1):
        try:
            pred = model.predict(X[i].reshape(1, -1))[0]
            preds.append(pred)
            reals.append(y[i+1])  # próximo candle real
            times.append(df["ts_utc"].iloc[i+1])
        except Exception:
            continue

    return pd.DataFrame({"ts_utc": times, "real": reals, "pred": preds})


# =========================
# Layout Streamlit
# =========================
st.title("📊 Crypto Forecast Dashboard")

col1, col2, col3 = st.columns([2, 2, 1])
with col1:
    symbol = st.selectbox("Escolha o ativo", ASSETS, index=0)
with col2:
    horizon = st.selectbox("Escolha o horizonte", HORIZONS, index=0)
with col3:
    limit = st.number_input("Qtd candles", min_value=50, max_value=1000, value=200, step=50)

# Carregar candles
df = load_candles(symbol, limit=int(limit))

if df.empty:
    st.warning("Nenhum dado encontrado no banco para este ativo.")
else:
    # Carregar melhor modelo e métricas
    model, metrics, params = load_best_run(symbol, horizon)

    # Plotar gráfico de candles
    fig = go.Figure(data=[go.Candlestick(
        x=df["ts_utc"],
        open=df["open"],
        high=df["high"],
        low=df["low"],
        close=df["close"],
        name="Candles"
    )])
    fig.update_layout(xaxis_rangeslider_visible=False)

    # Previsão do próximo candle
    prediction = make_prediction(model, symbol)
    if prediction is not None:
        last_time = df["ts_utc"].max()
        fig.add_trace(go.Scatter(
            x=[last_time],
            y=[prediction],
            mode="markers+text",
            text=["Previsão"],
            textposition="top center",
            marker=dict(color="red", size=12),
            name="Previsão"
        ))
        st.success(f"📈 Previsão para o próximo {horizon}: {prediction:.2f}")
    else:
        st.info("Modelo não encontrado ou indisponível para gerar previsão.")

    st.plotly_chart(fig, use_container_width=True)

    #Sazonalidade
    st.subheader("⏳ Sazonalidade")
    df["hour"] = df["ts_utc"].dt.hour
    df["dayofweek"] = df["ts_utc"].dt.dayofweek

    # Média por hora
    hourly = df.groupby("hour")["close"].mean()
    fig_hour = go.Figure([go.Bar(x=hourly.index, y=hourly.values)])
    fig_hour.update_layout(title="Média do preço por hora do dia")
    st.plotly_chart(fig_hour, use_container_width=True)

    # Média por dia da semana
    dow = df.groupby("dayofweek")["close"].mean()
    fig_dow = go.Figure([go.Bar(x=["Seg","Ter","Qua","Qui","Sex","Sab","Dom"], y=dow.values)])
    fig_dow.update_layout(title="Média do preço por dia da semana")
    st.plotly_chart(fig_dow, use_container_width=True)

    #Estatísticas descritivas
    st.subheader("📊 Estatísticas descritivas")
    desc = df[["open", "high", "low", "close", "volume"]].describe().T
    st.dataframe(desc[["mean", "std", "min", "25%", "50%", "75%", "max"]])

    #Correlação entre variáveis
    st.subheader("🔗 Correlação entre variáveis")
    corr = df[["open", "high", "low", "close", "volume"]].corr()
    fig_corr = go.Figure(data=go.Heatmap(
        z=corr.values,
        x=corr.columns,
        y=corr.columns,
        colorscale="RdBu",
        zmin=-1, zmax=1
))
    st.plotly_chart(fig_corr, use_container_width=True)

    # Métricas atuais
    st.subheader("📊 Métricas do modelo escolhido")
    m1, m2, m3 = st.columns(3)
    m1.metric("RMSE", f"{(metrics.get('rmse') or 0):.4f}")
    m2.metric("MAE", f"{(metrics.get('mae') or 0):.4f}")
    m3.metric("R²", f"{(metrics.get('r2') or 0):.4f}")

    if params:
        st.caption(f"Modelo escolhido: {params.get('model_type', 'Desconhecido')}")

    # Histórico de métricas
    st.subheader("📈 Evolução das métricas do modelo")
    metrics_df = load_metrics_history(symbol, horizon, max_results=50)

    if not metrics_df.empty:
        fig_metrics = go.Figure()
        if metrics_df["rmse"].notna().any():
            fig_metrics.add_trace(go.Scatter(
                x=metrics_df["start_time"],
                y=metrics_df["rmse"],
                mode="lines+markers",
                name="RMSE",
                line=dict(color="orange")
            ))
        if metrics_df["mae"].notna().any():
            fig_metrics.add_trace(go.Scatter(
                x=metrics_df["start_time"],
                y=metrics_df["mae"],
                mode="lines+markers",
                name="MAE",
                line=dict(color="blue")
            ))
        fig_metrics.update_layout(
            xaxis_title="Treinos (tempo)",
            yaxis_title="Valor da métrica",
            legend_title="Métricas"
        )
        st.plotly_chart(fig_metrics, use_container_width=True)
    else:
        st.info("Nenhum histórico de métricas encontrado para este modelo.")


    st.subheader("⚖️ Comparação de modelos")

    def load_all_models_metrics(symbol: str, horizon: str, max_results: int = 10):
        client = mlflow.tracking.MlflowClient()
        exp_name = f"crypto-{symbol}-{horizon}"
        experiment = client.get_experiment_by_name(exp_name)
        if not experiment:
            return pd.DataFrame()
        runs = client.search_runs(
            experiment_ids=[experiment.experiment_id],
            order_by=["metrics.rmse ASC"],
            max_results=max_results,
        )
        data = []
        for run in runs:
            data.append({
                "model": run.data.params.get("model_type"),
                "rmse": run.data.metrics.get("rmse"),
                "mae": run.data.metrics.get("mae"),
                "r2": run.data.metrics.get("r2"),
            })
        return pd.DataFrame(data)

    metrics_all = load_all_models_metrics(symbol, horizon, max_results=10)
    if not metrics_all.empty:
        st.dataframe(metrics_all)

        fig_comp = go.Figure()
        fig_comp.add_trace(go.Bar(
            x=metrics_all["model"], y=metrics_all["rmse"], name="RMSE"
        ))
        fig_comp.add_trace(go.Bar(
            x=metrics_all["model"], y=metrics_all["mae"], name="MAE"
        ))
        st.plotly_chart(fig_comp, use_container_width=True)
    else:
        st.info("Nenhum modelo encontrado para comparação.")

    # Backtest
    st.subheader("🔍 Backtest do modelo (últimos 50 candles)")
    backtest_df = run_backtest(model, df, lookback=50)

    if not backtest_df.empty:
        fig_bt = go.Figure()
        fig_bt.add_trace(go.Scatter(
            x=backtest_df["ts_utc"], y=backtest_df["real"],
            mode="lines", name="Real", line=dict(color="blue")
        ))
        fig_bt.add_trace(go.Scatter(
            x=backtest_df["ts_utc"], y=backtest_df["pred"],
            mode="lines", name="Previsto", line=dict(color="red", dash="dot")
        ))
        st.plotly_chart(fig_bt, use_container_width=True)
    else:
        st.info("Backtest indisponível para este modelo.")

# Rodapé
st.caption("Powered by MLflow, FastAPI, Postgres e Streamlit")