# Node readiness access

I provision this identity from my Mac after reviewing and merging the manifests.
The SSH user `homelab-ci` and Kubernetes ServiceAccount `homelab-ci/node-reader`
are independent. This change grants no Kubernetes credentials to the SSH user
or GitHub Actions. The manual workflow still checks only SSH, Python and K3s.

Nodes are cluster-scoped. The ClusterRoleBinding adds only a named GET on
`k8s-01` to the service account's existing permissions. RBAC cannot filter
fields: a reader receives the whole Node including addresses, labels and image
metadata. Keep raw responses private. The local check emits only the result.
A running service does not guarantee that the Node reports Ready.

## Bootstrap on main

I use the local admin context. The dedicated namespace must not host unrelated
workloads: anyone who can create pods there could use the service account.
Automatic token mounting is disabled. No static token Secret is created.

```bash
dir=kubernetes/node-reader
kubectl --context homelab apply --dry-run=server -f "$dir/namespace.yaml"
kubectl --context homelab apply -f "$dir/namespace.yaml"
kubectl --context homelab apply --dry-run=server -f "$dir/access.yaml"
kubectl --context homelab apply -f "$dir/access.yaml"
bash scripts/check-node-reader.sh
```

A dry run does not persist a namespace, so I create it before validating
the namespaced account. The script impersonates the account and its normal
groups, checks allowed and denied operations, and reads the Ready condition.
It fails on False, Unknown, a missing condition or an API error. Impersonation
tests authorization only. Authentication from a runner remains a separate step.
The next design should use short-lived credentials without copying my admin
kubeconfig or giving the runner unrestricted token creation privileges.

## Revoke access

Remove the binding first. Leave the namespace intact until its contents
have been reviewed.

```bash
kubectl --context homelab delete clusterrolebinding homelab-node-reader
kubectl --context homelab delete clusterrole homelab-node-reader
kubectl --context homelab -n homelab-ci delete serviceaccount node-reader
```
