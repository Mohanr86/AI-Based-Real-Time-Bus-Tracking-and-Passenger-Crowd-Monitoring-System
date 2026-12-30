#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
if [ ! -e .env ]; then
  printf 'JWT_SECRET=%s\nADMIN_PASSWORD=%s\nPOSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" >.env
fi
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
(cd frontend && npm ci --no-audit)
(cd mobile && npm ci --no-audit)
