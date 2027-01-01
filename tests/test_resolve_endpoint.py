import json
import socket
import subprocess
from unittest.mock import MagicMock

import pytest

from scripts import resolve_endpoint as endpoint

IP = "192.0.2.1"
PEER = {"HostName": "k8s-01", "Tags": ["tag:homelab-k3s"], "TailscaleIPs": ["::1", IP]}


def status(*peers):
    return subprocess.CompletedProcess(
        [], 0, json.dumps({"Peer": dict(enumerate(peers))}).encode()
    )


@pytest.fixture(autouse=True)
def network(monkeypatch):
    lookup = MagicMock(return_value=status(PEER))
    connect = MagicMock()
    monkeypatch.setattr(subprocess, "run", lookup)
    monkeypatch.setattr(socket, "create_connection", connect)
    monkeypatch.setattr(endpoint.time, "sleep", lambda _: None)
    return lookup, connect


def test_retry_and_mask(network, tmp_path, monkeypatch, capsys):
    lookup, connect = network
    lookup.side_effect = [status(), status(PEER, PEER | {"Tags": []})]
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    endpoint.main()
    connect.assert_called_once_with((IP, 22), timeout=3)
    assert capsys.readouterr().out == f"::add-mask::{IP}\n"
    assert output.read_text() == f"host={IP}\n"


@pytest.mark.parametrize(
    "peers",
    [
        [],
        [PEER | {"Tags": None}],
        [PEER | {"HostName": "other"}],
        [PEER | {"TailscaleIPs": ["::1"]}],
        [PEER, PEER],
    ],
)
def test_no_unique_target(network, peers):
    lookup, connect = network
    lookup.return_value = status(*peers)
    with pytest.raises(
        SystemExit, match="Ambiguous" if len(peers) > 1 else "No tagged"
    ):
        endpoint.resolve()
    connect.assert_not_called()


def test_tcp_timeout(network):
    _, connect = network
    connect.side_effect = TimeoutError
    with pytest.raises(SystemExit, match="TCP 22"):
        endpoint.resolve()
    assert connect.call_count == 10


def test_status_failure(network, capsys):
    lookup, connect = network
    lookup.side_effect = subprocess.CalledProcessError(
        1, ["tailscale"], stderr=b"sensitive"
    )
    with pytest.raises(SystemExit, match="Cannot resolve"):
        endpoint.main()
    connect.assert_not_called()
    assert capsys.readouterr() == ("", "")
