#!/usr/bin/env bash
set -euo pipefail
ENVIRONMENT="${1:?environment required}"
IMAGE_DIGEST="${2:?immutable image digest required}"
echo "Implement the approved runtime deployment for ${ENVIRONMENT} using ${IMAGE_DIGEST}."
echo "No deployment is performed by this placeholder."
exit 2
