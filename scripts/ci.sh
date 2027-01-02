#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
uv sync --locked
export PATH="$PWD/.venv/bin:$PATH"

yamllint --strict ansible .github kubernetes
actionlint
shellcheck scripts/*.sh
ansible-lint --offline ansible/
export ANSIBLE_HOST_PATTERN_MISMATCH=error
ruff check scripts tests
ruff format --check scripts tests
ty check scripts tests
python -m pytest -q tests
for playbook in ansible/ci-user.yml ansible/verify.yml ansible/ubuntu.yml ansible/k3s.yml ansible/tailscale.yml; do
  ansible-playbook -i ansible/inventory/home.yml "$playbook" --syntax-check
  ansible-playbook -i ansible/inventory/home.yml "$playbook" --list-hosts
done
