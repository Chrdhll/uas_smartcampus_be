# Pakai Python versi ringan (Slim)
FROM python:3.9-slim

WORKDIR /app

# Install dependencies sistem yang kadang dibutuhin PostgreSQL driver
RUN apt-get update && apt-get install -y gcc libpq-dev && rm -rf /var/lib/apt/lists/*

# Copy requirements dan install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . .

# Expose port 8000
EXPOSE 8000

# Jalanin server pakai Uvicorn (Server standar FastAPI)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]