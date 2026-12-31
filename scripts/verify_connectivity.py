"""Run an unprivileged Ansible ping with a pinned SSH host key."""

import os
import subprocess
import tempfile
from ipaddress import IPv4Address
from pathlib import Path


def command(target: str, key: Path, hosts: Path) -> list[str]:
    options = (
        "-o BatchMode=yes -o IdentitiesOnly=yes "
        "-o StrictHostKeyChecking=yes -o HostKeyAlias=k8s-01 "
        f"-o UserKnownHostsFile={hosts}"
    )
    return [
        ".venv/bin/ansible",
        "k8s-01",
        "-i",
        "ansible/inventory/home.yml",
        "-u",
        "homelab-ci",
        "--private-key",
        str(key),
        "--ssh-common-args=" + options,
        "-e",
        "ansible_host=" + target,
        "-m",
        "ansible.builtin.ping",
    ]


def main() -> None:
    private = os.environ.pop("PRIVATE_KEY", "").strip()
    known = os.environ.pop("KNOWN_HOSTS", "").strip()
    if not private or not known:
        raise SystemExit("Missing SSH credentials.")
    try:
        target = str(IPv4Address(os.environ.get("TARGET", "")))
    except ValueError:
        raise SystemExit("Missing or invalid target.") from None

    try:
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "identity"
            hosts = Path(directory) / "known_hosts"
            for path, data in ((key, private), (hosts, known)):
                path.touch(mode=0o600, exist_ok=False)
                path.write_text(data + "\n")
            result = subprocess.run(
                command(target, key, hosts),
                check=False,
                capture_output=True,
                timeout=60,
            )
    except OSError, subprocess.TimeoutExpired:
        raise SystemExit("Cannot complete the Ansible check.") from None
    if result.returncode:
        if b"ansible: error:" in result.stderr:
            raise SystemExit("Ansible rejected the command arguments.")
        raise SystemExit("Ansible ping failed. Check SSH and Python.")
    print("Ansible ping succeeded.")


if __name__ == "__main__":
    main()
