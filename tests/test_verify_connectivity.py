import json
import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from scripts import verify_connectivity as verify

TARGET = "192.0.2.1"


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    monkeypatch.setenv("TARGET", TARGET)
    monkeypatch.setenv("PRIVATE_KEY", "dummy-private")
    monkeypatch.setenv("KNOWN_HOSTS", "dummy-host")


@pytest.mark.parametrize("missing", ["TARGET", "PRIVATE_KEY", "KNOWN_HOSTS"])
def test_missing_input(monkeypatch, missing):
    monkeypatch.delenv(missing)
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(SystemExit, match="Missing"):
        verify.main()
    run.assert_not_called()


def test_real_ansible_arguments(tmp_path):
    command = verify.command(TARGET, tmp_path / "key", tmp_path / "hosts")
    assert command[0] == ".venv/bin/ansible-playbook"
    assert "ansible/verify.yml" in command
    assert command[command.index("--limit") + 1] == "k8s-01"
    assert not {"--become", "-b"}.intersection(command)
    result = subprocess.run([*command, "--list-hosts"], capture_output=True, check=True)
    assert b"k8s-01" in result.stdout


def test_real_ssh_arguments(tmp_path, monkeypatch, capsys):
    # Record what Ansible actually passes to SSH and simulate a connection failure.
    stub = tmp_path / "ssh"
    trace = tmp_path / "args"
    stub.write_text("""#!/usr/bin/env python3
import json, os, sys
with open(os.environ["TRACE"], "w") as out:
    json.dump(sys.argv, out)
print("sensitive-stderr", file=sys.stderr)
sys.exit(255)
""")
    stub.chmod(0o700)
    monkeypatch.setenv("TRACE", str(trace))
    monkeypatch.setenv("ANSIBLE_SSH_EXECUTABLE", str(stub))
    with pytest.raises(SystemExit, match="verification failed") as error:
        verify.main()
    args = json.loads(trace.read_text())
    assert TARGET in args
    for option in [
        "StrictHostKeyChecking=yes",
        "HostKeyAlias=k8s-01",
        "BatchMode=yes",
        "IdentitiesOnly=yes",
    ]:
        assert option in args
    for fragment in ["UserKnownHostsFile=", "IdentityFile=", "homelab-ci"]:
        assert any(fragment in arg for arg in args)
    assert "sensitive-stderr" not in str(error.value)
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("status", ["success", "failure", "timeout", "usage"])
def test_credentials_and_cleanup(status, monkeypatch, capsys):
    paths = []

    def run(cmd, *, check, capture_output, timeout):
        assert not check and capture_output and timeout > 0
        assert "PRIVATE_KEY" not in os.environ and "KNOWN_HOSTS" not in os.environ
        key = Path(cmd[cmd.index("--private-key") + 1])
        hosts = key.parent / "known_hosts"
        paths.extend([key, hosts])
        for path, value in zip(paths, ["dummy-private", "dummy-host"], strict=True):
            assert path.stat().st_mode & 0o777 == 0o600
            assert path.read_text() == value + "\n"
        if status == "timeout":
            raise subprocess.TimeoutExpired(cmd, timeout, stderr=b"dummy-private")
        stderr = (
            b"ansible-playbook: error: dummy-private"
            if status == "usage"
            else b"dummy-private"
        )
        return subprocess.CompletedProcess(
            cmd, int(status != "success"), b"dummy-host", stderr
        )

    monkeypatch.setattr(subprocess, "run", run)
    if status == "success":
        verify.main()
    else:
        with pytest.raises(SystemExit) as error:
            verify.main()
        assert "dummy-" not in str(error.value)
        if status == "usage":
            assert "arguments" in str(error.value)
    assert paths and not paths[0].parent.exists()
    assert "dummy-" not in "".join(capsys.readouterr())


def test_stopped_service_fails_without_disclosing_output(monkeypatch, capsys):
    result = subprocess.CompletedProcess(
        [],
        2,
        b"private-output: The K3s service is missing or stopped.",
        b"private-error",
    )
    monkeypatch.setattr(subprocess, "run", Mock(return_value=result))
    with pytest.raises(SystemExit) as error:
        verify.main()
    assert str(error.value) == "The K3s service is missing or stopped."
    assert capsys.readouterr() == ("", "")
