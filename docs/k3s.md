# Standalone K3s server

I run one K3s server with the default datastore and networking on Ubuntu
24.04 LTS (amd64). This playbook does not join nodes or upgrade a cluster.
The version and SHA-256 digests for the release binary and installer are
in [the role defaults](../ansible/roles/k3s_server/defaults/main.yml).

## Verify the existing node

Run from my Mac on the home network with the SSH agent ready.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/k3s.yml --limit k8s-01 --check
kubectl --context homelab get nodes
```

Without the bootstrap flag, a missing binary fails the play. An existing
installation is always checked without changes, even with the flag set.
The role checks binary ownership, permissions and digest before executing
it, then checks the version, service state and kubeconfig permissions.
It does not read kubeconfig contents. Investigate any mismatch before taking
action. The version pin does not trigger an upgrade.

## Bootstrap a replacement on an empty host

This creates a **new cluster**. It will not recover workloads, credentials,
or data. Restore from a backup instead if the previous state is needed.
Do not use this procedure to add a worker. Verify that the old machine is
offline and the SSH alias and verified host key identify the replacement.

1. Complete the [Ubuntu prerequisites](ubuntu.md), including disabling swap
   at runtime and boot. Provide internet access, sudo and a working SSH key.
2. Check the target and preview the installation from a reviewed main commit.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/k3s.yml --limit k8s-01 --list-hosts
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/k3s.yml --limit k8s-01 --check --ask-become-pass -e k3s_server_bootstrap=true
```

3. Confirm the host is empty. Check mode tests prerequisites without fetching
   artifacts. To install, repeat the second command without `--check`.
   The role verifies both downloads and runs the [K3s installer](https://docs.k3s.io/reference/env-variables)
   with `INSTALL_K3S_SKIP_DOWNLOAD=true`. The server starts immediately.
4. Verify node readiness and system pods locally on the server with
   `sudo k3s kubectl get nodes` and `sudo k3s kubectl get pods -A`.
   Refresh the private Mac kubeconfig before using the new cluster.
   Repeat the verification play and expect zero changes.

## Failure and version changes

A failed bootstrap may leave a binary, unit files or cluster data behind.
The next run refuses to overwrite an incomplete installation. Inspect the
service journal locally and preserve any existing data. Do not run the
uninstaller on a node with data to retain. Reprovision only a confirmed
disposable replacement or follow the [K3s restore procedure](https://docs.k3s.io/datastore/backup-restore).

Review upgrades separately. Check the release notes and backup first.
Update the pin, the release asset digest and the matching tagged install
script digest together. Verify a planned upgrade against the new pin.
