#!/usr/bin/env bash
set -euo pipefail
ENVIRONMENT="${1:?usage: deploy.sh <environment> <registry/image@sha256:digest>}"
IMAGE="${2:?immutable image reference required}"
[[ "$ENVIRONMENT" =~ ^(dev|qa|staging|production)$ ]] || { echo "Invalid environment" >&2; exit 2; }
[[ "$IMAGE" =~ @sha256:[a-f0-9]{64}$ ]] || { echo "Image must be pinned to sha256 digest" >&2; exit 2; }
: "${AZURE_RESOURCE_GROUP:?Set AZURE_RESOURCE_GROUP}"
case "${DEPLOYMENT_TARGET:?Set DEPLOYMENT_TARGET}" in
  container-apps)
    : "${CONTAINER_APP_NAME:?Set CONTAINER_APP_NAME}"
    az containerapp update --name "$CONTAINER_APP_NAME" --resource-group "$AZURE_RESOURCE_GROUP" --image "$IMAGE" --output none
    if [[ -n "${HEALTH_CHECK_URL:-}" ]]; then
      HOST="$HEALTH_CHECK_URL"
    else
      EXTERNAL_INGRESS="$(az containerapp show --name "$CONTAINER_APP_NAME" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.external --output tsv)"
      if [[ "$EXTERNAL_INGRESS" == "true" ]]; then
        HOST="https://$(az containerapp show --name "$CONTAINER_APP_NAME" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.fqdn --output tsv)"
      fi
    fi
    ;;
  app-service)
    : "${APP_SERVICE_NAME:?Set APP_SERVICE_NAME}"
    az webapp config container set --name "$APP_SERVICE_NAME" --resource-group "$AZURE_RESOURCE_GROUP" \
      --docker-custom-image-name "$IMAGE" --output none
    HOST="${HEALTH_CHECK_URL:-https://$(az webapp show --name "$APP_SERVICE_NAME" --resource-group "$AZURE_RESOURCE_GROUP" --query defaultHostName --output tsv)}"
    ;;
  aks)
    : "${AKS_CLUSTER:?Set AKS_CLUSTER}" "${AKS_NAMESPACE:=default}" "${AKS_DEPLOYMENT:?Set AKS_DEPLOYMENT}" "${AKS_CONTAINER:?Set AKS_CONTAINER}"
    az aks get-credentials --resource-group "$AZURE_RESOURCE_GROUP" --name "$AKS_CLUSTER" --overwrite-existing
    kubectl -n "$AKS_NAMESPACE" set image "deployment/$AKS_DEPLOYMENT" "$AKS_CONTAINER=$IMAGE"
    kubectl -n "$AKS_NAMESPACE" rollout status "deployment/$AKS_DEPLOYMENT" --timeout=5m
    ;;
  azure-ml)
    : "${AZURE_ML_ENDPOINT:?Set AZURE_ML_ENDPOINT}" "${AZURE_ML_DEPLOYMENT:?Set AZURE_ML_DEPLOYMENT}"
    az extension show --name ml >/dev/null 2>&1 || az extension add --name ml --yes
    az ml online-deployment update --name "$AZURE_ML_DEPLOYMENT" --endpoint-name "$AZURE_ML_ENDPOINT" \
      --resource-group "$AZURE_RESOURCE_GROUP" --set "environment.image=$IMAGE" --output none
    ;;
  *) echo "Unsupported deployment target: $DEPLOYMENT_TARGET" >&2; exit 2 ;;
esac
if [[ -n "${HOST:-}" ]]; then
  [[ "$HOST" == http://* || "$HOST" == https://* ]] || HOST="https://$HOST"
  [[ "$HOST" == */health/ready ]] || HOST="${HOST%/}/health/ready"
  for attempt in $(seq 1 30); do
    if curl --fail --silent --show-error "$HOST" >/dev/null; then
      echo "Deployment health check passed: $HOST"
      exit 0
    fi
    sleep 10
  done
  echo "Deployment did not become healthy within 5 minutes" >&2
  exit 1
fi
