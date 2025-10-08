from sqlalchemy import text
from db import engine, init_db


if __name__ == "__main__":
    init_db()

    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO dim_asset (symbol, name) VALUES ('BTCUSDT', 'Bitcoin/USDT') ON CONFLICT DO NOTHING")
        )
    print("✅ Banco inicializado e BTCUSDT cadastrado")
