import os
import time
import requests
import pandas as pd
import json
from fastapi import APIRouter
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from apscheduler.schedulers.background import BackgroundScheduler

load_dotenv()

PG_DSN = os.getenv("PG_DSN")
ASSETS = os.getenv("ASSETS", "BTCUSDT,ETHUSDT").split(",")
BINANCE_INTERVAL = os.getenv("BINANCE_INTERVAL", "1h")

engine = create_engine(PG_DSN)

BINANCE_URL = "https://api.binance.com/api/v3/klines"

router = APIRouter()
scheduler = BackgroundScheduler()


def fetch_latest_candle(symbol: str, interval: str):
    """Busca o último candle da Binance"""
    params = {"symbol": symbol, "interval": interval, "limit": 1}
    resp = requests.get(BINANCE_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()[0]


def upsert_candle(symbol: str, candle: list):
    """Insere um único candle no banco"""
    row = {
        "symbol": symbol,
        "ts_utc": pd.to_datetime(candle[0], unit="ms"),
        "open": float(candle[1]),
        "high": float(candle[2]),
        "low": float(candle[3]),
        "close": float(candle[4]),
        "volume": float(candle[5]),
        "trade_count": int(candle[8]),
        "raw_json": json.dumps(candle),
    }
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO fact_candles (asset_id, ts_utc, open, high, low, close, volume, trade_count, raw_json)
            SELECT asset_id, :ts_utc, :open, :high, :low, :close, :volume, :trade_count, :raw_json
            FROM dim_asset WHERE symbol = :symbol
            ON CONFLICT (asset_id, ts_utc) DO NOTHING
        """), row)


def scheduled_ingest():
    """Função chamada pelo scheduler"""
    for symbol in ASSETS:
        candle = fetch_latest_candle(symbol, BINANCE_INTERVAL)
        upsert_candle(symbol, candle)
        print(f"✅ Candle inserido para {symbol}")


@router.post("/ingest-now")
def ingest_now():
    """Endpoint para disparar ingestão manual"""
    results = {}
    for symbol in ASSETS:
        candle = fetch_latest_candle(symbol, BINANCE_INTERVAL)
        upsert_candle(symbol, candle)
        results[symbol] = "ok"
    return {"status": "ok", "inserted": results}
