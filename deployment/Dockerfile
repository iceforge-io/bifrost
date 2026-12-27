FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git openssh-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 bifrost
USER bifrost
ENTRYPOINT ["bifrost"]
