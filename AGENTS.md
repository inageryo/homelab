# Homelab

## Ansible

- Use `uv run --locked` for Ansible and `bash scripts/ci.sh` for validation.
- Prefer idempotent built-in modules. Mark read-only commands with
  `changed_when: false`.
- Before applying changes, run `--syntax-check` and `--list-hosts` with
  the intended inventory. Review check-mode output where supported.
- Document a recovery path before changing SSH, networking, or firewall rules.
- After host changes, run `ansible/verify.yml` and check node readiness with
  `kubectl --context homelab get nodes`.

## Public repository and CI/CD

- Use host aliases in tracked files. Keep real network addresses, credentials,
  kubeconfigs, and backups out of commits, logs, and workflow artifacts.
- Run pull request checks on GitHub-hosted runners with read-only repository
  access, no deployment credentials, and no access to the home network.
- Deploy only reviewed commits from `main`. Keep VPN and SSH credentials
  scoped to deployment jobs. Never run untrusted PR code in those jobs.
