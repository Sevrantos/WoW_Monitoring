# ===========================================
# WoW Guild Monitor - Dockerfile
# ===========================================
# Multi-stage build для оптимізації розміру образу

# -------------------------------------------
# Stage 1: Builder - встановлення залежностей
# -------------------------------------------
FROM python:3.11-slim as builder

# Встановлюємо build залежності
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Створюємо віртуальне оточення
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Копіюємо та встановлюємо Python залежності
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# -------------------------------------------
# Stage 2: Runtime - фінальний образ
# -------------------------------------------
FROM python:3.11-slim as runtime

# Метадані образу
LABEL maintainer="Guild Monitor Team"
LABEL description="WoW Guild Monitor - Моніторинг гільдії"
LABEL version="1.0.0"

# Встановлюємо runtime залежності
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Копіюємо віртуальне оточення з builder stage
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Створюємо непривілейованого користувача
RUN groupadd --gid 1000 appgroup && \
    useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser

# Створюємо робочу директорію
WORKDIR /app

# Копіюємо код додатку
COPY --chown=appuser:appgroup . .

# Створюємо директорію для логів
RUN mkdir -p /app/logs && chown -R appuser:appgroup /app/logs

# Переключаємось на непривілейованого користувача
USER appuser

# Змінні оточення для Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Healthcheck для моніторингу стану контейнера
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('https://raider.io/api/v1/characters/profile?region=eu&realm=test&name=test', timeout=5)" || exit 1

# Точка входу
ENTRYPOINT ["python", "main.py"]
