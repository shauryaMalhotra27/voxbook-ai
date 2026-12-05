FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --no-binary sqlalchemy "sqlalchemy[asyncio]>=2.0.37,<2.1.0" && \
    pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8005
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
