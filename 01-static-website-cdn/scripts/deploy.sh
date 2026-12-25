#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-aws-lab-static-site}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SITE_DIR="${SCRIPT_DIR}/../site"

echo "Reading outputs from CloudFormation stack: ${STACK_NAME}"
BUCKET_NAME="$(aws cloudformation describe-stacks \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" \
  --output text)"

DIST_ID="$(aws cloudformation describe-stacks \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='DistributionId'].OutputValue" \
  --output text)"

CF_URL="$(aws cloudformation describe-stacks \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='CloudFrontURL'].OutputValue" \
  --output text)"

echo "Syncing ${SITE_DIR} -> s3://${BUCKET_NAME}"
aws s3 sync "${SITE_DIR}" "s3://${BUCKET_NAME}" --delete

echo "Creating CloudFront invalidation for distribution: ${DIST_ID}"
aws cloudfront create-invalidation \
  --distribution-id "${DIST_ID}" \
  --paths "/*" > /dev/null

echo "Deployment complete!"
echo "Website URL: ${CF_URL}"
