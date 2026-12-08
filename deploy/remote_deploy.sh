#!/usr/bin/env bash
# ==============================================================================
# Student_LeaderBoard - Remote Idempotent Deploy Script (executed on EC2)
# Triggered over SSH by GitHub Actions on push to main.
# Pulls latest commits via Deploy Key, updates deps/SPA only if changed,
# runs Alembic migrations, and restarts ONLY student-leaderboard-app.service
# so the Cloudflare Quick Tunnel URL stays unchanged.
# ==============================================================================

set -euo pipefail

APP_DIR="/home/ubuntu/Student_LeaderBoard"
cd "$APP_DIR"

PREV_SHA=$(git rev-parse HEAD)
git fetch --depth 1 origin main
git reset --hard origin/main
NEW_SHA=$(git rev-parse HEAD)

echo "Deployed commit: $PREV_SHA -> $NEW_SHA"

CHANGED_FILES=$(git diff --name-only "$PREV_SHA" "$NEW_SHA" || true)

if echo "$CHANGED_FILES" | grep -qE '^backend/(pyproject\.toml|uv\.lock)'; then
  echo "Backend dependencies changed — updating .venv..."
  cd "$APP_DIR/backend"
  /usr/local/bin/uv pip install --no-cache -r pyproject.toml
  /usr/local/bin/uv cache clean || true
fi

if echo "$CHANGED_FILES" | grep -qE '^frontend/' || [[ ! -f "$APP_DIR/frontend/dist/index.html" ]]; then
  echo "Frontend changed (or dist missing) — rebuilding SPA..."
  cd "$APP_DIR/frontend"
  npm ci --no-audit --no-fund
  ENVIRONMENT=production NODE_OPTIONS="--max-old-space-size=768" npm run build
  rm -rf "$APP_DIR/frontend/node_modules"
  npm cache clean --force || true
fi

echo "Ensuring native runtime libraries (libGL.so.1) are present..."
if ! ldconfig -p | grep -q "libGL\.so\.1"; then
  echo "Installing libgl1 for OpenCV/RapidOCR..."
  sudo DEBIAN_FRONTEND=noninteractive apt-get update -y
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends libgl1
fi

echo "Running Alembic migrations..."
cd "$APP_DIR/backend"
./.venv/bin/alembic upgrade head

echo "Restarting student-leaderboard-app.service (keeping tunnel untouched)..."
sudo systemctl restart student-leaderboard-app.service

for i in {1..10}; do
  if curl -sf http://127.0.0.1:8000/health; then
    echo ""
    echo "✓ Deployment healthy!"
    exit 0
  fi
  sleep 2
done

echo "Error: Health check failed after restart."
sudo journalctl -u student-leaderboard-app.service -n 30 --no-pager || true
exit 1
