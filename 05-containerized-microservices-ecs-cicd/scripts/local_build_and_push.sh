#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-aws-lab-ecs}"
IMAGE_TAG="${2:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${SCRIPT_DIR}/../app"

REGION="$(aws configure get region || echo "eu-central-1")"
ECR_URI="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='EcrRepositoryUri'].OutputValue" --output text)"
CLUSTER="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='ClusterName'].OutputValue" --output text)"
SERVICE="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='ServiceName'].OutputValue" --output text)"
TASK_FAMILY="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='TaskFamily'].OutputValue" --output text)"

REGISTRY="${ECR_URI%%/*}"
FULL_IMAGE="${ECR_URI}:${IMAGE_TAG}"

echo "1) Logging into ECR registry: ${REGISTRY}"
aws ecr get-login-password --region "${REGION}" \
  | docker login --username AWS --password-stdin "${REGISTRY}"

echo "2) Building & pushing image: ${FULL_IMAGE}"
docker build -t "${FULL_IMAGE}" "${APP_DIR}"
docker push "${FULL_IMAGE}"

echo "3) Registering new ECS Task Definition revision with ${FULL_IMAGE}"
TMP_DEF="$(mktemp)"
trap 'rm -f "${TMP_DEF}"' EXIT

aws ecs describe-task-definition --task-definition "${TASK_FAMILY}" --query taskDefinition > "${TMP_DEF}"
NEW_TASK_DEF_ARN="$(python3 - "${TMP_DEF}" "${FULL_IMAGE}" <<'PY'
import json
import subprocess
import sys

path, image = sys.argv[1], sys.argv[2]
with open(path, "r", encoding="utf-8") as fh:
    td = json.load(fh)

for k in (
    "taskDefinitionArn",
    "revision",
    "status",
    "requiresAttributes",
    "placementConstraints",
    "compatibilities",
    "registeredAt",
    "registeredBy",
):
    td.pop(k, None)

td["containerDefinitions"][0]["image"] = image
res = subprocess.check_output(
    ["aws", "ecs", "register-task-definition", "--cli-input-json", json.dumps(td)],
    text=True,
)
print(json.loads(res)["taskDefinition"]["taskDefinitionArn"])
PY
)"

echo "4) Updating ECS service ${SERVICE} -> ${NEW_TASK_DEF_ARN}"
aws ecs update-service \
  --cluster "${CLUSTER}" \
  --service "${SERVICE}" \
  --task-definition "${NEW_TASK_DEF_ARN}" \
  --force-new-deployment > /dev/null

echo "Deployment triggered! Watch progress with:"
echo "  aws ecs wait services-stable --cluster ${CLUSTER} --services ${SERVICE}"
