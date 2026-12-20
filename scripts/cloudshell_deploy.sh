#!/usr/bin/env bash
# One-command deploy from AWS CloudShell (your own account or a Builder Center sandbox).
#   bash scripts/cloudshell_deploy.sh you@example.com
# Builds and deploys the backend with SAM, publishes the web app on Amplify
# (if the account allows it), and sends a first test brief. Safe to run again.
set -euo pipefail

EMAIL="${1:?usage: bash scripts/cloudshell_deploy.sh you@example.com}"
REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-south-1}}"
STACK="sardi-saathi"
APP_NAME="sardi-saathi"
cd "$(dirname "$0")/.."

# Bedrock cross-region inference profile for Nova Lite, matched to the Region.
case "$REGION" in
  us-*) DEFAULT_MODEL="us.amazon.nova-lite-v1:0" ;;
  eu-*) DEFAULT_MODEL="eu.amazon.nova-lite-v1:0" ;;
  ap-*) DEFAULT_MODEL="apac.amazon.nova-lite-v1:0" ;;
  *)    DEFAULT_MODEL="us.amazon.nova-lite-v1:0" ;;
esac
MODEL="${MODEL_ID:-$DEFAULT_MODEL}"
echo "Region: $REGION   Model: $MODEL"

echo "==> Matching the Lambda runtime and CPU to this machine (sam build needs the same Python)"
if command -v python3.12 >/dev/null 2>&1; then
  PYV="3.12"
else
  PYV=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
fi
case "$(uname -m)" in aarch64|arm64) LARCH="arm64" ;; *) LARCH="x86_64" ;; esac
sed -i "s/Runtime: python3\.[0-9]*/Runtime: python$PYV/; s/Architectures: \[[a-z0-9_]*\]/Architectures: [$LARCH]/" template.yaml
echo "Runtime: python$PYV   Architecture: $LARCH"
if ! command -v sam >/dev/null 2>&1; then
  echo "==> Installing the SAM CLI"
  pip3 install --user -q aws-sam-cli
  export PATH="$HOME/.local/bin:$PATH"
fi

echo "==> Building"
rm -rf backend/static && mkdir -p backend/static
cp frontend/index.html frontend/styles.css frontend/app.js backend/static/
sam build --region "$REGION"

echo "==> Deploying the backend (Lambda, API Gateway, DynamoDB, EventBridge, SNS)"
sam deploy --region "$REGION" --stack-name "$STACK" --resolve-s3 \
  --capabilities CAPABILITY_IAM --no-confirm-changeset --no-fail-on-empty-changeset \
  --parameter-overrides FamilyEmail="$EMAIL" DemoMode=true ModelId="$MODEL"

API=$(aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)
echo "API: $API"

echo "==> Publishing the web app on Amplify"
printf 'window.SARDI_CONFIG = window.SARDI_CONFIG || { API_BASE: "%s", ELDER_ID: "kamla" };\n' "$API" > frontend/config.js
rm -f frontend.zip
(cd frontend && zip -qr ../frontend.zip .)

APP_ID=""
publish_amplify() {
  APP_ID=$(aws amplify list-apps --region "$REGION" --query "apps[?name=='$APP_NAME'].appId | [0]" --output text) || return 1
  if [ -z "$APP_ID" ] || [ "$APP_ID" = "None" ]; then
    APP_ID=$(aws amplify create-app --region "$REGION" --name "$APP_NAME" --query app.appId --output text) || return 1
    aws amplify create-branch --region "$REGION" --app-id "$APP_ID" --branch-name main >/dev/null || return 1
  fi
  local out job url status
  out=$(aws amplify create-deployment --region "$REGION" --app-id "$APP_ID" --branch-name main \
    --query "[jobId,zipUploadUrl]" --output text) || return 1
  job=$(echo "$out" | cut -f1)
  url=$(echo "$out" | cut -f2)
  curl -sS --fail -X PUT -H "Content-Type: application/zip" --data-binary @frontend.zip "$url" || return 1
  aws amplify start-deployment --region "$REGION" --app-id "$APP_ID" --branch-name main --job-id "$job" >/dev/null || return 1
  for _ in $(seq 1 40); do
    status=$(aws amplify get-job --region "$REGION" --app-id "$APP_ID" --branch-name main --job-id "$job" \
      --query job.summary.status --output text) || return 1
    [ "$status" = "SUCCEED" ] && return 0
    [ "$status" = "FAILED" ] && return 1
    sleep 5
  done
  return 1
}

SITE=""
if publish_amplify; then
  SITE="https://main.$APP_ID.amplifyapp.com"
else
  echo "Amplify isn't available in this account; the app is served from API Gateway instead."
fi

echo "==> First test brief (runs the Strands agent on Bedrock)"
curl -sS -X POST "$API/demo/reset" >/dev/null
curl -sS -X POST "$API/demo/brief" -H 'content-type: application/json' -d '{"min_temp":3}' \
  | python3 -c 'import json,sys; d=json.load(sys.stdin)["data"]; print("Written by:", d["composed_by"]); print(d["message_hi"])'

echo
if [ -n "$SITE" ]; then
  echo "Live app:      $SITE"
  echo "Amma's screen: $SITE/?view=amma"
fi
echo "App via API:   $API/   (Amma's screen: $API/?view=amma)"
echo "API:           $API"
echo "Now open your inbox and click 'Confirm subscription' in the AWS Notifications email."
