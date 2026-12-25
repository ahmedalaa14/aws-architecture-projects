#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-aws-lab-static-site}"

BUCKET_NAME="$(aws cloudformation describe-stacks \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" \
  --output text 2>/dev/null || true)"

if [[ -n "${BUCKET_NAME}" && "${BUCKET_NAME}" != "None" ]]; then
  echo "Emptying S3 bucket (including versions if any): ${BUCKET_NAME}"
  aws s3 rm "s3://${BUCKET_NAME}" --recursive || true
  python3 - "${BUCKET_NAME}" <<'PY'
import json
import subprocess
import sys

bucket = sys.argv[1]
raw = subprocess.check_output(
    ["aws", "s3api", "list-object-versions", "--bucket", bucket, "--output", "json"],
    text=True,
)
data = json.loads(raw or "{}")
objects = []
for key in ("Versions", "DeleteMarkers"):
    for item in data.get(key, []) or []:
        objects.append({"Key": item["Key"], "VersionId": item["VersionId"]})

for i in range(0, len(objects), 1000):
    batch = {"Objects": objects[i : i + 1000], "Quiet": True}
    subprocess.check_call(
        [
            "aws",
            "s3api",
            "delete-objects",
            "--bucket",
            bucket,
            "--delete",
            json.dumps(batch),
        ]
    )
PY
fi

echo "Deleting CloudFormation stack: ${STACK_NAME}"
aws cloudformation delete-stack --stack-name "${STACK_NAME}"
echo "Waiting for stack deletion..."
aws cloudformation wait stack-delete-complete --stack-name "${STACK_NAME}"
echo "Cleanup complete!"
