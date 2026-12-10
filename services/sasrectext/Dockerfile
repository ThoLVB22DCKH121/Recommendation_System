# Build from the repository root using -f services/sasrectext/Dockerfile.
FROM python:3.12-slim
WORKDIR /app
COPY services/sasrectext/pyproject.toml ./
COPY services/sasrectext/sasrectext_demo ./sasrectext_demo
COPY services/sasrectext/THIRD_PARTY_NOTICES.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch>=2.6,<3' \
    && pip install --no-cache-dir . \
    && useradd --uid 10001 --create-home app
ENV SASRECTEXT_ARTIFACTS=/artifacts
USER app
EXPOSE 8002
CMD ["uvicorn", "sasrectext_demo.api:app", "--host", "0.0.0.0", "--port", "8002"]
