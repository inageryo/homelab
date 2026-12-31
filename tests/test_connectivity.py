"""Exercise the deployment command with real Ansible and no network access."""

import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import yaml


class ConnectivityTest(unittest.TestCase):
    def test_ssh_options_parse(self):
        workflow = yaml.safe_load(Path(".github/workflows/deploy.yml").read_text())
        step = workflow["jobs"]["connectivity"]["steps"][-1]
        run = subprocess.run

        def list_hosts(command, **kwargs):
            self.assertEqual(command[0], ".venv/bin/ansible")
            self.assertIn("ansible.builtin.ping", command)
            result = run([*command, "--list-hosts"], **kwargs)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"k8s-01", result.stdout)
            return result

        env = dict(TARGET="127.0.0.1", PRIVATE_KEY="dummy", KNOWN_HOSTS="dummy")
        with patch.dict(os.environ, env), patch.object(subprocess, "run", list_hosts):
            mask = os.umask(0o077)
            try:
                exec(step["run"], {})
            finally:
                os.umask(mask)
