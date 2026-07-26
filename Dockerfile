FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN addgroup --system lafinvest && adduser --system --ingroup lafinvest lafinvest
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

USER lafinvest
EXPOSE 8000
CMD ["uvicorn", "lafinvest.main:app", "--host", "0.0.0.0", "--port", "8000"]
