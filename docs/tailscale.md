# Prepare the home node for Tailscale

I use my Mac and the existing LAN SSH connection for bootstrap and recovery.
The planned deployment runner will use Tailscale for network access and
ordinary OpenSSH for authentication. My Mac does not need to join the tailnet.

## Install from the LAN

Prerequisites are Ubuntu 24.04, a TUN device, working SSH, sudo, and no
conflicting Tailscale APT source. Keep a second LAN session open. Check
mode only checks the platform, TUN device and package presence.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/tailscale.yml --limit k8s-01 --check
```

After reviewing and merging, run from the updated main branch. Enter the
sudo password only at the terminal prompt.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/tailscale.yml --limit k8s-01 --ask-become-pass
ssh k8s-01 'tailscale version && systemctl is-active tailscaled'
uv run --locked ansible-playbook -i ansible/inventory/home.yml ansible/verify.yml
kubectl --context homelab get nodes
```

The role adds a scoped APT source and verifies the Ubuntu Noble signing key
against a pinned SHA-256 digest. If the digest changes, verify the rotation
with the publisher before changing the pin. Installing the package starts
the daemon. An existing enrolled client can reconnect when started.
The role does not run `tailscale up` or handle enrollment credentials.

## Before connecting the node

Review the [tailnet access policy](https://tailscale.com/docs/features/access-control/grants)
first. Restrict the runner identity to TCP 22 on the home server. Remove or
narrow overlapping broad grants and ACLs that would also permit access.
Keep other tailnet users away from the node unless explicitly authorized.
Do not replace an existing shared policy wholesale.

Enroll interactively only after the policy is ready. Keep login URLs,
addresses, keys and status output private. Do not enable Tailscale SSH,
advertise routes, accept routes or override DNS for this setup.
The [GitHub Action](https://tailscale.com/docs/integrations/github/github-action)
uses an ephemeral runner identity via OIDC for the manual connectivity check.
No PR workflow should be able to acquire that identity.

## Recovery

Use the independent LAN session or physical console. For an enrolled client,
run `sudo tailscale down` to disconnect. Stop the daemon with
`sudo systemctl disable --now tailscaled` and check LAN SSH and node readiness.
To undo a fresh installation, remove the tailscale package and the role's
homelab-tailscale.sources file. Remove the keyring only if no other source
uses it. Revoke the device in the admin console if retiring the node.

## Verify runner connectivity

The [policy snapshot](../tailscale/policy.json) documents the intended
grants and tests. Editing the file does not change the active tailnet policy.

I restrict the GitHub Environment `homelab` to the main branch. The federated
identity uses the repository's immutable OIDC subject for this environment,
the `tag:homelab-ci` tag and Auth Keys write scope. Its custom claims match
`workflow_dispatch`, `refs/heads/main` and this repository's
`.github/workflows/deploy.yml` on main. The environment supplies
`TS_OAUTH_CLIENT_ID` and `TS_AUDIENCE`.

After merge I run the following from an authenticated GitHub CLI:

```sh
gh workflow run deploy.yml --ref main
gh run list --workflow deploy.yml --limit 1
```

The job checks out main, installs locked Ansible dependencies and selects
one tagged host by name. It tests TCP 22 over Tailscale IPv4 and runs
`ansible/verify.yml` over SSH as `homelab-ci` without privilege escalation.
The play targets only `k8s-01`, checks Python and verifies that `k3s.service`
is running. Kubernetes node readiness still requires a separate API check.
The action logs out during cleanup. Keep connection details out of public logs.

### Bootstrap the SSH account locally before the first run

Keep a LAN SSH session open as the operator. The account is dedicated to CI.
It can execute arbitrary unprivileged commands. Its key disables forwarding
and PTY allocation and requires a Tailscale IPv4 source. The tailnet policy
controls which devices can reach SSH. The account has no sudo grants.

I generate a separate Ed25519 key with comment `homelab-ci`, store the private
key in the homelab environment as `SSH_PRIVATE_KEY` and keep the public half
at `~/.ssh/homelab_ci.pub` on my Mac. I obtain the Ed25519 host public key
over the trusted LAN SSH connection and pin it as a known_hosts line with
alias `k8s-01` in `SSH_KNOWN_HOSTS` in the same environment.

```sh
inventory=ansible/inventory/home.yml
uv run --locked ansible-playbook -i "$inventory" ansible/ci-user.yml --check --ask-become-pass
uv run --locked ansible-playbook -i "$inventory" ansible/ci-user.yml --ask-become-pass
uv run --locked ansible-playbook -i "$inventory" ansible/verify.yml
kubectl --context homelab get nodes
```

Check mode previews account creation only. Applying replaces the dedicated
account's authorized_keys and clears supplementary groups. To revoke access,
disable the CI tailnet grant, remove the CI authorized_keys file via LAN SSH
or the physical console, and delete the environment private key. The operator
account and sshd configuration remain unchanged.
