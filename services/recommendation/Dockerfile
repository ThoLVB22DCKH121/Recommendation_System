FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY recommender ./recommender
COPY THIRD_PARTY_NOTICES_SASRecText.txt ./
ARG SASRECTEXT_ENABLED=false
RUN pip install --no-cache-dir . \
    && if [ "$SASRECTEXT_ENABLED" = "true" ]; then pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch>=2.6,<3'; fi \
    && useradd --uid 10001 --create-home app
USER app
CMD ["uvicorn", "recommender.main:app", "--host", "0.0.0.0", "--port", "8001"]
