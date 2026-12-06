#!/usr/bin/env bash
# ==============================================================================
# Student_LeaderBoard - EC2 Cost & Lifecycle Management Helper
# Commands: status, url, restart-backend, ssh, stop, start, logs, terminate
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.ec2_instance_info.env"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

if [[ ! -f "$ENV_FILE" ]]; then
  echo -e "${YELLOW}Error: Instance configuration file not found at $ENV_FILE${NC}"
  echo "Please run ./launch_instance.sh first to launch an instance."
  exit 1
fi

source "$ENV_FILE"
ACTION="${1:-status}"
SSH_OPTS=(-n -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -i "$KEY_FILE")
SSH_INTERACTIVE_OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -i "$KEY_FILE")

get_state() {
  aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --region "$REGION" \
    --query 'Reservations[0].Instances[0].State.Name' --output text 2>/dev/null || echo "not-found"
}

get_public_ip() {
  aws ec2 describe-instances --instance-ids "$INSTANCE_ID" --region "$REGION" \
    --query 'Reservations[0].Instances[0].PublicIpAddress' --output text 2>/dev/null || echo ""
}

case "$ACTION" in
  status)
    STATE=$(get_state)
    IP=$(get_public_ip)
    echo -e "${BOLD}Instance Status for Student_LeaderBoard:${NC}"
    echo -e "  ID:     ${CYAN}$INSTANCE_ID${NC}"
    echo -e "  Region: ${CYAN}$REGION${NC}"
    echo -e "  Type:   ${CYAN}$INSTANCE_TYPE${NC}"
    if [[ "$STATE" == "running" ]]; then
      echo -e "  State:  ${GREEN}${BOLD}$STATE${NC}"
      echo -e "  IP:     ${GREEN}$IP${NC}"
      URL=$(ssh "${SSH_OPTS[@]}" -o ConnectTimeout=4 "ubuntu@$IP" \
        "grep -o 'https://[-a-zA-Z0-9.]*\.trycloudflare\.com' /var/log/cloudflared.log 2>/dev/null | tail -n 1" || true)
      if [[ -n "$URL" ]]; then
        echo -e "  Tunnel: ${CYAN}${BOLD}$URL${NC}"
      fi
    else
      echo -e "  State:  ${YELLOW}${BOLD}$STATE${NC} (Compute billing paused: \$0.00/hr)"
    fi
    ;;

  url)
    STATE=$(get_state)
    if [[ "$STATE" != "running" ]]; then
      echo -e "${YELLOW}Instance is currently $STATE. Run './manage_ec2.sh start' first.${NC}"
      exit 1
    fi
    IP=$(get_public_ip)
    echo "Querying live tunnel URL from instance..."
    URL=$(ssh "${SSH_OPTS[@]}" -o ConnectTimeout=6 "ubuntu@$IP" \
      "grep -o 'https://[-a-zA-Z0-9.]*\.trycloudflare\.com' /var/log/cloudflared.log | tail -n 1 2>/dev/null" || true)
    if [[ -n "$URL" ]]; then
      echo -e "  📱 ${BOLD}${GREEN}LIVE HTTPS URL:${NC} ${CYAN}${BOLD}$URL${NC}"
    else
      echo "Could not fetch URL. Make sure ${SERVICE_NAME}-tunnel.service is running."
    fi
    ;;

  restart-backend|reload)
    STATE=$(get_state)
    if [[ "$STATE" != "running" ]]; then
      echo -e "${YELLOW}Instance is currently $STATE. Run './manage_ec2.sh start' first.${NC}"
      exit 1
    fi
    IP=$(get_public_ip)
    echo -e "${BLUE}Restarting application service (${SERVICE_NAME}-app.service)...${NC}"
    ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
      "sudo systemctl restart ${SERVICE_NAME}-app.service"

    echo "Waiting 4 seconds for service initialization..."
    sleep 4

    HEALTH=$(ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
      "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/health 2>/dev/null || echo '000'" || true)

    if [[ "$HEALTH" == "200" ]]; then
      echo -e "${GREEN}✓ Backend restarted successfully (HTTP $HEALTH)!${NC}"
      URL=$(ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
        "grep -o 'https://[-a-zA-Z0-9.]*\.trycloudflare\.com' /var/log/cloudflared.log | tail -n 1 2>/dev/null" || true)
      echo -e "  📱 Live HTTPS URL (unchanged): ${CYAN}${BOLD}$URL${NC}"
    else
      echo -e "${YELLOW}Warning: Backend returned HTTP $HEALTH. Check logs with: ./manage_ec2.sh logs${NC}"
    fi
    ;;

  logs)
    STATE=$(get_state)
    if [[ "$STATE" != "running" ]]; then
      echo "Instance is not running."
      exit 1
    fi
    IP=$(get_public_ip)
    echo -e "${BOLD}--- Application Logs (${SERVICE_NAME}-app.service) ---${NC}"
    ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
      "sudo journalctl -u ${SERVICE_NAME}-app.service -n 40 --no-pager"
    echo -e "\n${BOLD}--- Tunnel Logs (${SERVICE_NAME}-tunnel.service) ---${NC}"
    ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
      "sudo journalctl -u ${SERVICE_NAME}-tunnel.service -n 15 --no-pager"
    ;;

  stop)
    STATE=$(get_state)
    if [[ "$STATE" != "running" ]]; then
      echo "Instance is already $STATE."
      exit 0
    fi
    echo -e "${YELLOW}Stopping EC2 instance $INSTANCE_ID...${NC}"
    aws ec2 stop-instances --instance-ids "$INSTANCE_ID" --region "$REGION" >/dev/null
    echo "Waiting for instance to stop..."
    aws ec2 wait instance-stopped --instance-ids "$INSTANCE_ID" --region "$REGION"
    echo -e "${GREEN}✓ Instance stopped. Compute billing paused (\$0.00/hr).${NC}"
    ;;

  start)
    STATE=$(get_state)
    if [[ "$STATE" == "running" ]]; then
      echo "Instance is already running."
    else
      echo -e "${BLUE}Starting EC2 instance $INSTANCE_ID...${NC}"
      aws ec2 start-instances --instance-ids "$INSTANCE_ID" --region "$REGION" >/dev/null
      echo "Waiting for instance to enter running state..."
      aws ec2 wait instance-running --instance-ids "$INSTANCE_ID" --region "$REGION"
    fi

    IP=$(get_public_ip)
    echo -e "✓ Instance running at Public IP: ${GREEN}${BOLD}$IP${NC}"
    sed -i "s/^PUBLIC_IP=.*/PUBLIC_IP=\"$IP\"/" "$ENV_FILE" 2>/dev/null || true

    echo "Ensuring database, app, and Cloudflare tunnel services are running..."
    ssh "${SSH_OPTS[@]}" -o ConnectTimeout=10 "ubuntu@$IP" \
      "sudo systemctl start postgresql redis-server ${SERVICE_NAME}-app.service && sudo systemctl restart ${SERVICE_NAME}-tunnel.service" || true

    echo "Fetching live HTTPS URL..."
    for i in {1..15}; do
      URL=$(ssh "${SSH_OPTS[@]}" -o ConnectTimeout=5 "ubuntu@$IP" \
        "grep -o 'https://[-a-zA-Z0-9.]*\.trycloudflare\.com' /var/log/cloudflared.log | tail -n 1 2>/dev/null" || true)
      if [[ -n "$URL" ]]; then
        echo -e "\n  📱 ${BOLD}${GREEN}LIVE HTTPS URL:${NC} ${CYAN}${BOLD}$URL${NC}\n"
        ssh "${SSH_OPTS[@]}" "ubuntu@$IP" \
          "echo '$URL' > /home/ubuntu/TUNNEL_URL.txt" 2>/dev/null || true
        break
      fi
      sleep 2
    done
    ;;

  ssh)
    IP=$(get_public_ip)
    exec ssh "${SSH_INTERACTIVE_OPTS[@]}" "ubuntu@$IP"
    ;;

  terminate)
    echo -e "${YELLOW}${BOLD}WARNING: This will permanently terminate EC2 instance $INSTANCE_ID!${NC}"
    read -rp "Type 'yes' to proceed: " CONFIRM
    if [[ "$CONFIRM" == "yes" ]]; then
      aws ec2 terminate-instances --instance-ids "$INSTANCE_ID" --region "$REGION" >/dev/null
      echo -e "${GREEN}✓ Instance terminated.${NC}"
      rm -f "$ENV_FILE"
    fi
    ;;

  *)
    echo "Usage: ./manage_ec2.sh {status|url|restart-backend|logs|stop|start|ssh|terminate}"
    exit 1
    ;;
esac
