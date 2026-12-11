FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /parser
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10002 parser
COPY parser.py .
USER parser

EXPOSE 8081
CMD ["uvicorn", "parser:app", "--host", "0.0.0.0", "--port", "8081", "--workers", "1"]
