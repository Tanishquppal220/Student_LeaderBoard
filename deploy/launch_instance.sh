#!/usr/bin/env bash
# ==============================================================================
# Student_LeaderBoard - AWS EC2 Automated Instance Launcher
# Launches a Free-Tier t3.micro instance, waits for base cloud-init bootstrap,
# streams clean git HEAD tarball (works for private repos), uploads production
# .env via SCP, installs deps, builds SPA, runs Alembic, and starts services.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
LOCAL_ENV_FILE="$REPO_ROOT/.env"
REGION="${AWS_REGION:-us-east-1}"
INSTANCE_TYPE="t3.micro"
KEY_NAME="student-leaderboard-key"
KEY_FILE="$SCRIPT_DIR/${KEY_NAME}.pem"
ENV_FILE="$SCRIPT_DIR/.ec2_instance_info.env"
USER_DATA_FILE="$SCRIPT_DIR/cloud_init_bootstrap.sh"
TMP_EC2_ENV=""

cleanup() {
  if [[ -n "$TMP_EC2_ENV" && -f "$TMP_EC2_ENV" ]]; then
    rm -f "$TMP_EC2_ENV"
  fi
}
trap cleanup EXIT

for arg in "$@"; do
  case $arg in
    --arm|--t4g)
      INSTANCE_TYPE="t4g.micro"
      shift
      ;;
    --t3-small)
      INSTANCE_TYPE="t3.small"
      shift
      ;;
    --help|-h)
      echo "Usage: ./launch_instance.sh [OPTIONS]"
      echo ""
      echo "Options:"
      echo "  --arm, --t4g     Launch ARM64 Graviton2 instance (t4g.micro)"
      echo "  --t3-small       Launch 2GB RAM Intel instance (t3.small)"
      echo "  --help, -h       Show this help message"
      exit 0
      ;;
  esac
done

echo "=================================================================="
echo "  🚀 Launching EC2 Micro Instance for Student_LeaderBoard"
echo "  Region:        $REGION"
echo "  Instance Type: $INSTANCE_TYPE"
echo "=================================================================="

if [[ ! -f "$LOCAL_ENV_FILE" ]]; then
  echo "Error: Local .env file not found at $LOCAL_ENV_FILE"
  exit 1
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "Error: AWS CLI is not installed or not in PATH."
  exit 1
fi

aws sts get-caller-identity >/dev/null 2>&1 || {
  echo "Error: AWS credentials not configured or expired. Run 'aws configure' or 'aws login'."
  exit 1
}

ARCH="amd64"
if [[ "$INSTANCE_TYPE" =~ ^t4g ]]; then
  ARCH="arm64"
fi

# 1. Ensure Default VPC exists
echo -e "\n[1/7] Checking Default VPC in $REGION..."
VPC_ID=$(aws ec2 describe-vpcs --region "$REGION" --filters "Name=isDefault,Values=true" --query "Vpcs[0].VpcId" --output text 2>/dev/null || true)
if [[ "$VPC_ID" == "None" || -z "$VPC_ID" ]]; then
  echo "Creating default VPC in $REGION..."
  VPC_ID=$(aws ec2 create-default-vpc --region "$REGION" --query "Vpc.VpcId" --output text)
fi
echo "✓ Default VPC ID: $VPC_ID"

# 2. Configure Security Group
SG_NAME="student-leaderboard-micro-sg"
echo -e "\n[2/7] Configuring Security Group '$SG_NAME'..."
SG_ID=$(aws ec2 describe-security-groups --region "$REGION" --filters "Name=group-name,Values=$SG_NAME" "Name=vpc-id,Values=$VPC_ID" --query "SecurityGroups[0].GroupId" --output text 2>/dev/null || true)

if [[ "$SG_ID" == "None" || -z "$SG_ID" ]]; then
  SG_ID=$(aws ec2 create-security-group \
    --group-name "$SG_NAME" \
    --description "Security group for Student_LeaderBoard micro production deployment" \
    --vpc-id "$VPC_ID" \
    --region "$REGION" \
    --query "GroupId" --output text)

  aws ec2 authorize-security-group-ingress \
    --group-id "$SG_ID" \
    --protocol tcp \
    --port 22 \
    --cidr 0.0.0.0/0 \
    --region "$REGION" >/dev/null
  echo "✓ Created security group $SG_ID (SSH port 22 only)"
else
  echo "✓ Using existing security group: $SG_ID"
fi

# 3. Ensure Key Pair
echo -e "\n[3/7] Configuring SSH Key Pair..."
KEY_EXISTS_AWS=$(aws ec2 describe-key-pairs --region "$REGION" --filters "Name=key-name,Values=$KEY_NAME" --query "KeyPairs[0].KeyName" --output text 2>/dev/null || true)

if [[ ! -f "$KEY_FILE" ]]; then
  if [[ "$KEY_EXISTS_AWS" != "None" && -n "$KEY_EXISTS_AWS" ]]; then
    KEY_NAME="student-leaderboard-key-$(date +%s)"
    KEY_FILE="$SCRIPT_DIR/${KEY_NAME}.pem"
  fi
  echo "Creating new key pair '$KEY_NAME'..."
  aws ec2 create-key-pair --key-name "$KEY_NAME" --region "$REGION" --query 'KeyMaterial' --output text > "$KEY_FILE"
  chmod 400 "$KEY_FILE"
  echo "✓ Saved private key to: $KEY_FILE"
else
  if [[ "$KEY_EXISTS_AWS" == "None" || -z "$KEY_EXISTS_AWS" ]]; then
    KEY_NAME="student-leaderboard-key-$(date +%s)"
    KEY_FILE="$SCRIPT_DIR/${KEY_NAME}.pem"
    echo "Creating new key pair '$KEY_NAME'..."
    aws ec2 create-key-pair --key-name "$KEY_NAME" --region "$REGION" --query 'KeyMaterial' --output text > "$KEY_FILE"
    chmod 400 "$KEY_FILE"
    echo "✓ Saved private key to: $KEY_FILE"
  else
    echo "✓ Using existing local key: $KEY_FILE"
  fi
fi

# 4. Find Latest Official Ubuntu 24.04 LTS AMI
echo -e "\n[4/7] Finding latest Ubuntu 24.04 LTS ($ARCH) AMI..."
AMI_ID=$(aws ec2 describe-images --region "$REGION" \
  --owners 099720109477 \
  --filters "Name=name,Values=ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-$ARCH-server-*" \
  --query 'sort_by(Images, &CreationDate)[-1].ImageId' --output text)
echo "✓ AMI ID: $AMI_ID"

# 5. Launch Instance
echo -e "\n[5/7] Launching $INSTANCE_TYPE instance..."
INSTANCE_ID=$(aws ec2 run-instances \
  --image-id "$AMI_ID" \
  --instance-type "$INSTANCE_TYPE" \
  --key-name "$KEY_NAME" \
  --security-group-ids "$SG_ID" \
  --user-data "file://$USER_DATA_FILE" \
  --block-device-mappings '[{"DeviceName":"/dev/sda1","Ebs":{"VolumeSize":15,"VolumeType":"gp3"}}]' \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=Student_LeaderBoard-v1}]' \
  --region "$REGION" \
  --query 'Instances[0].InstanceId' --output text)
echo "✓ Instance launched: $INSTANCE_ID"

echo "Waiting for instance to enter running state..."
aws ec2 wait instance-running --instance-ids "$INSTANCE_ID" --region "$REGION"

PUBLIC_IP=$(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --region "$REGION" --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)

cat << EOF > "$ENV_FILE"
INSTANCE_ID="$INSTANCE_ID"
REGION="$REGION"
KEY_NAME="$KEY_NAME"
KEY_FILE="$KEY_FILE"
INSTANCE_TYPE="$INSTANCE_TYPE"
PUBLIC_IP="$PUBLIC_IP"
SERVICE_NAME="student-leaderboard"
EOF

echo "=================================================================="
echo "  🚀 Instance is Running!"
echo "  Instance ID: $INSTANCE_ID"
echo "  Public IP:   $PUBLIC_IP"
echo "=================================================================="

# 6. Wait for Base Cloud-Init Bootstrap
echo -e "\n[6/7] Waiting for base OS/database/runtime bootstrap..."
SSH_OPTS=(-n -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=5 -o LogLevel=ERROR -i "$KEY_FILE")
SSH_PIPE_OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=5 -o LogLevel=ERROR -i "$KEY_FILE")

BOOTSTRAP_DONE=0
for ((i=1; i<=60; i++)); do
  echo -ne "  [Attempt $i/60] Waiting for BASE_BOOTSTRAP_COMPLETE...\r"
  if ssh "${SSH_OPTS[@]}" "ubuntu@$PUBLIC_IP" 'test -f /home/ubuntu/BASE_BOOTSTRAP_COMPLETE' 2>/dev/null; then
    BOOTSTRAP_DONE=1
    echo ""
    break
  fi
  sleep 5
done

if [[ "$BOOTSTRAP_DONE" -ne 1 ]]; then
  echo -e "\nError: Base bootstrap did not finish in time. Check /var/log/app_bootstrap.log via SSH."
  exit 1
fi
echo "✓ Base bootstrap finished."

# 7. Upload repository archive + sanitized production .env, build SPA, migrate DB, start services
echo -e "\n[7/7] Deploying application code, production .env, and Cloudflare tunnel..."
ssh "${SSH_OPTS[@]}" "ubuntu@$PUBLIC_IP" 'rm -rf /home/ubuntu/Student_LeaderBoard && mkdir -p /home/ubuntu/Student_LeaderBoard/backend/logs /home/ubuntu/Student_LeaderBoard/backend/uploads'
git -C "$REPO_ROOT" archive --format=tar.gz HEAD | ssh "${SSH_PIPE_OPTS[@]}" "ubuntu@$PUBLIC_IP" 'tar -xzf - -C /home/ubuntu/Student_LeaderBoard'

TMP_EC2_ENV=$(mktemp)
chmod 600 "$TMP_EC2_ENV"
python3 - "$LOCAL_ENV_FILE" "$TMP_EC2_ENV" << 'PYEOF'
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
lines = src.read_text(encoding="utf-8").splitlines()

kv = {}
for line in lines:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        continue
    k, v = stripped.split("=", 1)
    kv[k.strip()] = v.strip()

pg_user = kv.get("POSTGRES_USER", "postgres")
pg_pass = kv.get("POSTGRES_PASSWORD", "postgres")
pg_db = kv.get("POSTGRES_DB", "student_leaderboard_prod")

overrides = {
    "ENVIRONMENT": "production",
    "DEBUG": "false",
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "DATABASE_URL": f"postgresql+asyncpg://{pg_user}:{pg_pass}@localhost:5432/{pg_db}",
    "REDIS_HOST": "localhost",
    "REDIS_PORT": "6379",
    "REDIS_URL": "redis://localhost:6379/0",
}

seen = set()
out_lines = []
for line in lines:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        out_lines.append(line)
        continue
    k = stripped.split("=", 1)[0].strip()
    if k in overrides:
        out_lines.append(f"{k}={overrides[k]}")
        seen.add(k)
    else:
        out_lines.append(line)

for k, v in overrides.items():
    if k not in seen:
        out_lines.append(f"{k}={v}")

dst.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
PYEOF

scp "${SSH_PIPE_OPTS[@]}" "$TMP_EC2_ENV" "ubuntu@$PUBLIC_IP:/home/ubuntu/Student_LeaderBoard/.env" >/dev/null
ssh "${SSH_OPTS[@]}" "ubuntu@$PUBLIC_IP" 'chmod 600 /home/ubuntu/Student_LeaderBoard/.env'

ssh "${SSH_PIPE_OPTS[@]}" "ubuntu@$PUBLIC_IP" bash -s << 'REMOTE_EOF'
set -euo pipefail
APP_DIR="/home/ubuntu/Student_LeaderBoard"

echo "Installing backend Python dependencies with uv..."
cd "$APP_DIR/backend"
/usr/local/bin/uv venv .venv --python 3.12
/usr/local/bin/uv pip install --no-cache -r pyproject.toml
/usr/local/bin/uv cache clean || true

echo "Building frontend SPA..."
cd "$APP_DIR/frontend"
npm ci --no-audit --no-fund
ENVIRONMENT=production NODE_OPTIONS="--max-old-space-size=768" npm run build
rm -rf "$APP_DIR/frontend/node_modules"
npm cache clean --force || true

echo "Provisioning PostgreSQL database and running Alembic migrations..."
set -a
source "$APP_DIR/.env"
set +a

PG_USER="${POSTGRES_USER:-postgres}"
PG_PASS="${POSTGRES_PASSWORD:-postgres}"
PG_DB="${POSTGRES_DB:-student_leaderboard_prod}"

sudo -u postgres psql -v ON_ERROR_STOP=1 << SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '$PG_USER') THEN
    CREATE ROLE "$PG_USER" WITH LOGIN PASSWORD '$PG_PASS';
  ELSE
    ALTER ROLE "$PG_USER" WITH LOGIN PASSWORD '$PG_PASS';
  END IF;
END
\$\$;
SQL

if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='$PG_DB'" | grep -q 1; then
  sudo -u postgres createdb -O "$PG_USER" "$PG_DB"
fi

cd "$APP_DIR/backend"
./.venv/bin/alembic upgrade head

echo "Configuring systemd units..."
sudo touch /var/log/cloudflared.log
sudo chmod 666 /var/log/cloudflared.log

sudo tee /etc/systemd/system/student-leaderboard-app.service > /dev/null << 'EOF'
[Unit]
Description=Student_LeaderBoard Production Application Service
After=network.target postgresql.service redis-server.service
Wants=postgresql.service redis-server.service
ConditionPathExists=/home/ubuntu/Student_LeaderBoard/.env

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/Student_LeaderBoard/backend
ExecStart=/home/ubuntu/Student_LeaderBoard/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=always
RestartSec=3
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo tee /etc/systemd/system/student-leaderboard-tunnel.service > /dev/null << 'EOF'
[Unit]
Description=Cloudflare Quick Tunnel for Student_LeaderBoard
After=network-online.target student-leaderboard-app.service
Wants=network-online.target student-leaderboard-app.service

[Service]
Type=simple
User=ubuntu
ExecStart=/usr/local/bin/cloudflared tunnel --url http://127.0.0.1:8000 --logfile /var/log/cloudflared.log
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable student-leaderboard-app.service student-leaderboard-tunnel.service
sudo systemctl restart student-leaderboard-app.service student-leaderboard-tunnel.service

sleep 4
curl -sf http://127.0.0.1:8000/health >/dev/null
touch /home/ubuntu/BOOTSTRAP_COMPLETE
REMOTE_EOF

echo "✓ Application deployed and healthy!"

TUNNEL_URL=""
for ((i=1; i<=20; i++)); do
  TUNNEL_URL=$(ssh "${SSH_OPTS[@]}" "ubuntu@$PUBLIC_IP" \
    "grep -o 'https://[-a-zA-Z0-9.]*\.trycloudflare\.com' /var/log/cloudflared.log 2>/dev/null | tail -n 1" || true)
  if [[ -n "$TUNNEL_URL" ]]; then
    ssh "${SSH_OPTS[@]}" "ubuntu@$PUBLIC_IP" "echo '$TUNNEL_URL' > /home/ubuntu/TUNNEL_URL.txt" || true
    break
  fi
  sleep 2
done

if [[ -n "$TUNNEL_URL" ]]; then
  echo -e "\n=================================================================="
  echo "  📱 LIVE HTTPS PRODUCTION URL:"
  echo "  👉 $TUNNEL_URL"
  echo "=================================================================="
else
  echo -e "\nNotice: Tunnel is still initializing. Check anytime with: ./manage_ec2.sh url"
fi
