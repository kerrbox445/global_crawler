#!/bin/bash
set -euo pipefail

APP_DIR=/opt/telegram-community-crawler

# dedicated user, the bot never runs as root
id -u crawler &>/dev/null || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin crawler

python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

cp "$APP_DIR/deploy/telegram-crawler.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable telegram-crawler.service

chown -R crawler:crawler "$APP_DIR"
chmod 600 "$APP_DIR/.env" 2>/dev/null || true   # .env is provisioned on the server, never in git
