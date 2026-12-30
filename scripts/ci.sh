#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
uv sync --locked
source .venv/bin/activate

yamllint --strict ansible .github/workflows
ansible-lint --offline ansible/
export ANSIBLE_HOST_PATTERN_MISMATCH=error
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --syntax-check
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --list-hosts
