#!/bin/bash
# setup_ssh_keys.sh - Generate local SSH key pair, scan inventory host keys, and configure VMs for passwordless root access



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
# 3. Password handling: per-IP or global fallback
# --------------------------------------------------
# The backend sets SSH_PASSWORD_<ip> (with dots replaced by underscores) for
# each VM. A global SSH_PASSWORD is used as a fallback for any VM that does
# not have its own env var set.
# If neither is set and we are running interactively, prompt the user once.

if [ -z "$SSH_PASSWORD" ] && [ -t 0 ]; then
    read -sp "🔑 Enter root password for VMs (press Enter if passwordless SSH is already set up): " SSH_PASSWORD
    echo ""
fi

# Sudo user: each VM can have its own login username (e.g. control plane uses
# 'cp', worker1 uses 'w1', worker2 uses 'w2' — they are NOT all the same).
# Resolution order per VM, most specific first:
#   1. SSH_SUDO_USER_<ip with dots→underscores>   e.g. SSH_SUDO_USER_10_110_188_91=cp
#   2. SSH_SUDO_USER (global fallback)
#   3. 'cp' (default, kept for backwards compatibility)
# The per-IP vars are resolved inside the main loop below, once IP is known.
SSH_SUDO_USER_DEFAULT="${SSH_SUDO_USER:-cp}"
echo "👤 Default sudo user (used when no per-VM username is set): '${SSH_SUDO_USER_DEFAULT}'"
echo "   Set SSH_SUDO_USER_<ip_with_underscores> (e.g. SSH_SUDO_USER_10_110_188_91=cp) to override per VM."

# --------------------------------------------------
# 4. Perform ssh-keyscan & Deploy SSH Keys to VMs
# --------------------------------------------------
for IP in "${TARGET_IPS[@]}"; do
    echo "=================================================="
    echo "🚀 Configuring SSH access for VM: $IP"
    echo "=================================================="

    # Resolve per-IP password: SSH_PASSWORD_<IP with dots→underscores>
    # Example: 10.110.188.107  →  SSH_PASSWORD_10_110_188_107
    SAFE_IP="${IP//./_}"
    PERIP_VAR="SSH_PASSWORD_${SAFE_IP}"
    VM_PASSWORD="${!PERIP_VAR:-$SSH_PASSWORD}"

    if [ -n "$VM_PASSWORD" ]; then
        echo "🔑 Password received for $IP."
    else
        echo "⚠️  No password provided for $IP (checked: $PERIP_VAR, SSH_PASSWORD)."
        echo "   → Will try passwordless copy (only works if key is already authorized)."
    fi

    # Resolve per-IP sudo username: SSH_SUDO_USER_<IP with dots→underscores>
    # Example: 10.110.188.91 (control plane) → SSH_SUDO_USER_10_110_188_91=cp
    #          10.110.188.107 (worker1)      → SSH_SUDO_USER_10_110_188_107=w1
    #          10.110.188.99  (worker2)      → SSH_SUDO_USER_10_110_188_99=w2
    SUDOUSER_PERIP_VAR="SSH_SUDO_USER_${SAFE_IP}"
    SSH_SUDO_USER="${!SUDOUSER_PERIP_VAR:-$SSH_SUDO_USER_DEFAULT}"
    echo "👤 Sudo user for $IP: '${SSH_SUDO_USER}' (checked: $SUDOUSER_PERIP_VAR, then default '${SSH_SUDO_USER_DEFAULT}')"

    echo "📡 Adding $IP to known_hosts via ssh-keyscan..."
    ssh-keyscan -T 5 -H "$IP" >> "$SSH_DIR/known_hosts" 2>/dev/null || true

    # Read the public key content once
    PUB_KEY_CONTENT="$(cat "$PUB_KEY")"

    COPY_OK=0

    # ──────────────────────────────────────────────────────────────────────────
    # Path 1 — Sudo user available (e.g. SSH_SUDO_USER=cp)
    #   SSH as <sudo_user>@IP  →  sudo su -  →  setup /root/.ssh  →  fix sshd
    # ──────────────────────────────────────────────────────────────────────────
    if [ -n "$SSH_SUDO_USER" ] && [ -n "$VM_PASSWORD" ] && command -v sshpass >/dev/null 2>&1; then
        echo "👤 Step A: Connecting as '${SSH_SUDO_USER}@${IP}' and switching to root via sudo..."

        REMOTE_OUT="$(sshpass -p "$VM_PASSWORD" ssh \
            -o StrictHostKeyChecking=no \
            -o ConnectTimeout=10 \
            -o PasswordAuthentication=yes \
            "${SSH_SUDO_USER}@${IP}" \
            "sudo -S bash -s" <<REMOTE_SCRIPT 2>&1)"
${VM_PASSWORD}
# ----- running as root on ${IP} -----
# NOTE: the line above (the sudo password) is consumed by "sudo -S" before
# bash -s starts reading its script from this same stdin stream. Do not
# pipe the password in via a separate "echo | sudo -S" — that breaks stdin
# forwarding for the heredoc (echo never reads stdin, so the script after
# it never reaches bash -s, and the whole block silently no-ops while still
# reporting success).

# Create root's SSH directory if it doesn't exist
mkdir -p /root/.ssh
chmod 700 /root/.ssh

# Copy your public key to root's authorized_keys
echo '${PUB_KEY_CONTENT}' >> /root/.ssh/authorized_keys
sort -u /root/.ssh/authorized_keys -o /root/.ssh/authorized_keys
chmod 600 /root/.ssh/authorized_keys

# Fix sshd_config so root can log in via key (and password during setup)
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/'         /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config

# Also write an explicit drop-in override. On Ubuntu, files under
# sshd_config.d/ (e.g. 50-cloud-init.conf) are Include'd ahead of the rest
# of sshd_config and can silently out-rank the sed above. A lexically later
# file name wins for directives it repeats, so 99- guarantees this applies.
mkdir -p /etc/ssh/sshd_config.d
printf 'PermitRootLogin yes\nPasswordAuthentication yes\n' > /etc/ssh/sshd_config.d/99-bootstrap-override.conf

# Restart SSH service
if systemctl is-active --quiet ssh 2>/dev/null || systemctl list-unit-files | grep -q '^ssh\.service'; then
    systemctl restart ssh
else
    systemctl restart sshd
fi

echo "BOOTSTRAP_REMOTE_SCRIPT_OK"
REMOTE_SCRIPT

        echo "$REMOTE_OUT"

        # Trust the sentinel line, not just the SSH exit code: a broken
        # stdin pipe (see NOTE above) can make bash -s run an empty script
        # and still exit 0, which would otherwise look like success.
        if echo "$REMOTE_OUT" | grep -q "BOOTSTRAP_REMOTE_SCRIPT_OK"; then
            COPY_OK=1
            echo "   ✅ Key injected and sshd_config fixed via sudo on $IP."
        else
            echo "   ⚠️  sudo approach failed or produced no confirmed output — falling back to direct root login..."
        fi
    fi

    # ──────────────────────────────────────────────────────────────────────────
    # Path 2 — Direct root login with password (fallback / no sudo user set)
    # ──────────────────────────────────────────────────────────────────────────
    if [ "$COPY_OK" -eq 0 ] && [ -n "$VM_PASSWORD" ] && command -v sshpass >/dev/null 2>&1; then
        echo "📋 Step B: Copying SSH public key directly to root@$IP..."

        # Attempt 1: ssh-copy-id as root
        sshpass -p "$VM_PASSWORD" ssh-copy-id \
            -o StrictHostKeyChecking=no \
            -o ConnectTimeout=10 \
            -o PasswordAuthentication=yes \
            -o PreferredAuthentications=password \
            "root@$IP" 2>&1 \
        && COPY_OK=1 || {
            echo "   ssh-copy-id failed — trying manual key injection as root..."
            # Attempt 2: manual pipe as root
            echo "$PUB_KEY_CONTENT" | sshpass -p "$VM_PASSWORD" ssh \
                -o StrictHostKeyChecking=no \
                -o ConnectTimeout=10 \
                -o PasswordAuthentication=yes \
                -o PreferredAuthentications=password \
                "root@$IP" \
                "mkdir -p /root/.ssh && chmod 700 /root/.ssh && cat >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys" 2>&1 \
            && COPY_OK=1 || echo "   ❌ Direct root injection failed for $IP."
        }

        # Also fix sshd_config if we got in as root
        if [ "$COPY_OK" -eq 1 ]; then
            echo "   ⚙️  Fixing sshd_config on $IP..."
            sshpass -p "$VM_PASSWORD" ssh \
                -o StrictHostKeyChecking=no -o ConnectTimeout=10 \
                -o PasswordAuthentication=yes \
                "root@$IP" "
                    sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/'         /etc/ssh/sshd_config
                    sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
                    mkdir -p /etc/ssh/sshd_config.d
                    printf 'PermitRootLogin yes\nPasswordAuthentication yes\n' > /etc/ssh/sshd_config.d/99-bootstrap-override.conf
                    if systemctl is-active --quiet ssh 2>/dev/null || systemctl list-unit-files | grep -q '^ssh\.service'; then
                        systemctl restart ssh
                    else
                        systemctl restart sshd
                    fi
                " 2>&1 && echo "   ✅ sshd_config updated on $IP." || echo "   ⚠️  sshd_config update failed."
        fi
    fi

    # ──────────────────────────────────────────────────────────────────────────
    # Path 3 — No password: try BatchMode (key already installed from before)
    # ──────────────────────────────────────────────────────────────────────────
    if [ "$COPY_OK" -eq 0 ] && [ -z "$VM_PASSWORD" ]; then
        echo "📋 Step B: No password — trying passwordless ssh-copy-id for $IP..."
        ssh-copy-id -o StrictHostKeyChecking=no -o ConnectTimeout=10 -o BatchMode=yes "root@$IP" 2>&1 \
        && COPY_OK=1 || {
            echo "$PUB_KEY_CONTENT" | ssh \
                -o StrictHostKeyChecking=no -o ConnectTimeout=10 -o BatchMode=yes \
                "root@$IP" \
                "mkdir -p /root/.ssh && chmod 700 /root/.ssh && cat >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys" 2>&1 \
            && COPY_OK=1 || true
        }
    fi

    # ── Result ────────────────────────────────────────────────────────────────
    if [ "$COPY_OK" -eq 1 ]; then
        echo "✅ SSH public key successfully installed on $IP"

        # Short pause to let sshd fully restart before Ansible connects
        sleep 2

        # Verify key-based login works
        echo "   🔍 Verifying key-based login to root@$IP..."
        ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 -o BatchMode=yes \
            "root@$IP" "echo ok" 2>&1 \
        && echo "   ✅ Passwordless root login confirmed!" \
        || echo "   ⚠️  Key login not yet working — sshd may still be restarting."
    else
        echo "❌ Could not install SSH key on $IP."
        if [ -z "$VM_PASSWORD" ]; then
            echo "   ➡  Fill the Password field next to $IP in the Bootstrap UI and re-run."
        elif [ -z "$SSH_SUDO_USER" ]; then
            echo "   ➡  Root password login is likely blocked (PermitRootLogin prohibit-password)."
            echo "   ➡  Set 'Sudo Username' in the Bootstrap UI (e.g. cp, ubuntu) and re-run."
        else
            echo "   ➡  Verify the password and that '$SSH_SUDO_USER' has sudo privileges on $IP."
        fi
    fi

    echo ""
done

echo "=================================================="
echo "🎉 SSH Key Setup Completed!"
echo "=================================================="