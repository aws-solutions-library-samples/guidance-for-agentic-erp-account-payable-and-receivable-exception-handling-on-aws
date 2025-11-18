include etc/environment.sh

# infrastructure
infrastructure: infrastructure.package infrastructure.deploy
infrastructure.package:
	sam package --profile ${PROFILE} -t ${INFRASTRUCTURE_TEMPLATE} --output-template-file ${INFRASTRUCTURE_OUTPUT} --s3-bucket ${BUCKET} --s3-prefix ${INFRASTRUCTURE_STACK} --region ${REGION}
infrastructure.deploy:
	sam deploy --profile ${PROFILE} -t ${INFRASTRUCTURE_OUTPUT} --stack-name ${INFRASTRUCTURE_STACK} --parameter-overrides ${INFRASTRUCTURE_PARAMS} --capabilities CAPABILITY_NAMED_IAM --region ${REGION}


# agent packaging
podman: podman.build podman.login podman.tag podman.push
podman.build:
	podman build --platform ${PLATFORM_DEPLOY} -f ${C_DOCKERFILE} -t ${C_TAG} .
podman.login:
	aws ecr --profile ${PROFILE} get-login-password --region ${REGION} | podman login --username AWS --password-stdin ${C_REPO_BASE}
podman.tag:
	podman tag ${C_TAG} ${C_REPO_URI}
podman.push:
	podman push ${C_REPO_URI}

# local testing
local.agent:
	MCP_AGENT_ARN=${MCP_AGENT_ARN} BEARER_TOKEN=${BEARER_TOKEN} uv run agent/agent.py
local.agent.memory:
	uv run agent/app_memory.py
local.podman:
	podman run --platform ${PLATFORM_DEPLOY} -p ${HOST_PORT}:${CONTAINER_PORT} --env-file etc/environment.docker \
		-v ${HOME}/.aws:/home/bedrock_agentcore/.aws:ro \
		-e AWS_PROFILE=${PROFILE} \
		${C_TAG}
local.podman.clean:
	podman container prune -f || true

local.test:
	curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" -d '{"prompt": "What is VO2 max? What is the best way to improve it?"}'
local.test.memory1:
	curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" -d '{"prompt": "My name is ${USER_ID}. What is VO2 max? What is the best way to improve it?"}'
local.test.memory2:
	curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" -d '{"prompt": "What are the ranges of values? What is good for a non-professional but active runner?"}'
local.test.memory3:
	curl -X POST http://localhost:8080/invocations -H "Content-Type: application/json" -d '{"prompt": "What is my name again?"}'

# agent testing
local.agent:
	uv run agent/app.py

inspector:
	npx @modelcontextprotocol/inspector

# optional flags
ENV_VARS_FLAG := $(if $(strip $(ENV_VARS)),--env-vars ${ENV_VARS},)
AUTHORIZE_FLAG := $(if $(strip $(AUTHORIZER_CONFIGURATION)),--authorizer-configuration ${AUTHORIZER_CONFIGURATION})
DESCRIPTION_FLAG := $(if $(strip $(AGENT_DESCRIPTION)),--description ${AGENT_DESCRIPTION})

# agentcore
agentcore.create:
	uv run iac/deploy.py --action create --runtime-name ${AGENT_NAME} --ecr-repo-uri ${C_REPO_URI} --execution-role ${EXECUTION_ROLE} --server-protocol ${SERVER_PROTOCOL} ${ENV_VARS_FLAG} ${AUTHORIZE_FLAG} ${DESCRIPTION_FLAG}
agentcore.update:
	uv run iac/deploy.py --action update --runtime-id ${O_AGENT_ID} --ecr-repo-uri ${C_REPO_URI} --execution-role ${EXECUTION_ROLE} --server-protocol ${SERVER_PROTOCOL} ${ENV_VARS_FLAG} ${AUTHORIZE_FLAG} ${DESCRIPTION_FLAG}
agentcore.invoke:
	uv run iac/deploy.py --action invoke --agent-arn ${O_AGENT_ARN} --agent-version ${O_AGENT_VERSION} --prompt ${P_PROMPT} ${ENV_VARS_FLAG} ${AUTHORIZE_FLAG}
