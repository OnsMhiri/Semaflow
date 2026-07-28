#!/bin/bash
# setup_ssh_keys.sh - Generate local SSH key pair, scan inventory host keys, and configure VMs for passwordless root access

set -e

echo "=================================================="
echo "🔑 SSH Key Setup & VM Bootstrap Script"
echo "=================================================="
echo ""

# --------------------------------------------------
# 1. Generate SSH Key on PC (if missing)
# --------------------------------------------------
SSH_DIR="$HOME/.ssh"
SSH_KEY="$SSH_DIR/id_rsa"
PUB_KEY="$SSH_DIR/id_rsa.pub"

mkdir -p "$SSH_DIR"
chmod 700 "$SSH_DIR"

if [ ! -f "$SSH_KEY" ]; then
    echo "⚡ SSH key not found on PC. Generating new 4096-bit RSA key pair..."
    ssh-keygen -t rsa -b 4096 -N "" -f "$SSH_KEY"
    echo "✅ SSH key generated at $SSH_KEY"
else
    echo "✅ Existing SSH key found at $SSH_KEY"
fi

echo ""
echo "--- Your Public Key (PC) ---"
cat "$PUB_KEY"
echo "----------------------------"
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
    echo "⚠️ No target IPs found automatically in inventory."
    read -p "Enter VM IP addresses separated by space (e.g. 10.110.188.126 10.110.188.131): " -a TARGET_IPS 2>/dev/null || true
fi

if [ ${#TARGET_IPS[@]} -eq 0 ]; then
    echo "❌ No target IPs provided. Exiting."
    exit 1
fi

echo "🎯 Target VMs from Inventory: ${TARGET_IPS[*]}"
echo ""

# --------------------------------------------------
# 3. Password handling for non-interactive / interactive execution
# --------------------------------------------------
if [ -z "$SSH_PASSWORD" ] && [ -t 0 ]; then
    read -sp "🔑 Enter root password for VMs (press Enter if passwordless SSH is already set up): " SSH_PASSWORD
    echo ""
fi

# --------------------------------------------------
# 4. Perform ssh-keyscan & Deploy SSH Keys to VMs
# --------------------------------------------------
for IP in "${TARGET_IPS[@]}"; do
    echo "=================================================="
    echo "🚀 Configuring SSH access for VM: $IP"
    echo "=================================================="

    echo "📡 Adding $IP to known_hosts via ssh-keyscan..."
    ssh-keyscan -H "$IP" >> "$SSH_DIR/known_hosts" 2>/dev/null || true

    echo "📋 Step A: Copying SSH key to root@$IP..."
    if [ -n "$SSH_PASSWORD" ] && command -v sshpass >/dev/null 2>&1; then
        sshpass -p "$SSH_PASSWORD" ssh-copy-id -o StrictHostKeyChecking=no "root@$IP" 2>/dev/null || {
            cat "$PUB_KEY" | sshpass -p "$SSH_PASSWORD" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 "root@$IP" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" 2>/dev/null || true
        }
        echo "⚙️ Step B: Setting permissions & updating sshd_config on VM ($IP)..."
        sshpass -p "$SSH_PASSWORD" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 "root@$IP" "
            chmod 700 /root/.ssh
            if [ -f /root/.ssh/authorized_keys ]; then
                chmod 600 /root/.ssh/authorized_keys
            fi
            sudo sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
            sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
            if systemctl is-active --quiet ssh 2>/dev/null || systemctl list-unit-files | grep -q '^ssh\.service'; then
                sudo systemctl restart ssh
            else
                sudo systemctl restart sshd
            fi
        " 2>/dev/null && echo "✅ Successfully configured SSH permissions on $IP" || echo "ℹ️ Completed SSH update step for $IP"
    else
        if command -v ssh-copy-id >/dev/null 2>&1; then
            ssh-copy-id -o StrictHostKeyChecking=no "root@$IP" 2>/dev/null || {
                cat "$PUB_KEY" | ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 "root@$IP" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" 2>/dev/null || true
            }
        else
            cat "$PUB_KEY" | ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 "root@$IP" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" 2>/dev/null || true
        fi
        echo "⚙️ Step B: Setting permissions & updating sshd_config on VM ($IP)..."
        ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 "root@$IP" "
            chmod 700 /root/.ssh
            if [ -f /root/.ssh/authorized_keys ]; then
                chmod 600 /root/.ssh/authorized_keys
            fi
            sudo sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config
            sudo sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
            if systemctl is-active --quiet ssh 2>/dev/null || systemctl list-unit-files | grep -q '^ssh\.service'; then
                sudo systemctl restart ssh
            else
                sudo systemctl restart sshd
            fi
        " 2>/dev/null && echo "✅ Successfully configured SSH permissions on $IP" || echo "ℹ️ Completed SSH update step for $IP"
    fi

    echo ""
done

echo "=================================================="
echo "🎉 SSH Key Setup Completed!"
echo "=================================================="
