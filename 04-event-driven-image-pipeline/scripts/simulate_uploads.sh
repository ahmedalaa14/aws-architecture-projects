#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-aws-lab-event-pipeline}"

RAW_BUCKET="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='RawBucketName'].OutputValue" --output text)"
PROC_BUCKET="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='ProcessedBucketName'].OutputValue" --output text)"
JOBS_TABLE="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='JobsTableName'].OutputValue" --output text)"
DLQ_URL="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='DlqUrl'].OutputValue" --output text)"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "AWS Event-Driven Pipeline test payload" > "${TMP_DIR}/sample-ok.txt"
echo "This file triggers DLQ retry behavior" > "${TMP_DIR}/bad-file.corrupt"

echo "1) Uploading valid file to s3://${RAW_BUCKET}/sample-ok.txt"
aws s3 cp "${TMP_DIR}/sample-ok.txt" "s3://${RAW_BUCKET}/sample-ok.txt"

echo "2) Uploading poison-pill file to s3://${RAW_BUCKET}/bad-file.corrupt"
aws s3 cp "${TMP_DIR}/bad-file.corrupt" "s3://${RAW_BUCKET}/bad-file.corrupt"

echo "3) Waiting 10s for valid file processing..."
sleep 10

echo "--- Processed bucket contents ---"
aws s3 ls "s3://${PROC_BUCKET}/metadata/" --recursive || true

echo "--- DynamoDB jobs table ---"
aws dynamodb scan --table-name "${JOBS_TABLE}" --output table || true

echo "--- Checking DLQ message counts (poison-pill lands after 3 retries x VisibilityTimeout) ---"
aws sqs get-queue-attributes \
  --queue-url "${DLQ_URL}" \
  --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible \
  --output table
