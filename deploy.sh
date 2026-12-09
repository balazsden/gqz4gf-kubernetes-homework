#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
command -v helm >/dev/null 2>&1 || { echo 'Helm 3 is required.' >&2; exit 1; }
NAMESPACE="${NAMESPACE:-gqz4gf}"
RELEASE="${RELEASE:-webapp}"
case "${1:-deploy}" in
  uninstall)
    helm uninstall "$RELEASE" --namespace "$NAMESPACE" --wait
    echo "The namespace $NAMESPACE is intentionally retained."
    ;;
  deploy)
    if [[ $# -gt 0 ]]; then shift; fi
    helm upgrade --install "$RELEASE" ./helm/webapp --namespace "$NAMESPACE" \
      --create-namespace --wait --timeout 5m --atomic "$@"
    helm status "$RELEASE" --namespace "$NAMESPACE"
    ;;
  *) echo 'Usage: ./deploy.sh [deploy [Helm arguments...]|uninstall]' >&2; exit 2 ;;
esac
