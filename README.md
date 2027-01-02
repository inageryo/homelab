# homelab

I use this repository to manage my single-node K3s cluster at home on Ubuntu
Server 24.04 LTS. I keep it public to share my setup and the decisions behind it.
I maintain it myself and do not accept external pull requests. To report a
vulnerability, follow the [security policy](SECURITY.md).

## Current setup

I use Ansible to manage swap, time synchronization, and unattended updates
on the Ubuntu node. A separate playbook checks SSH, Python, and the K3s
service. I manage SSH authentication with an [opt-in role](docs/ubuntu.md#manage-ssh-authentication-separately).
I use a [separate K3s playbook](docs/k3s.md) to verify the installed release or bootstrap an empty server.
See the [Ubuntu configuration plan](docs/ubuntu.md) for inspection steps,
role boundaries, and recovery procedures.

## Run CI checks locally

Install uv, actionlint, and ShellCheck (on macOS, run
`brew install uv actionlint shellcheck`).
Run the following command from the repository root.
GitHub Actions runs the same checks on pull requests and pushes to `main`.
The job uses a GitHub-hosted runner with read-only access to the repository.
It needs no deployment credentials or connection to the home network.

```sh
bash scripts/ci.sh
```

The script runs `uv sync --locked` to create or update the project virtual
environment in `.venv`. It fails if the lockfile needs to change. uv selects
Python 3.14 from `.python-version` and downloads it if needed.

The script runs yamllint, actionlint, ShellCheck, ansible-lint, Ruff, ty,
pytest, and the Ansible syntax check.
It then lists the playbook targets.
All playbooks should list only `k8s-01`.

Run only the Python tests with `uv run --locked python -m pytest -q tests`.
They use simulated Tailscale peers and a local SSH stub with dummy keys.
Only the manual connectivity workflow verifies real SSH authentication and
remote Python execution on the runner-to-server path. It also checks that
`k3s.service` is running via the same `ansible/verify.yml` used locally.

## Dependency checks

Dependabot checks uv dependencies and GitHub Actions every Monday at 09:00
Japan time. Dependency Review runs on pull requests to `main` and fails on
newly introduced high or critical vulnerabilities reported by GitHub.

## Manage dependencies

Keep Ansible in the project dependencies and validation tools in the
`dev` group. Use `uv add` for runtime packages and `uv add --dev` for
development tools. Commit `pyproject.toml` and `uv.lock` together.
To update a pinned package, change its version in `pyproject.toml`, run
`uv lock`, review the diff, and run `bash scripts/ci.sh`.

## Verify my home server

These commands assume access to my home network and my local SSH alias `k8s-01`.
I load my passphrase-protected key into the SSH agent from an
interactive terminal with `ssh-add -t 1h ~/.ssh/id_ed25519_homelab`.

Run the following checks. They require
no sudo privileges and leave the server configuration unchanged.

```sh
ssh -o BatchMode=yes k8s-01 true
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml
```

Expect `ok=3 changed=0 unreachable=0 failed=0` in the play recap.
To check Kubernetes node readiness separately, run
`kubectl --context homelab get nodes` and look for `Ready`.

I manage [node readiness permissions](docs/node-reader.md) separately from SSH.

## Planned deployment workflow

I prepare the [Tailscale client](docs/tailscale.md) from my Mac before
connecting GitHub Actions to the server. The client playbook does not
register a device, change SSH authentication, or deploy a workflow.

1. Manually start a deployment for an approved commit on `main`. Connect to
   the node over Tailscale using dedicated SSH credentials and preview
   the changes with Ansible.
2. Review the changes, apply the same commit, then verify SSH connectivity,
   the K3s service, and Kubernetes node readiness.

For initial setup or recovery during a VPN outage, run the same playbooks
from the home network.

Keep SSH private keys, kubeconfig files, tokens, plaintext secrets, and
backups out of version control.
