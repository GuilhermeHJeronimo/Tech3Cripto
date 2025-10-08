import os
import pandas as pd
import numpy as np
import mlflow
import mlflow.sklearn
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor
from sqlalchemy import create_engine

# ============================================================
# Configurações
# ============================================================
PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@localhost:5433/crypto")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
ASSETS = os.getenv("ASSETS", "BTCUSDT,ETHUSDT,SOLUSDT,ADAUSDT,BNBUSDT").split(",")
INTERVAL = os.getenv("INTERVAL", "1h")

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
mlflow.set_experiment("crypto_forecasting")

# ============================================================
# Funções auxiliares
# ============================================================
def load_data(symbol: str, interval: str = "1h"):
    """Carrega candles do Postgres para um ativo e intervalo específicos"""
    engine = create_engine(PG_DSN)
    
    query = f"""
        SELECT 
            fc.ts_utc AS timestamp,
            fc.open,
            fc.high,
            fc.low,
            fc.close,
            fc.volume
        FROM fact_candles fc
        JOIN dim_asset da ON da.asset_id = fc.asset_id
        WHERE da.symbol = '{symbol}'
        ORDER BY fc.ts_utc
    """

    df = pd.read_sql(query, engine)
    return df


def prepare_features(df):
    """Cria features simples para previsão"""
    df["return"] = df["close"].pct_change()
    df["ma_3"] = df["close"].rolling(3).mean()
    df["ma_6"] = df["close"].rolling(6).mean()
    df = df.dropna()
    
    X = df[["open", "high", "low", "volume", "return", "ma_3", "ma_6"]]
    y = df["close"].shift(-1).dropna()
    X = X.iloc[:-1]  # alinhar X e y
    return X, y


def evaluate_and_log(model, model_name, asset, X_train, X_test, y_train, y_test):
    """Treina, avalia e loga no MLflow"""
    run_name = f"{model_name}_{asset}"
    with mlflow.start_run(run_name=run_name):
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        rmse = np.sqrt(mean_squared_error(y_test, preds))

        # Loga parâmetros e métricas
        if hasattr(model, "get_params"):
            mlflow.log_params(model.get_params())

        mlflow.log_param("asset", asset)
        mlflow.log_metric("rmse", rmse)
        mlflow.sklearn.log_model(model, name="model")

        print(f"{asset} | {model_name} -> RMSE: {rmse:.4f}")
        return rmse


# ============================================================
# Pipeline principal
# ============================================================
def main():
    for asset in ASSETS:
        asset = asset.strip().upper()
        print(f"\n📊 Iniciando treinamento para {asset}...")

        df = load_data(asset)
        if df.empty:
            print(f"⚠️ Nenhum dado encontrado para {asset}. Pulando...")
            continue

        print(f"✅ Dados carregados para {asset}: {len(df)} registros.")

        X, y = prepare_features(df)
        if len(X) < 50:
            print(f"⚠️ Poucos dados ({len(X)} registros). Pulando {asset}...")
            continue

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, shuffle=False)
        results = {}

        results["LinearRegression"] = evaluate_and_log(
            LinearRegression(), "LinearRegression", asset, X_train, X_test, y_train, y_test
        )

        results["RandomForest"] = evaluate_and_log(
            RandomForestRegressor(n_estimators=100, random_state=42),
            "RandomForest", asset, X_train, X_test, y_train, y_test
        )

        results["XGBoost"] = evaluate_and_log(
            XGBRegressor(n_estimators=200, max_depth=5, learning_rate=0.1, random_state=42),
            "XGBoost", asset, X_train, X_test, y_train, y_test
        )

        best_model = min(results, key=results.get)
        print(f"🏆 Melhor modelo para {asset}: {best_model} (RMSE={results[best_model]:.4f})")


if __name__ == "__main__":
    main()
