#!/usr/bin/env bash
# Local Redis for development inside WSL Ubuntu (no Docker). Windows reaches it at redis://localhost:6379.
# Run as WSL root (no password prompt) and keep it open while developing:
#   wsl -d Ubuntu -u root -- bash /mnt/d/Sahla/scripts/dev-redis.sh
# It runs in the foreground on purpose: WSL shuts its VM down once no process is attached.
set -e
if ! command -v redis-server >/dev/null 2>&1; then
  echo "Installing redis-server..."
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq redis-server
fi
# Stop the distro's background service so our foreground copy owns the port.
if command -v systemctl >/dev/null 2>&1; then systemctl stop redis-server >/dev/null 2>&1 || true; fi
redis-cli shutdown nosave >/dev/null 2>&1 || true
echo "Redis starting on 127.0.0.1:6379 (Ctrl-C to stop)"
exec redis-server --bind 127.0.0.1 --port 6379 --save "" --appendonly no
