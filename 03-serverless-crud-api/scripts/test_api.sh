#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="${1:-aws-lab-serverless-api}"
EMAIL="${2:?Usage: ./test_api.sh <STACK_NAME> <EMAIL> <PASSWORD>}"
PASSWORD="${3:?Usage: ./test_api.sh <STACK_NAME> <EMAIL> <PASSWORD>}"

API_URL="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)"
USER_POOL_ID="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolId'].OutputValue" --output text)"
CLIENT_ID="$(aws cloudformation describe-stacks --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[?OutputKey=='UserPoolClientId'].OutputValue" --output text)"

echo "1) Creating & confirming Cognito test user: ${EMAIL}"
aws cognito-idp admin-create-user \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${EMAIL}" \
  --user-attributes Name=email,Value="${EMAIL}" Name=email_verified,Value=true \
  --message-action SUPPRESS >/dev/null 2>&1 || true

aws cognito-idp admin-set-user-password \
  --user-pool-id "${USER_POOL_ID}" \
  --username "${EMAIL}" \
  --password "${PASSWORD}" \
  --permanent

echo "2) Signing in to obtain JWT ID token..."
ID_TOKEN="$(aws cognito-idp initiate-auth \
  --auth-flow USER_PASSWORD_AUTH \
  --client-id "${CLIENT_ID}" \
  --auth-parameters USERNAME="${EMAIL}",PASSWORD="${PASSWORD}" \
  --query "AuthenticationResult.IdToken" --output text)"

echo "3) POST /tasks"
CREATED="$(curl -sS -X POST "${API_URL}/tasks" \
  -H "Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"Finish AWS Project 03","description":"Test Cognito + HTTP API + DynamoDB Streams"}')"
echo "${CREATED}"

TASK_ID="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["taskId"])' <<< "${CREATED}")"

echo "4) GET /tasks"
curl -sS -H "Authorization: Bearer ${ID_TOKEN}" "${API_URL}/tasks"
echo ""

echo "5) PUT /tasks/${TASK_ID}"
curl -sS -X PUT "${API_URL}/tasks/${TASK_ID}" \
  -H "Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"status":"done"}'
echo ""

echo "6) DELETE /tasks/${TASK_ID}"
curl -sS -X DELETE "${API_URL}/tasks/${TASK_ID}" \
  -H "Authorization: Bearer ${ID_TOKEN}"
echo ""
echo "End-to-end API test completed successfully!"
