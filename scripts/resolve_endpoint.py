"""Select one tagged server without logging the peer list."""

import ipaddress
import json
import os
import socket
import subprocess
import time


def candidates() -> list[str]:
    result = subprocess.run(
        ["tailscale", "status", "--json"], capture_output=True, timeout=10, check=True
    )
    peers = json.loads(result.stdout).get("Peer") or {}
    matches = [
        p
        for p in peers.values()
        if p.get("HostName") == "k8s-01" and "tag:homelab-k3s" in (p.get("Tags") or [])
    ]
    if len(matches) > 1:
        raise SystemExit("Ambiguous server identity.")
    if not matches:
        return []
    return [
        ip
        for ip in matches[0].get("TailscaleIPs") or []
        if ipaddress.ip_address(ip).version == 4
    ]


def resolve() -> str:
    failure = "No tagged server with an IPv4 address was visible."
    for attempt in range(10):
        if attempt:
            time.sleep(2)
        for ip in candidates():
            try:
                with socket.create_connection((ip, 22), timeout=3):
                    return ip
            except OSError:
                failure = "The tagged server did not accept TCP 22."
    raise SystemExit(failure)


def main() -> None:
    try:
        ip = resolve()
        print(f"::add-mask::{ip}", flush=True)
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print(f"host={ip}", file=output)
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
    ):
        raise SystemExit("Cannot resolve the Tailscale endpoint.") from None


if __name__ == "__main__":
    main()
