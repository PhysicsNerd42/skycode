FROM python:3.12-slim

# Only the CLI is needed: sandboxes are started by the host's Docker daemon.
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker

WORKDIR /app
COPY runner/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY runner/runner ./runner

ENV SANDBOX_MODE=container \
    SANDBOX_ENGINE=docker \
    PYTHONUNBUFFERED=1

EXPOSE 8100
CMD ["uvicorn", "runner.main:app", "--host", "0.0.0.0", "--port", "8100"]
