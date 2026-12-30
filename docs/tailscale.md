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

The job does not check out repository code. It identifies the server by
hostname and tag, then opens and closes a TCP connection on port 22.
Success verifies reachability only. It does not authenticate an SSH user,
verify the SSH host key, or run Ansible. The action logs out during cleanup.
Keep the raw peer list, tokens and connection details out of public logs.
