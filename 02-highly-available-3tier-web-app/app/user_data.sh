#!/usr/bin/env bash
set -euo pipefail

# Bootstrap script for Amazon Linux 2023 EC2 instances in Project 02.
# Expects optional environment variables (DB_SECRET_ARN, DB_HOST, DB_PORT, DB_NAME, AWS_REGION)
# injected into /etc/three-tier.env before running, or edited manually for Console labs.

dnf update -y
dnf install -y python3 python3-pip

mkdir -p /opt/three-tier-app
pip3 install --no-cache-dir Flask==3.0.3 gunicorn==23.0.0 PyMySQL==1.1.1 boto3==1.35.36

if [[ ! -f /etc/three-tier.env ]]; then
  cat <<'ENVEOF' > /etc/three-tier.env
AWS_REGION=eu-central-1
DB_SECRET_ARN=
DB_HOST=
DB_PORT=3306
DB_NAME=appdb
ENVEOF
fi

if [[ ! -f /opt/three-tier-app/app.py ]]; then
  echo "Place app.py into /opt/three-tier-app/app.py or use the CloudFormation template which embeds it."
  exit 0
fi

cat <<'SVCEOF' > /etc/systemd/system/three-tier.service
[Unit]
Description=AWS 3-Tier HA Web App
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/three-tier-app
EnvironmentFile=/etc/three-tier.env
ExecStart=/usr/local/bin/gunicorn --workers 2 --bind 0.0.0.0:8080 app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl daemon-reload
systemctl enable --now three-tier.service
