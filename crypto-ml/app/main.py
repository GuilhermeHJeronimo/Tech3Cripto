from fastapi import FastAPI
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from app import ingest, predict
from fastapi import FastAPI

app = FastAPI()

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    if not ingest.scheduler.running:
        ingest.scheduler.start()
        print("✅ Scheduler iniciado")
    yield
    # Shutdown
    if ingest.scheduler.running:
        ingest.scheduler.shutdown()
        print("🛑 Scheduler finalizado")


app = FastAPI(
    title="Crypto ML API",
    description="API para ingestão e previsão de ativos cripto",
    version="1.0.0",
    lifespan=lifespan
)

# Rotas
app.include_router(ingest.router)
app.include_router(predict.router)


@app.get("/health")
def health():
    return {"status": "ok"}
