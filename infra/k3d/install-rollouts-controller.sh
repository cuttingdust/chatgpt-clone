#!/usr/bin/env bash
# Install Argo Rollouts controller on k3d/k8s (Phase 6.1).
set -euo pipefail

CTX="${1:-}"
KUBECTL=(kubectl)
if [ -n "$CTX" ]; then
  KUBECTL+=(--context "$CTX")
fi

if "${KUBECTL[@]}" get crd rollouts.argoproj.io >/dev/null 2>&1; then
  echo "OK: rollouts CRD already installed"
  exit 0
fi

echo "→ install argo-rollouts controller"
"${KUBECTL[@]}" create namespace argo-rollouts --dry-run=client -o yaml | "${KUBECTL[@]}" apply -f -
"${KUBECTL[@]}" apply -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/latest/download/install.yaml
"${KUBECTL[@]}" -n argo-rollouts rollout status deployment/argo-rollouts --timeout=180s
echo "OK: argo-rollouts controller ready"
