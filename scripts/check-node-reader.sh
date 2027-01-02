#!/usr/bin/env bash
set -euo pipefail

reader=(kubectl --context homelab --namespace homelab-ci
  --as=system:serviceaccount:homelab-ci:node-reader
  --as-group=system:authenticated
  --as-group=system:serviceaccounts
  --as-group=system:serviceaccounts:homelab-ci)

expect_denied() {
  local answer
  if answer=$("${reader[@]}" auth can-i "$@"); then
    echo "Unexpected permission: $*" >&2
    exit 1
  elif [[ "$answer" != no ]]; then
    echo "Could not verify denial for $*" >&2
    exit 1
  fi
}

kubectl --context homelab -n homelab-ci get serviceaccount node-reader -o name
"${reader[@]}" auth can-i get nodes/k8s-01
expect_denied get nodes/k8s-02
expect_denied list nodes
expect_denied watch nodes
expect_denied patch nodes/k8s-01
expect_denied get nodes/k8s-01 --subresource=proxy
expect_denied get secrets/example
expect_denied list secrets --all-namespaces

ready=$("${reader[@]}" get node k8s-01 \
  -o 'jsonpath={.status.conditions[?(@.type=="Ready")].status}')
if [[ "$ready" != True ]]; then
  echo "Node readiness could not be confirmed." >&2
  exit 1
fi
echo "Access checks passed and k8s-01 is Ready."
