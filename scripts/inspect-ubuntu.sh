#!/usr/bin/env bash
# Run locally. Print only selected settings, never raw host or network facts.
set -euo pipefail

ssh -o BatchMode=yes -o ConnectTimeout=5 k8s-01 'bash -se' <<'REMOTE'
set -uo pipefail
source /etc/os-release
printf 'OS: %s\nKernel: %s\n' "$PRETTY_NAME" "$(uname -r)"
/usr/bin/python3 --version
timedatectl show -p Timezone -p NTP -p NTPSynchronized
awk 'END {print "Active swap devices:", NR-1}' /proc/swaps
awk '$1 !~ /^#/ && $3 == "swap" {n++} END {print "fstab swap entries:", n+0}' /etc/fstab
if test -f /swap.img; then
  stat -c 'Installer swap file: %s bytes, %a %U:%G' /swap.img
fi
apt-config dump | grep -E '^APT::Periodic::(Update-Package-Lists|Unattended-Upgrade) '
for unit in apt-daily.timer apt-daily-upgrade.timer ssh.socket ssh.service k3s.service; do
  printf '%s ' "$unit"
  systemctl show "$unit" -p UnitFileState -p ActiveState | paste -sd ' ' -
done
systemctl show apt-daily-upgrade.service -p Result -p ExecMainExitTimestamp
systemctl show ssh.socket -p Triggers
if test -r /etc/ufw/ufw.conf; then
  grep '^ENABLED=' /etc/ufw/ufw.conf | sed 's/^/UFW config: /'
fi
stat -c 'K3s kubeconfig: %a %U:%G' /etc/rancher/k3s/k3s.yaml
df -h --output=size,avail,pcent /
if test -f /var/run/reboot-required; then
  echo 'Reboot requested: yes'
else
  echo 'Reboot requested: no'
fi
REMOTE
