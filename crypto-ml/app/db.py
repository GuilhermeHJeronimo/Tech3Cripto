import os
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime,
    ForeignKey, JSON, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

# ============================================================
# Configuração do banco
# ============================================================
PG_DSN = os.getenv("PG_DSN", "postgresql://crypto:crypto@db:5432/crypto")
engine = create_engine(PG_DSN, echo=True)

Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)

# ============================================================
# Definições de tabelas
# ============================================================

class Asset(Base):
    __tablename__ = "dim_asset"

    asset_id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)

    candles = relationship("Candle", back_populates="asset")

    def __repr__(self):
        return f"<Asset(symbol={self.symbol})>"


class Candle(Base):
    __tablename__ = "fact_candles"

    asset_id = Column(Integer, ForeignKey("dim_asset.asset_id"), primary_key=True)
    ts_utc = Column(DateTime, primary_key=True)

    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    trade_count = Column(Integer, nullable=True)
    raw_json = Column(JSON, nullable=True)

    asset = relationship("Asset", back_populates="candles")

    __table_args__ = (
        UniqueConstraint("asset_id", "ts_utc", name="uq_asset_ts"),
    )

    def __repr__(self):
        return f"<Candle(asset_id={self.asset_id}, ts={self.ts_utc}, close={self.close})>"


# ============================================================
# Inicialização do schema
# ============================================================
def init_db():
    print("🛠 Criando tabelas no Postgres...")
    Base.metadata.create_all(engine)
    print("✅ Tabelas criadas com sucesso!")


if __name__ == "__main__":
    init_db()

