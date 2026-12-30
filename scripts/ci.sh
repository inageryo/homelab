#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
uv sync --locked
export PATH="$PWD/.venv/bin:$PATH"

yamllint --strict ansible .github
actionlint
shellcheck scripts/*.sh
ansible-lint --offline ansible/
export ANSIBLE_HOST_PATTERN_MISMATCH=error
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --syntax-check
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml --list-hosts
