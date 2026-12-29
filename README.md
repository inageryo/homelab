# homelab

This repository manages a single-node K3s cluster on Ubuntu Server 24.04 LTS.
The Ansible playbook checks SSH connectivity, Python availability, and the
K3s service. OS provisioning and K3s installation are planned.

## Run CI checks locally

Run these commands from the repository root with Python 3.14.
GitHub Actions runs the same checks on pull requests and pushes to `main`.
The job uses a GitHub-hosted runner with read-only access to the repository.
It needs no deployment credentials or connection to the home network.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt
bash scripts/ci.sh
```

The script runs yamllint, ansible-lint, and the Ansible syntax check.
It then lists the playbook targets.
The inventory should list only `k8s-01`.

## Verify the server

Connect to the home network and configure the SSH alias `k8s-01` on your Mac.
If your key requires a passphrase, load it into the SSH agent from an
interactive terminal with `ssh-add -t 1h ~/.ssh/id_ed25519_homelab`.
Adjust the key path if needed.

With the virtual environment active, run the following checks. They require
no sudo privileges and leave the server configuration unchanged.

```sh
ssh -o BatchMode=yes k8s-01 true
ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml
```

Expect `ok=3 changed=0 unreachable=0 failed=0` in the play recap.
To check Kubernetes node readiness separately, run
`kubectl --context homelab get nodes` and look for `Ready`.

## Planned deployment workflow

1. Manually start a deployment for an approved commit on `main`. Connect to
   the node over Tailscale using dedicated SSH credentials and preview
   the changes with Ansible.
2. Review the changes, apply the same commit, then verify SSH connectivity,
   the K3s service, and Kubernetes node readiness.

For initial setup or recovery during a VPN outage, run the same playbooks
from the home network.

Keep SSH private keys, kubeconfig files, tokens, plaintext secrets, and
backups out of version control.
