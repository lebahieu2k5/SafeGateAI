FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts ./scripts
RUN pip install --no-cache-dir -e ".[api]"

EXPOSE 8000
CMD ["python", "scripts/run_api.py", "--host", "0.0.0.0", "--port", "8000"]
