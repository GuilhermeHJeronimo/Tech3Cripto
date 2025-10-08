import argparse
import os
import pandas as pd
import numpy as np
import mlflow
import mlflow.sklearn
import lightgbm as lgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import mean_squared_error
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Carregar variáveis do .env
load_dotenv()

def train_asset(X, y, asset, horizon):
    """
    Treina um modelo LightGBM para um ativo e horizonte específico,
    loga métricas e modelo no MLflow.
    """
    mlflow.set_experiment(f"crypto-{asset}-{horizon}h")
    with mlflow.start_run(tags={"asset": asset, "horizon": horizon}):
        params = {"n_estimators": 500, "learning_rate": 0.05, "num_leaves": 31}
        model = lgb.LGBMRegressor(**params)

        # Se poucos dados, treina direto sem cross-validation
        if len(X) < 10:
            model.fit(X, y)
            preds = model.predict(X)
            rmse = np.sqrt(mean_squared_error(y, preds))
            mlflow.log_metric("rmse_mean", float(rmse))
        else:
            # Usa TimeSeriesSplit quando há dados suficientes
            tscv = TimeSeriesSplit(n_splits=min(3, len(X) - 1))
            rmses = []
            for tr, va in tscv.split(X):
                if len(tr) < 2 or len(va) < 2:
                    continue
                model.fit(X[tr], y[tr])
                preds = model.predict(X[va])
                rmses.append(np.sqrt(mean_squared_error(y[va], preds)))
            if rmses:
                mlflow.log_metric("rmse_mean", float(np.mean(rmses)))

        mlflow.log_params(params)
        mlflow.sklearn.log_model(model, "model")

        return model


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", required=True, help="Símbolo do ativo (ex: BTCUSDT)")
    parser.add_argument("--horizon", required=True, help="Horizonte de previsão (ex: 1h)")
    args = parser.parse_args()

    # Conexão com Postgres
    PG_DSN = os.getenv("PG_DSN")
    if not PG_DSN:
        raise ValueError("Variável de ambiente PG_DSN não encontrada")
    engine = create_engine(PG_DSN)

    # Carregar candles do banco
    query = """
        SELECT ts_utc, open, high, low, close, volume
        FROM fact_candles fc
        JOIN dim_asset da ON fc.asset_id = da.asset_id
        WHERE da.symbol = %s
        ORDER BY ts_utc
    """
    df = pd.read_sql(query, engine, params=(args.symbol,))

    if df.empty:
        raise ValueError(f"Nenhum dado encontrado para {args.symbol}")

    # Features e target
    X = df[["open", "high", "low", "volume"]].values
    y = df["close"].values

    # Treinar modelo
    model = train_asset(X, y, args.symbol, args.horizon)
    print(f"✅ Treino concluído para {args.symbol} ({args.horizon})")
