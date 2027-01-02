"""Guard the scope of the node reader without accessing the cluster."""

from pathlib import Path

import yaml


def test_node_reader_permissions():
    root = Path("kubernetes/node-reader")
    namespace = yaml.safe_load((root / "namespace.yaml").read_text())
    account, role, binding = yaml.safe_load_all((root / "access.yaml").read_text())
    assert namespace["kind"] == "Namespace"
    assert namespace["metadata"]["name"] == "homelab-ci"
    assert account["kind"] == "ServiceAccount"
    assert account["metadata"] == {"name": "node-reader", "namespace": "homelab-ci"}
    assert account["automountServiceAccountToken"] is False
    assert role["kind"] == "ClusterRole"
    assert "aggregationRule" not in role
    assert role["rules"] == [
        {
            "apiGroups": [""],
            "resources": ["nodes"],
            "resourceNames": ["k8s-01"],
            "verbs": ["get"],
        }
    ]
    assert binding["kind"] == "ClusterRoleBinding"
    assert role["metadata"]["name"] == "homelab-node-reader"
    assert binding["roleRef"] == {
        "apiGroup": "rbac.authorization.k8s.io",
        "kind": "ClusterRole",
        "name": role["metadata"]["name"],
    }
    assert binding["subjects"] == [{"kind": "ServiceAccount", **account["metadata"]}]
