import os
from sqlalchemy import create_engine, text

PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@db:5432/crypto")
ASSETS = os.getenv("ASSETS", "BTCUSDT,ETHUSDT,SOLUSDT,ADAUSDT,BNBUSDT").split(",")

engine = create_engine(PG_DSN)

with engine.begin() as conn:
    for symbol in ASSETS:
        symbol = symbol.strip().upper()
        name = symbol.replace("USDT", "") + "/USDT"
        conn.execute(
            text("INSERT INTO dim_asset (symbol, name) VALUES (:symbol, :name) ON CONFLICT DO NOTHING"),
            {"symbol": symbol, "name": name}
        )

print("✅ Todos os ativos sincronizados com dim_asset.")
