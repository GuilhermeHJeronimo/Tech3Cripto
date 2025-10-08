import os
import time
import requests
import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import json


load_dotenv()

PG_DSN = os.getenv("PG_DSN")
ASSETS = os.getenv("ASSETS", "BTCUSDT,ETHUSDT,SOLUSDT,ADAUSDT,BNBUSDT").split(",")
BINANCE_INTERVAL = os.getenv("BINANCE_INTERVAL", "1h")

engine = create_engine(PG_DSN)

BINANCE_URL = "https://api.binance.com/api/v3/klines"


def fetch_historical_klines(symbol: str, interval: str, lookback_days: int = 365) -> list:
    """
    Busca candles históricos da Binance para um ativo e intervalo.
    Paginando para frente (startTime -> endTime) até cobrir o período.
    """
    end_time = int(time.time() * 1000)  # agora em ms
    start_time = end_time - lookback_days * 24 * 60 * 60 * 1000

    all_candles = []
    cursor = start_time

    while True:
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": cursor,
            "endTime": end_time,
            "limit": 1000,
        }
        resp = requests.get(BINANCE_URL, params=params, timeout=30)
        resp.raise_for_status()
        batch = resp.json()

        if not batch:
            break

        all_candles.extend(batch)

        # Continua do último candle retornado para frente
        last_open_time = batch[-1][0]
        cursor = last_open_time + 1

        # Se o cursor ultrapassou o end_time, paramos
        if cursor >= end_time:
            break

        time.sleep(0.2)  # respeitar rate limits

    return all_candles


def upsert_candles(symbol: str, candles: list) -> int:
    """
    Insere candles em fact_candles com ON CONFLICT DO NOTHING (evita duplicatas).
    """
    if not candles:
        return 0

    rows = []
    for c in candles:
        rows.append({
            "symbol": symbol,
            "ts_utc": pd.to_datetime(c[0], unit="ms"),
            "open": float(c[1]),
            "high": float(c[2]),
            "low": float(c[3]),
            "close": float(c[4]),
            "volume": float(c[5]),
            "trade_count": int(c[8]),
            "raw_json": json.dumps(c),

        })

    inserted = 0
    with engine.begin() as conn:
        for row in rows:
            conn.execute(text("""
                INSERT INTO fact_candles (asset_id, ts_utc, open, high, low, close, volume, trade_count, raw_json)
                SELECT asset_id, :ts_utc, :open, :high, :low, :close, :volume, :trade_count, :raw_json
                FROM dim_asset WHERE symbol = :symbol
                ON CONFLICT (asset_id, ts_utc) DO NOTHING
            """), row)
            inserted += 1
    return inserted


def ingest_historical(symbols: list, interval: str, lookback_days: int = 365):
    for symbol in symbols:
        print(f"🔄 Ingerindo histórico de {symbol} ({interval}, {lookback_days}d)...")
        candles = fetch_historical_klines(symbol, interval, lookback_days)
        count = upsert_candles(symbol, candles)
        print(f"✅ {symbol}: {count} candles processados")


if __name__ == "__main__":
    ingest_historical(ASSETS, BINANCE_INTERVAL, lookback_days=30)

