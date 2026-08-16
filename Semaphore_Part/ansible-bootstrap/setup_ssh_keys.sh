#!/bin/bash
# setup_ssh_keys.sh - Automated SSH Key Generator & Remote VM Key Injector
# Prepares target Kubernetes nodes for passwordless root SSH access

set -e

echo "=================================================="
echo "🔑 SSH Key Setup & VM Bootstrap Script"
echo "=================================================="
echo ""

# --------------------------------------------------
# 1. Generate SSH Key on Controller (if missing)
# --------------------------------------------------
SSH_DIR="$HOME/.ssh"
SSH_KEY="$SSH_DIR/id_rsa"
PUB_KEY="$SSH_DIR/id_rsa.pub"

mkdir -p "$SSH_DIR"
chmod 700 "$SSH_DIR"

if [ ! -f "$SSH_KEY" ]; then
    echo "⚡ SSH key not found on controller. Generating new 4096-bit RSA key pair..."
    ssh-keygen -t rsa -b 4096 -N "" -f "$SSH_KEY"
    echo "✅ SSH key generated at $SSH_KEY"
else
    echo "✅ Existing SSH key found at $SSH_KEY"
fi

PUB_KEY_CONTENT="$(cat "$PUB_KEY")"
echo ""

# --------------------------------------------------
# 2. Extract Target VM IPs from Inventory (inventory/hosts.yml)
# --------------------------------------------------
TARGET_IPS=()

if [ "$#" -gt 0 ]; then
    TARGET_IPS=("$@")
else
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    INVENTORY_FILE="$SCRIPT_DIR/inventory/hosts.yml"
    if [ ! -f "$INVENTORY_FILE" ]; then
        INVENTORY_FILE="$SCRIPT_DIR/../inventory/hosts.yml"
    fi

    if [ -f "$INVENTORY_FILE" ]; then
        echo "🔍 Reading target VM IPs dynamically from inventory ($INVENTORY_FILE)..."
        IPS=$(grep "ansible_host:" "$INVENTORY_FILE" | awk '{print $2}' | sort -u)
        for ip in $IPS; do
            TARGET_IPS+=("$ip")
        done
    fi
fi

if [ ${#TARGET_IPS[@]} -eq 0 ]; then
    echo "❌ No target IPs found in inventory."
    exit 1
fi

echo "🎯 Target VMs from Inventory: ${TARGET_IPS[*]}"
echo ""

# --------------------------------------------------
# 3. Resolve Password & User Fallbacks
# --------------------------------------------------
if [ -z "$SSH_PASSWORD" ]; then
    INVENTORY_FILE="$SCRIPT_DIR/../inventory/hosts.yml"
    if [ -f "$INVENTORY_FILE" ]; then
        SSH_PASSWORD=$(grep "ansible_password:" "$INVENTORY_FILE" | grep -v "^[[:space:]]*#" | head -1 | awk '{print $2}' | tr -d '"' | tr -d "'")
    fi
fi

SSH_PASSWORD="${SSH_PASSWORD:-ahmad}"

# --------------------------------------------------
# 4. Perform ssh-keyscan & Deploy SSH Keys to VMs
# --------------------------------------------------
for IP in "${TARGET_IPS[@]}"; do
    echo "=================================================="
    echo "🚀 Configuring SSH access for VM: $IP"
    echo "=================================================="

    echo "📡 Adding $IP to known_hosts via ssh-keyscan..."
    ssh-keyscan -T 5 -H "$IP" >> "$SSH_DIR/known_hosts" 2>/dev/null || true

    # Test key authentication first
    if ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 -o BatchMode=yes "root@$IP" "echo OK" >/dev/null 2>&1; then
        echo "   ✅ Key-based SSH authentication already working for root@$IP"
        continue
    fi

    COPY_OK=0

    # Determine candidate sudo users for initial login
    # Node mapping: controlplane -> cp, worker1 -> w1, worker2 -> w2
    CANDIDATE_USERS=()
    if [[ "$IP" == *"99"* ]]; then
        CANDIDATE_USERS=("cp" "root" "ubuntu" "debian")
    elif [[ "$IP" == *"131"* ]]; then
        CANDIDATE_USERS=("w1" "root" "ubuntu" "debian")
    elif [[ "$IP" == *"132"* ]]; then
        CANDIDATE_USERS=("w2" "root" "ubuntu" "debian")
    else
        CANDIDATE_USERS=("root" "cp" "w1" "w2" "ubuntu" "debian")
    fi

    if command -v sshpass >/dev/null 2>&1; then
        for USER in "${CANDIDATE_USERS[@]}"; do
            echo "👤 Testing password login as '${USER}@${IP}'..."

            if [ "$USER" = "root" ]; then
                REMOTE_CMD="
                    mkdir -p /root/.ssh && chmod 700 /root/.ssh
                    echo '${PUB_KEY_CONTENT}' >> /root/.ssh/authorized_keys
                    sort -u /root/.ssh/authorized_keys -o /root/.ssh/authorized_keys
                    chmod 600 /root/.ssh/authorized_keys
                    sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
                    sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
                    mkdir -p /etc/ssh/sshd_config.d
                    printf 'PermitRootLogin yes\nPasswordAuthentication yes\nPubkeyAuthentication yes\n' > /etc/ssh/sshd_config.d/99-bootstrap-override.conf
                    systemctl restart sshd 2>/dev/null || systemctl restart ssh 2>/dev/null || true
                    echo 'KEY_INJECTED_SUCCESS'
                "
                OUT=$(sshpass -p "$SSH_PASSWORD" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 -o PasswordAuthentication=yes "root@$IP" "$REMOTE_CMD" 2>&1 || true)
            else
                REMOTE_CMD="
${SSH_PASSWORD}
mkdir -p /root/.ssh && chmod 700 /root/.ssh
echo '${PUB_KEY_CONTENT}' >> /root/.ssh/authorized_keys
sort -u /root/.ssh/authorized_keys -o /root/.ssh/authorized_keys
chmod 600 /root/.ssh/authorized_keys
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
mkdir -p /etc/ssh/sshd_config.d
printf 'PermitRootLogin yes\nPasswordAuthentication yes\nPubkeyAuthentication yes\n' > /etc/ssh/sshd_config.d/99-bootstrap-override.conf
systemctl restart sshd 2>/dev/null || systemctl restart ssh 2>/dev/null || true
echo 'KEY_INJECTED_SUCCESS'
"
                OUT=$(sshpass -p "$SSH_PASSWORD" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 -o PasswordAuthentication=yes "${USER}@${IP}" "sudo -S bash -s" <<< "$REMOTE_CMD" 2>&1 || true)
            fi

            if echo "$OUT" | grep -q "KEY_INJECTED_SUCCESS"; then
                echo "   ✅ Key injected & root SSH configured successfully on $IP using user '${USER}'."
                COPY_OK=1
                break
            fi
        done
    fi

    if [ "$COPY_OK" -eq 1 ]; then
        echo "   🎉 SSH setup completed for $IP"
    else
        echo "   ⚠️ Password login attempt finished for $IP."
    fi
done

echo ""
echo "=================================================="
echo "✅ SSH Key Setup completed!"
echo "=================================================="
