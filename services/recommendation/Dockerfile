FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY recommender ./recommender
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir . && useradd --uid 10001 --create-home app
COPY LICENSE-SASRecText ./LICENSE-SASRecText
USER app
CMD ["uvicorn", "recommender.main:app", "--host", "0.0.0.0", "--port", "8001"]
