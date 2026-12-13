FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements-container.txt .
RUN pip install --no-cache-dir -r requirements-container.txt
COPY src src
COPY scripts scripts
COPY quality quality
COPY docs/test_cases.json docs/test_cases.json
COPY pytest.ini pyproject.toml ./
CMD ["coverage", "run", "--branch", "--source=src/api", "-m", "pytest", "-v", "--results-dir=/artifacts/python", "--junitxml=/artifacts/python/junit.xml"]
