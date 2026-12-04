FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./backend/
COPY __init__.py schema.sql import_reviews.py ./backend/
COPY app ./backend/app
RUN pip install --no-cache-dir ./backend && useradd --uid 10001 --create-home app
USER app
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
