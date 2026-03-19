# Usa la versión oficial y ligera de Python 3.12
FROM python:3.12-slim

# Evitar que Python escriba archivos .pyc y forzar que el log salga en consola en tiempo real
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Crear y setear el directorio de trabajo dentro del contenedor
WORKDIR /app

# Instalar dependencias del sistema operativo que PyMuPDF u otras librerías pudiesen requerir
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copiar primero solo los requerimientos para aprovechar la caché de capas de Docker
COPY requirements.txt .

# Instalar las dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el resto del código y el manual PDF al contenedor
COPY . .

# Comando principal para mantener el bot de Telegram en ejecución
CMD ["python", "telegram_bot_gemini.py"]
