from apscheduler.schedulers.blocking import BlockingScheduler
import subprocess

def ingest():
    print("🔄 Iniciando ingestão contínua...")
    subprocess.run(["python", "app/ingest.py"])

def retrain():
    print("⏰ Iniciando re‑treino automático...")
    subprocess.run(["python", "training/train_all.py"])

scheduler = BlockingScheduler()
scheduler.add_job(ingest, 'interval', minutes=15)  # a cada 15 minutos
scheduler.add_job(retrain, 'cron', hour=3)         # todos os dias às 03h
scheduler.start()
