FROM python:3.10-slim

# Define diretório de trabalho
WORKDIR /app

# Copia requirements primeiro (se tiver)
COPY ../app/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copia o código da pasta app
COPY ../app /app/app
COPY ../training /app/training 

# Expõe a porta
EXPOSE 8000

# Comando para rodar a API
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
