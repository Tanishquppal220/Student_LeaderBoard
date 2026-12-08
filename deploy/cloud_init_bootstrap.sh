#!/usr/bin/env bash
# ==============================================================================
# Student_LeaderBoard - EC2 Cloud-Init Bootstrap Script
# Provisions OS-level dependencies on Ubuntu 24.04 LTS for minimal-resource
# single-port production deployment:
#   - 2GB swapfile
#   - Native PostgreSQL 16 + Redis 7 (memory-tuned for t3.micro)
#   - uv (Python 3.12) + Node.js 20 LTS
#   - cloudflared CLI
# Runs on first boot as root. Repo code and .env are uploaded securely via SSH/SCP.
# ==============================================================================

set -euo pipefail
exec > >(tee -a /var/log/app_bootstrap.log) 2>&1

echo "=================================================================="
echo "  🚀 Starting Base Cloud-Init Bootstrap for Student_LeaderBoard"
echo "  Timestamp: $(date -u)"
echo "=================================================================="

# 1. Configure 2GB Swap Space (Essential for 1GB RAM instances to avoid OOM killer)
if [[ ! -f /swapfile ]]; then
  echo "[1/4] Creating 2GB Swapfile..."
  fallocate -l 2G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
  sysctl vm.swappiness=10
  echo 'vm.swappiness=10' >> /etc/sysctl.conf
  echo "✓ 2GB swap configured."
fi

# 2. Install Essential System Packages, PostgreSQL, and Redis
echo "[2/4] Installing system packages, PostgreSQL, and Redis..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends \
  python3 \
  python3-pip \
  python3-venv \
  git \
  curl \
  wget \
  ca-certificates \
  build-essential \
  libgl1 \
  postgresql \
  postgresql-contrib \
  redis-server

# Tune PostgreSQL for 1GB RAM t3.micro
PG_CONF_DIR=$(find /etc/postgresql -maxdepth 2 -type d -name "conf.d" | head -n 1 || true)
if [[ -n "$PG_CONF_DIR" ]]; then
  tee "$PG_CONF_DIR/99-micro.conf" > /dev/null << 'EOF'
shared_buffers = 64MB
work_mem = 4MB
maintenance_work_mem = 32MB
effective_cache_size = 256MB
max_connections = 60
EOF
fi
systemctl enable postgresql
systemctl restart postgresql

# Tune Redis for 1GB RAM t3.micro
if [[ -f /etc/redis/redis.conf ]]; then
  if ! grep -q "^maxmemory " /etc/redis/redis.conf; then
    echo "maxmemory 64mb" >> /etc/redis/redis.conf
    echo "maxmemory-policy allkeys-lru" >> /etc/redis/redis.conf
  fi
fi
systemctl enable redis-server
systemctl restart redis-server

# 3. Install Package Managers (uv + Node.js 20 LTS)
echo "[3/4] Installing uv and Node.js 20 LTS..."
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="/usr/local/bin" sh
chmod +x /usr/local/bin/uv || true

curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt-get install -y --no-install-recommends nodejs

# 4. Install Cloudflare Tunnel CLI (cloudflared)
echo "[4/4] Installing cloudflared CLI..."
ARCH=$(uname -m)
if [[ "$ARCH" == "aarch64" || "$ARCH" == "arm64" ]]; then
  CF_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64"
else
  CF_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
fi
wget -q -O /usr/local/bin/cloudflared "$CF_URL"
chmod +x /usr/local/bin/cloudflared

# Pre-create cloudflared log file with write permissions (prevents permission denied)
touch /var/log/cloudflared.log
chmod 666 /var/log/cloudflared.log

# Clean apt cache to keep root disk lean
apt-get clean
rm -rf /var/lib/apt/lists/*

touch /home/ubuntu/BASE_BOOTSTRAP_COMPLETE
chown ubuntu:ubuntu /home/ubuntu/BASE_BOOTSTRAP_COMPLETE
echo "=================================================================="
echo "  🎉 Base bootstrap completed at $(date -u)"
echo "=================================================================="
