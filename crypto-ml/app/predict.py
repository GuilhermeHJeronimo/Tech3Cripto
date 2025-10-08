from fastapi import APIRouter, Query
import pandas as pd
from sqlalchemy import create_engine, text
import os
import mlflow
import mlflow.sklearn

# =========================
# Configurações
# =========================
PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@localhost:5433/crypto")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")

engine = create_engine(PG_DSN)
mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

router = APIRouter()


# =========================
# Funções auxiliares
# =========================
def load_best_model(symbol: str, horizon: str):
    """
    Carrega o melhor modelo (menor RMSE) do MLflow para um ativo/horizonte.
    """
    client = mlflow.tracking.MlflowClient()
    exp_name = f"crypto-{symbol}-{horizon}"
    experiment = client.get_experiment_by_name(exp_name)
    if not experiment:
        return None, None
    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        order_by=["metrics.rmse ASC"],  # menor RMSE primeiro
        max_results=1,
    )
    if not runs:
        return None, None
    run = runs[0]
    run_id = run.info.run_id
    model_uri = f"runs:/{run_id}/model"
    try:
        model = mlflow.sklearn.load_model(model_uri)
    except Exception:
        return None, None
    metrics = run.data.metrics
    return model, metrics


# =========================
# Endpoint de previsão
# =========================
@router.get("/predict")
def predict(symbol: str = Query(..., description="Ativo, ex: BTCUSDT"),
            horizon: str = Query("1h", description="Horizonte, ex: 1h, 4h, 1d")):
    """
    Retorna previsão para o próximo candle usando o melhor modelo do MLflow.
    """
    model, metrics = load_best_model(symbol, horizon)
    if model is None:
        return {"error": f"Nenhum modelo encontrado para {symbol} ({horizon})"}

    # Buscar último candle do banco
    query = """
        SELECT open, high, low, volume
        FROM fact_candles fc
        JOIN dim_asset da ON fc.asset_id = da.asset_id
        WHERE da.symbol = :symbol
        ORDER BY ts_utc DESC
        LIMIT 1
    """
    df = pd.read_sql(text(query), engine, params={"symbol": symbol})
    if df.empty:
        return {"error": f"Nenhum dado encontrado para {symbol}"}

    X = df.values
    try:
        prediction = model.predict(X)[0]
    except Exception as e:
        return {"error": f"Falha ao gerar previsão: {str(e)}"}

    return {
        "symbol": symbol,
        "horizon": horizon,
        "prediction": float(prediction),
        "rmse": metrics.get("rmse"),
        "mae": metrics.get("mae"),
        "r2": metrics.get("r2"),
    }
