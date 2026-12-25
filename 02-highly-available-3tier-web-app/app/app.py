"""Project 02: 3-Tier Highly Available Web Application.

Reads RDS MySQL credentials from AWS Secrets Manager when DB_SECRET_ARN is set,
or falls back to a local SQLite database so you can run/test locally for free.
Also queries EC2 IMDSv2 metadata to display the serving Instance ID and AZ.
"""

from __future__ import annotations

import json
import math
import os
import socket
import sqlite3
import time
import urllib.request
from contextlib import contextmanager
from typing import Any

from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)

DB_SECRET_ARN = os.environ.get("DB_SECRET_ARN", "").strip()
AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "eu-central-1"))
SQLITE_PATH = os.environ.get("SQLITE_PATH", "/tmp/three_tier_lab.db")

_cached_secret: dict[str, Any] | None = None
_schema_initialized = False


def get_imds_value(path: str) -> str:
    """Fetch EC2 instance metadata using IMDSv2 (session token required)."""
    try:
        token_req = urllib.request.Request(
            "http://169.254.169.254/latest/api/token",
            method="PUT",
            headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"},
        )
        with urllib.request.urlopen(token_req, timeout=0.4) as resp:
            token = resp.read().decode("utf-8")

        meta_req = urllib.request.Request(
            f"http://169.254.169.254/latest/meta-data/{path}",
            headers={"X-aws-ec2-metadata-token": token},
        )
        with urllib.request.urlopen(meta_req, timeout=0.4) as resp:
            return resp.read().decode("utf-8")
    except Exception:
        return "local-dev"


def get_db_secret() -> dict[str, Any]:
    global _cached_secret
    if _cached_secret is None:
        import boto3  # Imported lazily so local runs work without AWS access

        client = boto3.client("secretsmanager", region_name=AWS_REGION)
        resp = client.get_secret_value(SecretId=DB_SECRET_ARN)
        _cached_secret = json.loads(resp["SecretString"])
    return _cached_secret


@contextmanager
def get_db_connection():
    """Yield (connection, db_backend_name)."""
    if DB_SECRET_ARN:
        import pymysql

        secret = get_db_secret()
        conn = pymysql.connect(
            host=os.environ.get("DB_HOST", secret["host"]),
            port=int(os.environ.get("DB_PORT", secret.get("port", 3306))),
            user=secret["username"],
            password=secret["password"],
            database=os.environ.get("DB_NAME", secret.get("dbname", "appdb")),
            connect_timeout=5,
            autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            yield conn, "mysql-rds"
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn, "sqlite-local"
        finally:
            conn.close()


def ensure_schema() -> str:
    global _schema_initialized
    with get_db_connection() as (conn, backend):
        if not _schema_initialized:
            cur = conn.cursor()
            if backend == "mysql-rds":
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS items (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        name VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            else:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                conn.commit()
            _schema_initialized = True
        return backend


def fetch_items() -> tuple[list[dict[str, Any]], str]:
    backend = ensure_schema()
    with get_db_connection() as (conn, _):
        cur = conn.cursor()
        cur.execute("SELECT id, name, created_at FROM items ORDER BY id DESC LIMIT 20")
        rows = cur.fetchall()
        items = [
            {
                "id": row["id"],
                "name": row["name"],
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]
        return items, backend


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>AWS Project 02 — 3-Tier HA Web App</title>
  <style>
    body { font-family: system-ui, sans-serif; background:#0f172a; color:#f8fafc; margin:0; padding:2rem; }
    .box { max-width:780px; margin:0 auto; background:#1e293b; border:1px solid #334155; border-radius:14px; padding:1.75rem; }
    h1 { color:#ff9900; margin-top:0; }
    .meta { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:1rem; margin:1.25rem 0; }
    .pill { background:#0f172a; border:1px solid #334155; padding:0.75rem 1rem; border-radius:10px; }
    .label { color:#94a3b8; font-size:0.8rem; display:block; }
    .val { font-weight:700; word-break:break-all; }
    ul { padding-left:1.25rem; color:#cbd5e1; }
    li { margin-bottom:0.4rem; }
    form { display:flex; gap:0.5rem; margin:1rem 0; }
    input { flex:1; padding:0.6rem; border-radius:8px; border:1px solid #475569; background:#0f172a; color:#fff; }
    button { background:#ff9900; border:none; padding:0.6rem 1.2rem; border-radius:8px; font-weight:700; cursor:pointer; }
  </style>
</head>
<body>
  <div class="box">
    <h1>AWS 3-Tier Highly Available Web App</h1>
    <div class="meta">
      <div class="pill"><span class="label">Instance ID (IMDSv2)</span><span class="val">{{ instance_id }}</span></div>
      <div class="pill"><span class="label">Availability Zone</span><span class="val">{{ az }}</span></div>
      <div class="pill"><span class="label">Hostname</span><span class="val">{{ hostname }}</span></div>
      <div class="pill"><span class="label">Database Backend</span><span class="val">{{ db_status }}</span></div>
    </div>
    <form method="post" action="/items/form">
      <input type="text" name="name" placeholder="Enter a new item to store in the database..." required>
      <button type="submit">Save</button>
    </form>
    <h3>Recent Items ({{ items|length }}):</h3>
    <ul>
      {% for item in items %}
        <li><strong>#{{ item.id }}</strong> — {{ item.name }} <small>({{ item.created_at }})</small></li>
      {% else %}
        <li>No items yet — add the first item above!</li>
      {% endfor %}
    </ul>
  </div>
</body>
</html>
"""


@app.get("/health")
def health():
    return jsonify(
        status="healthy",
        instance_id=get_imds_value("instance-id"),
        availability_zone=get_imds_value("placement/availability-zone"),
    ), 200


@app.get("/")
def index():
    try:
        items, db_status = fetch_items()
    except Exception as exc:
        items, db_status = [], f"error: {exc}"
    return render_template_string(
        HTML_TEMPLATE,
        instance_id=get_imds_value("instance-id"),
        az=get_imds_value("placement/availability-zone"),
        hostname=socket.gethostname(),
        db_status=db_status,
        items=items,
    )


@app.get("/api/items")
def list_items():
    items, backend = fetch_items()
    return jsonify(
        backend=backend,
        instance_id=get_imds_value("instance-id"),
        availability_zone=get_imds_value("placement/availability-zone"),
        items=items,
    )


@app.post("/api/items")
def create_item():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name", "")).strip()
    if not name or len(name) > 255:
        return jsonify(error="Field 'name' is required (1..255 chars)."), 400
    backend = ensure_schema()
    with get_db_connection() as (conn, _):
        cur = conn.cursor()
        placeholder = "%s" if backend == "mysql-rds" else "?"
        cur.execute(f"INSERT INTO items (name) VALUES ({placeholder})", (name,))
        if backend != "mysql-rds":
            conn.commit()
        item_id = cur.lastrowid
    return jsonify(id=item_id, name=name, backend=backend), 201


@app.post("/items/form")
def create_item_form():
    name = str(request.form.get("name", "")).strip()
    if name:
        backend = ensure_schema()
        with get_db_connection() as (conn, _):
            cur = conn.cursor()
            placeholder = "%s" if backend == "mysql-rds" else "?"
            cur.execute(f"INSERT INTO items (name) VALUES ({placeholder})", (name,))
            if backend != "mysql-rds":
                conn.commit()
    return index()


@app.get("/cpu-stress")
def cpu_stress():
    """Controlled short CPU burn endpoint to demonstrate ASG target tracking."""
    raw_seconds = request.args.get("seconds", "5")
    try:
        seconds = min(max(int(raw_seconds), 1), 30)
    except ValueError:
        seconds = 5
    deadline = time.monotonic() + seconds
    acc = 0.0
    while time.monotonic() < deadline:
        acc += math.sqrt(98765.4321)
    return jsonify(
        stressed_seconds=seconds,
        instance_id=get_imds_value("instance-id"),
        checksum=round(acc, 2),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), debug=False)
