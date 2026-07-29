#!/bin/bash

# This script runs SSH setup & Ansible bootstrap with proper configuration
# Run this from WSL/Ubuntu

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/ansible-bootstrap"

echo "🔑 Pre-configuring SSH keys..."
if [ -f "./setup_ssh_keys.sh" ]; then
    ./setup_ssh_keys.sh
else
    echo "⚠️ setup_ssh_keys.sh not found in ansible-bootstrap/. Skipping SSH pre-configuration."
fi

# Set ANSIBLE_CONFIG to explicitly use our config file
export ANSIBLE_CONFIG=$(pwd)/ansible.cfg

echo "🚀 Running Ansible bootstrap playbook..."
ansible-playbook -i ../inventory/hosts.yml site.yml -vv