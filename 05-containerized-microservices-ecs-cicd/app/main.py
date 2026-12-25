"""Project 05: Containerized Python microservice designed for AWS ECS Fargate."""

from __future__ import annotations

import os
import socket
import time
from datetime import datetime, timezone

from flask import Flask, jsonify

app = Flask(__name__)

STARTED_AT = time.monotonic()
APP_NAME = os.environ.get("APP_NAME", "aws-ecs-microservice")
APP_VERSION = os.environ.get("APP_VERSION", "v1.0.0")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "lab")


@app.get("/")
def root():
    return jsonify(
        service=APP_NAME,
        version=APP_VERSION,
        environment=ENVIRONMENT,
        container_id=socket.gethostname(),
        message="Running on Amazon ECS Fargate!",
    )


@app.get("/health")
def health():
    return jsonify(status="healthy", version=APP_VERSION), 200


@app.get("/api/v1/info")
def info():
    return jsonify(
        service=APP_NAME,
        version=APP_VERSION,
        environment=ENVIRONMENT,
        hostname=socket.gethostname(),
        uptime_seconds=round(time.monotonic() - STARTED_AT, 2),
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), debug=False)
