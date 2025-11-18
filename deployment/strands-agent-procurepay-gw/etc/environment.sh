# aws configuration
# Update these values as needed
PROFILE=default
REGION=us-west-2
BUCKET=bedrock-agentcore-deploy-sources-{ACCOUNTID}-${REGION}
ACCOUNTID={ACCOUNTID}

# infrastructure configuration
P_REPOSITORY_NAME=agentcore/procurepayagent
INFRASTRUCTURE_STACK=agentcore-agent-procurepay-mcpgw
INFRASTRUCTURE_TEMPLATE=iac/infrastructure.yaml
INFRASTRUCTURE_OUTPUT=iac/infrastructure_output.yaml
INFRASTRUCTURE_PARAMS="ParameterKey=repositoryName,ParameterValue=${P_REPOSITORY_NAME}"
O_ECR_REPO=agentcore/procurepayagent
O_ECR_REPO_ARN=arn:aws:ecr:${REGION}:{ACCOUNTID}:repository/agentcore/procurepayagent 
O_ECR_REPO_URI={ACCOUNTID}.dkr.ecr.${REGION}.amazonaws.com/agentcore/procurepayagent
O_AGENT_ROLE_ARN=arn:aws:iam::{ACCOUNTID}:role/{NAMEOFROLE}

# container configuration
C_DOCKERFILE=dockerfile.strands
C_REPO_BASE=${ACCOUNTID}.dkr.ecr.${REGION}.amazonaws.com
C_REPO_IMAGE=${O_ECR_REPO}
C_VERSION=latest
C_TAG=${C_REPO_IMAGE}:${C_VERSION}
C_REPO_URI=${C_REPO_BASE}/${C_REPO_IMAGE}:${C_VERSION}

# strands agent pre-configuration
EXECUTION_ROLE=${O_AGENT_ROLE_ARN}
AGENT_NAME=strands_procurepay
AGENT_DESCRIPTION="A comprehensive agent for ERP users to view and manage purchase orders, invoices, goods receipts, list and process exceptions according to standard operating procedures."
SERVER_PROTOCOL=HTTP

# Bedrock agentcore gateway pre-configuration
GATEWAY_URL=<replace-after-agentcoregateway-creation>
BEARER_TOKEN=<replace-with-fresh-tokens-from-auth-provider>

ENV_VARS='{"AGENT_NAME": "${AGENT_NAME}", "GATEWAY_URL": "${GATEWAY_URL}", "BEARER_TOKEN": "${BEARER_TOKEN}"}'

# agent deployed configuration
O_AGENT_ARN=arn:aws:bedrock-agentcore:${REGION}:{ACCOUNTID}:runtime/{NAMEOFAGENT}
O_AGENT_ID=<replace-after-agent-creation>
O_AGENT_VERSION=DEFAULT

# observability (otel) configuration
export OTEL_METRICS_EXPORTER=none
export OTEL_TRACES_EXPORTER=none
export OTEL_LOGS_EXPORTER=none
export OTEL_RESOURCE_DETECTORS=none

# platform configuration: linux/amd64 | linux/arm64
PLATFORM_DEPLOY=linux/arm64
PLATFORM_LOCAL=linux/arm64
HOST_PORT=8080
CONTAINER_PORT=8080

# end user prompt
P_PROMPT='Show me the list of exceptions in ESCALATED status.'
