FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY services/ services/
COPY tests/ tests/
COPY tests/pytest.ini .

RUN useradd --uid 1000 --no-create-home app \
    && mkdir /shared \
    && chown app:app /shared /app
USER app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
