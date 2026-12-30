# Ubuntu configuration plan

I want to rebuild my home server from an Ubuntu Server 24.04 LTS installation
with working SSH key access, sudo access, and system Python. The Ubuntu playbook manages swap, time settings and unattended updates.
SSH authentication is opt-in. K3s provisioning is planned.

## Inspect before changing anything

From my Mac on the home network, with the SSH alias and agent ready, run
`bash scripts/inspect-ubuntu.sh`. This reads selected settings without sudo
and does not apply configuration. Keep the output local. The script counts
active swap devices separately from swap entries configured for boot.

For a complete baseline, check the effective SSH policy and UFW status from
an interactive Bash session on the server. These checks require sudo.

```bash
read -r client _ server port <<< "$SSH_CONNECTION"
sudo /usr/sbin/sshd -T -C "user=$(id -un),host=$client,addr=$client,laddr=$server,lport=$port" |
  grep -E '^(pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|permitrootlogin) '
sudo ufw status
```

Check root-specific SSH rules separately if the configuration uses Match blocks.
A running firewall service alone does not establish which ports are reachable.

## Baseline decisions

The initial inspection of the existing node informed these choices.
Recheck the host before applying changes.

- The default policy reported by `sshd -T` allows public key authentication
  and disables password authentication, keyboard-interactive authentication,
  and direct root login. Preserve these defaults. Use the connection-specific
  check above to evaluate any applicable `Match` rules.
- UFW was inactive at inspection time. Treat this as an observation, not
  a requirement to disable an existing firewall on a future host.
- Preserve SSH socket activation. An enabled `ssh.socket` starts
  `ssh.service` on demand. The service can be active even when its unit
  is disabled. Do not enable the service just to satisfy a generic check.
- The installer swap file still exists. Its fstab entry is commented out
  and no swap device is active. The first role should leave this state
  unchanged, including the file and the comment.
- Time synchronization and the daily APT timers are already active.
  Check effective settings before adding overrides. A successful timer job
  alone does not show which updates were installed.

## Manage swap

Run these commands from my Mac with the home inventory. Start with a preview.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml \
  ansible/ubuntu.yml --limit k8s-01 --tags swap --check
```

An active fstab entry requires sudo even for a preview. Add
`--ask-become-pass` if needed. The role suppresses fstab diffs to avoid
printing unrelated mount details. Check mode previews the planned edits
without validating the proposed file with findmnt.

Only apply a reviewed commit from main after checking the preview.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml \
  ansible/ubuntu.yml --limit k8s-01 --tags swap --ask-become-pass
bash scripts/inspect-ubuntu.sh
```

The role refuses unknown swap sources and stops if any swap is in use.
It disables an active but unused installer file before editing fstab.
If validation fails, the original fstab stays in place and swap may return
at boot. Resolve the error before rebooting. If the systemd reload fails,
inspect the backup created by Ansible and run `sudo systemctl daemon-reload`
after correcting or restoring fstab. No reboot is triggered.

## Manage time and unattended updates

The `ubuntu_base` tag runs independently of the swap role. Preview it on the
home network before applying a reviewed commit from `main`.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml \
  ansible/ubuntu.yml --limit k8s-01 --tags ubuntu_base --check
```

If a privileged task needs a password, add `--ask-become-pass`. To apply,
remove `--check`. Check mode cannot predict all effects of installing a
missing package. Run the inspection script again after applying.

- Set the timezone to `Asia/Tokyo` and enable network time using the existing
  system time provider. The Ubuntu image must have an NTP provider installed.
  Check `NTPSynchronized=yes` after the clock has had time to synchronize.
- Ensure `unattended-upgrades` is installed and both APT timers are active
  and enabled. Starting a persistent timer may trigger a missed run.
- Keep the existing update origins. On a custom image, verify separately
  that the Ubuntu security origin is allowed. The role sets daily list
  refreshes and unattended updates and disables automatic reboots.
- Leave compliant settings untouched. If APT settings differ, write
  `/etc/apt/apt.conf.d/99homelab-periodic` and check the effective values.
  A later conflicting override causes verification to fail.

Record the prior settings before applying. To roll back an APT policy
change, restore the drop-in backup or remove the newly created file, then
verify with `apt-config dump`. Restore any changed timer states separately.
Use `timedatectl` to restore the original timezone and NTP setting. Adjusting
the schedule does not undo package updates that have already run.

## Manage SSH authentication separately

The `ssh_server` role has the `never` tag. Normal Ubuntu runs skip it.
It manages only `/etc/ssh/sshd_config.d/00-homelab.conf`. It does not create
users, install keys, change ports, or enable the SSH service at boot.

I use a non-root account with sudo, a verified host key and an SSH alias
matching the inventory name. Keep a separate working session open and
have local console access before applying. Ensure both the controller and
Ansible use the same SSH alias and account.

```sh
uv run --locked ansible-playbook -i ansible/inventory/home.yml \
  ansible/ubuntu.yml --limit k8s-01 --tags ssh_server --check
```

The preview verifies a fresh public key login without multiplexing and
compares the file and permissions. It does not run privileged sshd checks.
Before applying, review any Match rules using the connection-specific
check above. From a reviewed commit on main, replace `--check` with
`--ask-become-pass` to apply.

The role validates the original configuration, the candidate file, and the
full configuration. It checks global authentication values with `sshd -T`,
reloads only on change, and tests a fresh key login. If validation after
installation or the login probe fails, it attempts to restore the previous
file or remove the new one and reports failure. Recovery needs a working
management connection. If connectivity is lost, use the console to restore
the Ansible backup (or remove the new file if there was no previous file).
Run `sudo /usr/sbin/sshd -t && sudo systemctl reload ssh.service`, then
confirm a fresh login before closing the recovery session.

## Role boundaries

Use `ansible/ubuntu.yml` with the existing inventory. Restrict the first run to `k8s-01`. Use roles under
`ansible/roles/` with separate tags so that SSH changes can run independently.

| Role | Desired state | Verification |
| --- | --- | --- |
| `ubuntu_base` | Asia/Tokyo, network time enabled, unattended security updates enabled with Ubuntu's existing origin policy | Inspect time synchronization, effective APT settings, timers and recent upgrade results. |
| `k3s_prerequisites` | No active swap and no enabled swap entry for the known installer swap file | Check runtime state and fstab independently. Verify again after a planned reboot. |
| `ssh_server` | Public keys enabled, password and keyboard-interactive authentication disabled, direct root login disabled | Validate the full configuration and effective policy, then test a fresh connection. |
| `k3s_server` (later) | Explicit K3s version, service configuration and startup policy | Verify the service, kubeconfig permissions and Kubernetes node readiness. |

Keep Ubuntu checks independent of K3s so they work on a fresh machine.
Use task-level privilege escalation for system changes. Keep package upgrades
and reboots separate from routine convergence. Leave disk layout, router DHCP
reservations, WAN filtering and initial key provisioning in the bootstrap
runbook. Observe UFW and network settings without rewriting them. Leave
containerd and cluster networking to K3s.

## Rollout and recovery

1. Start with swap. Check memory headroom before disabling active swap.
   Stop for review on unfamiliar swap devices. Back up fstab, preserve the
   swap file and validate the edited table with `findmnt --verify`. Reload
   systemd if fstab changed. Restore the backup on failure.
2. Apply the base settings separately. Preserve distribution defaults and
   avoid automatic reboots on the single node.
3. Change SSH last. Have a monitor and keyboard available, keep the original
   session open, and back up the affected configuration. Verify key access
   before disabling any login method. Run `sshd -t` and check `sshd -T` before
   reloading. Test a new SSH session without connection reuse. If that fails,
   restore the prior configuration from the open session or local console,
   validate it and reload SSH.
4. Handle K3s installation and upgrades in a separate change. Check the
   installed version first to avoid reinstalling a working server.

For each role, check syntax and target hosts, preview with check mode, and
review changes before applying. On the existing host, investigate unexpected
differences first. Run twice and expect zero changes on the second run.
Test a clean installation separately to verify provisioning. On a running
cluster, finish with the checks in [Verify my home server](../README.md#verify-my-home-server).
