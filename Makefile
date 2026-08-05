# ===== ChatGPT Clone — Makefile =====
# Top-level commands for the monorepo. Run `make help` for an overview.

SHELL := /bin/bash

COMPOSE      ?= docker compose
COMPOSE_FILE ?= infra/docker-compose.yml
ENV_FILE     ?= .env

# 兼容 .env 不存在时退化到 .env.example,避免 make 出错
ifeq (,$(wildcard $(ENV_FILE)))
ENV_FILE := .env.example
endif

DC := $(COMPOSE) --env-file $(ENV_FILE) -f $(COMPOSE_FILE)

.DEFAULT_GOAL := help

.PHONY: help
help: ## 显示帮助
	@awk 'BEGIN {FS = ":.*##"; printf "Usage: make <target>\n\nTargets:\n"} \
	/^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

# ---------- Lifecycle ----------
.PHONY: up
up: ## 启动全部 docker-compose 服务(后台)
	$(DC) up -d --build

.PHONY: up-deps
up-deps: ## 仅启动依赖(Postgres + Redis + MinIO),适合本地跑前后端
	$(DC) up -d postgres redis minio

.PHONY: up-obs
up-obs: ## 启动 Pushgateway + Prometheus + Alertmanager + Grafana + Jaeger（需 backend :8000 暴露 /metrics）
	$(DC) up -d --force-recreate pushgateway alertmanager prometheus grafana jaeger

.PHONY: up-deps-obs
up-deps-obs: ## 依赖 + 可观测栈(Postgres/Redis/MinIO/Prometheus/Alertmanager/Grafana/Jaeger)
	$(DC) up -d postgres redis minio
	$(DC) up -d --force-recreate alertmanager prometheus grafana jaeger

.PHONY: up-backup-cron
up-backup-cron: ## 依赖 + 每日定时备份（compose profile backup，默认 03:00）
	$(DC) --profile backup up -d postgres minio backup-cron

.PHONY: setup-docker-proxy
setup-docker-proxy: ## 写入 Docker 代理配置(host.docker.internal:7890)
	bash infra/setup-docker-proxy.sh 7890

.PHONY: pull-deps
pull-deps: ## 预拉依赖镜像(配合代理,见 infra/DOCKER_PROXY.md)
	docker pull pgvector/pgvector:pg16
	docker pull redis:7-alpine
	docker pull minio/minio:latest
	docker pull minio/mc:latest
	docker pull prom/prometheus:v2.55.1
	docker pull prom/alertmanager:v0.27.0
	docker pull grafana/grafana:11.4.0
	docker pull jaegertracing/all-in-one:1.73.0
	docker pull clamav/clamav-debian:1.4
	docker pull langfuse/langfuse:3
	docker pull langfuse/langfuse-worker:3
	docker pull clickhouse/clickhouse-server:24.8
	docker pull cgr.dev/chainguard/minio:latest

.PHONY: test-proxy
test-proxy: ## 测试 7890 代理是否可达外网
	@curl -x http://127.0.0.1:7890 -sS -o /dev/null -w "proxy google: HTTP %{http_code}\n" --connect-timeout 8 https://www.google.com || echo "proxy failed"
	@curl -sS -o /dev/null -w "direct google: HTTP %{http_code}\n" --connect-timeout 5 https://www.google.com 2>/dev/null || echo "direct failed (expected if no VPN)"

.PHONY: down
down: ## 停止全部服务
	$(DC) down

.PHONY: restart
restart: down up ## 重启全部服务

.PHONY: logs
logs: ## 实时跟随所有服务日志
	$(DC) logs -f --tail=200

.PHONY: ps
ps: ## 查看服务状态
	$(DC) ps

# ---------- Health ----------
.PHONY: health
health: ## 调用后端 /health/summary 一次性体检
	@curl -fsS http://localhost:8000/health/summary | jq . || echo "health check failed"

.PHONY: smoke
smoke: ## 跑 Bruno 健康度 smoke 集合
	@if command -v bru >/dev/null 2>&1; then \
		cd infra/health-smoke && bru run --env local; \
	else \
		echo "[skip] Bruno CLI 未安装。安装:npm i -g @usebruno/cli"; \
	fi

.PHONY: health-tools-live-smoke
health-tools-live-smoke: ## 需 backend :8000 — curl 全部 /health/tools/* + summary + security
	@chmod +x infra/health-smoke/curl-all-tools.sh
	@bash infra/health-smoke/curl-all-tools.sh

.PHONY: live-smoke
live-smoke: health-tools-live-smoke ## 别名：live 后端工具链 health curl 验收

.PHONY: ops-live-smoke
ops-live-smoke: ## 可观测栈 live：Prometheus/Grafana/Jaeger + trace（需 up-obs + make be）
	@$(MAKE) obs-smoke
	@$(MAKE) trace-smoke

.PHONY: obs-smoke
obs-smoke: ## 验证 Prometheus/Alertmanager/Grafana 已就绪且抓到 backend metrics
	@echo "→ Alertmanager ready"; \
	curl -fsS http://localhost:9093/-/ready >/dev/null
	@echo "→ Prometheus ready"; \
	curl -fsS http://localhost:9090/-/ready >/dev/null
	@echo "→ Prometheus alert rules loaded"; \
	RULES=$$(curl -fsS http://localhost:9090/api/v1/rules \
		| jq -r '[.data.groups[]?.rules[]?] | length'); \
	if [ "$$RULES" = "0" ] || [ -z "$$RULES" ]; then \
		echo "FAIL: no alert rules loaded — check infra/prometheus/alert_rules.yml"; \
		exit 1; \
	fi; \
	echo "OK: $$RULES alert rule(s)"
	@echo "→ Grafana health"; \
	curl -fsS http://localhost:3001/api/health | jq .
	@echo "→ Backend scrape target (wait up to 30s)"; \
	for i in $$(seq 1 10); do \
		UP=$$(curl -fsS -G 'http://localhost:9090/api/v1/query' \
			--data-urlencode 'query=up' \
			| jq -r '[.data.result[] | select(.metric.job | startswith("backend")) | select(.value[1]=="1")] | length'); \
		if [ "$$UP" != "0" ] && [ -n "$$UP" ]; then \
			echo "OK: $$UP backend target(s) UP"; \
			curl -fsS -G 'http://localhost:9090/api/v1/query' \
				--data-urlencode 'query=http_requests_total' \
				| jq -e '.data.result | length >= 0' >/dev/null; \
			echo "OK: Prometheus query works"; \
			exit 0; \
		fi; \
		sleep 3; \
	done; \
	echo "FAIL: no backend scrape target UP — run LLM_MOCK_MODE=always make be on :8000"; \
	exit 1

.PHONY: alerts-notify-smoke
alerts-notify-smoke: ## 发送测试告警到 Alertmanager（Slack / PagerDuty 按 .env 推送）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	curl -fsS http://localhost:9093/-/ready >/dev/null; \
	STAMP=$$(date -u +%Y-%m-%dT%H:%M:%SZ); \
	curl -fsS -X POST http://localhost:9093/api/v2/alerts \
	  -H 'Content-Type: application/json' \
	  -d "[{\"labels\":{\"alertname\":\"AlertsNotifySmoke\",\"severity\":\"warning\",\"instance\":\"smoke\"},\"annotations\":{\"summary\":\"chatgpt-clone alerts-notify-smoke\",\"description\":\"Test notification from make alerts-notify-smoke\"},\"startsAt\":\"$$STAMP\"}]"; \
	NOTIFY="UI only — configure SLACK_WEBHOOK_URL and/or PAGERDUTY_ROUTING_KEY"; \
	if [ -n "$${SLACK_WEBHOOK_URL:-}" ]; then NOTIFY="Slack $${SLACK_CHANNEL:-#alerts}"; fi; \
	if [ -n "$${PAGERDUTY_ROUTING_KEY:-}" ]; then \
	  if [ "$$NOTIFY" != "UI only — configure SLACK_WEBHOOK_URL and/or PAGERDUTY_ROUTING_KEY" ]; then \
	    NOTIFY="$$NOTIFY + PagerDuty"; \
	  else NOTIFY="PagerDuty"; fi; \
	fi; \
	echo "OK: test alert posted ($$NOTIFY) — http://localhost:9093"

.PHONY: alerts-pagerduty-smoke
alerts-pagerduty-smoke: alertmanager-config-smoke ## PagerDuty 配置渲染 + amtool 校验 + critical 测试告警
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	if [ -z "$${PAGERDUTY_ROUTING_KEY:-}" ]; then \
	  echo "→ PagerDuty routing key unset — config render only (set PAGERDUTY_ROUTING_KEY for live delivery)"; \
	  exit 0; \
	fi; \
	echo "→ restart alertmanager with PagerDuty"; \
	$(DC) up -d --force-recreate alertmanager >/dev/null; \
	sleep 4; \
	docker logs chatgpt-clone-alertmanager-1 2>&1 | tail -3; \
	curl -fsS http://localhost:9093/-/ready >/dev/null; \
	STAMP=$$(date -u +%Y-%m-%dT%H:%M:%SZ); \
	curl -fsS -X POST http://localhost:9093/api/v2/alerts \
	  -H 'Content-Type: application/json' \
	  -d "[{\"labels\":{\"alertname\":\"PagerDutySmoke\",\"severity\":\"critical\",\"instance\":\"smoke\"},\"annotations\":{\"summary\":\"chatgpt-clone PagerDuty smoke\",\"description\":\"Critical test alert from make alerts-pagerduty-smoke\"},\"startsAt\":\"$$STAMP\"}]"; \
	echo "OK: critical alert posted — check PagerDuty Incidents and http://localhost:9093"

.PHONY: alertmanager-config-smoke
alertmanager-config-smoke: ## 校验 Alertmanager 模板渲染（UI / Slack / PagerDuty / combined）
	@chmod +x scripts/alertmanager-config-smoke.sh
	@bash scripts/alertmanager-config-smoke.sh

.PHONY: trace-smoke
trace-smoke: ## 验证 Jaeger 收到 backend trace（frontend 需 NEXT_PUBLIC_OTEL_* + 浏览器操作）
	@echo "→ Jaeger UI"; \
	curl -fsS http://localhost:16686/ >/dev/null
	@echo "→ Backend tracing status"; \
	STATUS=$$(curl -fsS http://localhost:8000/ | jq -r '.tracing'); \
	if [ "$$STATUS" != "enabled" ]; then \
		echo "FAIL: backend tracing is $$STATUS — set OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 in .env (only once!) and restart make be"; \
		exit 1; \
	fi
	@echo "→ Generate traced request (/health/summary)"; \
	curl -fsS http://localhost:8000/health/summary >/dev/null
	@echo "→ Wait for OTLP export (up to 30s)"; \
	for i in $$(seq 1 10); do \
		if curl -fsS http://localhost:16686/api/services \
			| jq -e '.data | index("chatgpt-clone-backend") != null' >/dev/null; then \
			echo "OK: chatgpt-clone-backend registered in Jaeger"; \
			echo "→ Frontend: set NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT=/api/otel in .env, restart make fe, use UI"; \
			echo "   Then Jaeger should show chatgpt-clone-frontend linked to backend spans"; \
			exit 0; \
		fi; \
		sleep 3; \
	done; \
	echo "FAIL: service not in Jaeger after 30s — check backend logs for OpenTelemetry"; \
	exit 1

.PHONY: langfuse-up
langfuse-up: ## 启动 Langfuse 自建栈（:3100，与 chatgpt postgres/redis 端口隔离）
	@[ -f infra/langfuse/.env ] || cp infra/langfuse/.env.example infra/langfuse/.env
	docker compose --env-file infra/langfuse/.env -f infra/langfuse/docker-compose.yml up -d

.PHONY: langfuse-down
langfuse-down: ## 停止 Langfuse 自建栈
	docker compose --env-file infra/langfuse/.env -f infra/langfuse/docker-compose.yml down

.PHONY: langfuse-reset
langfuse-reset: ## 停止并清除 Langfuse 数据卷（修复 unhealthy 后使用）
	docker compose --env-file infra/langfuse/.env -f infra/langfuse/docker-compose.yml down -v

.PHONY: langfuse-sync-env
langfuse-sync-env: ## 将 headless-init keys 写入项目根 .env
	@bash infra/langfuse/sync-project-env.sh

.PHONY: langfuse-setup
langfuse-setup: langfuse-up langfuse-sync-env ## 启动 Langfuse + 等待 healthy + 同步 .env
	@echo "→ waiting for Langfuse UI (up to 5min)..."; \
	HOST=$$(grep '^NEXTAUTH_URL=' infra/langfuse/.env 2>/dev/null | cut -d= -f2- || echo http://localhost:3100); \
	for i in $$(seq 1 60); do \
		if curl -fsS "$$HOST/api/public/health" >/dev/null 2>&1; then \
			echo "OK: Langfuse ready at $$HOST"; \
			echo ""; \
			echo "Next: restart backend to load LANGFUSE_* from .env"; \
			echo "  LLM_MOCK_MODE=always make be"; \
			echo "Then:"; \
			echo "  command make langfuse-seed && command make langfuse-smoke"; \
			echo "UI login: admin@langfuse.local / Langfuse@123456"; \
			exit 0; \
		fi; \
		sleep 5; \
	done; \
	echo "FAIL: Langfuse not healthy at $$HOST — run: docker compose -f infra/langfuse/docker-compose.yml logs langfuse-web"; \
	exit 1

.PHONY: langfuse-smoke
langfuse-smoke: ## 验证 Langfuse 可达且 backend 可发 test trace
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	if [ -z "$$LANGFUSE_HOST" ]; then \
		echo "FAIL: LANGFUSE_HOST not set in .env"; exit 1; \
	fi; \
	echo "→ Langfuse health ($$LANGFUSE_HOST)"; \
	curl -fsS "$$LANGFUSE_HOST/api/public/health" >/dev/null; \
	echo "→ Backend langfuse status"; \
	STATUS=$$(curl -fsS http://localhost:8000/ | jq -r '.langfuse'); \
	if [ "$$STATUS" != "enabled" ]; then \
		echo "FAIL: backend langfuse is $$STATUS — set LANGFUSE_HOST + keys in .env and restart make be"; \
		exit 1; \
	fi; \
	cd backend && uv run python -m scripts.langfuse_smoke

.PHONY: langfuse-seed
langfuse-seed: ## 在 Langfuse 创建默认 Prompt（评测基线）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run python -m scripts.langfuse_seed

# ---------- Security (Phase 6.3) ----------
.PHONY: up-security
up-security: ## 启动 ClamAV + Vault dev（profile security）
	$(DC) --profile security up -d clamav vault

.PHONY: up-vault
up-vault: ## 仅启动 Vault dev 模式（:8200）
	$(DC) --profile security up -d vault

.PHONY: vault-seed
vault-seed: up-vault ## 向 dev Vault 写入 secret/chatgpt-clone
	@chmod +x infra/security/vault/seed-dev.sh
	@ENV_FILE=$(ENV_FILE) bash infra/security/vault/seed-dev.sh

.PHONY: vault-smoke
vault-smoke: vault-seed ## Vault 健康 + KV 读取验收
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	ADDR="$${VAULT_ADDR:-http://127.0.0.1:8200}"; \
	TOKEN="$${VAULT_DEV_ROOT_TOKEN:-dev-root-token}"; \
	echo "→ vault health"; \
	curl -fsS -H "X-Vault-Token: $$TOKEN" "$$ADDR/v1/sys/health" | jq -e '.initialized == true' >/dev/null; \
	echo "→ kv get secret/chatgpt-clone"; \
	curl -fsS -H "X-Vault-Token: $$TOKEN" "$$ADDR/v1/secret/data/chatgpt-clone" \
	  | jq -e '.data.data.database_url != null' >/dev/null; \
	echo "OK: vault-smoke passed"

.PHONY: security-smoke
security-smoke: ## 验证 Prompt 注入拦截 + /health/security
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	echo "→ /health/security"; \
	curl -fsS http://localhost:8000/health/security | jq -e '.status != "down"' >/dev/null; \
	cd backend && uv run python -m scripts.security_smoke

.PHONY: clamav-smoke
clamav-smoke: up-security ## EICAR 病毒扫描（需 ClamAV 就绪）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && CLAMAV_ENABLED=always uv run python -m scripts.clamav_smoke

.PHONY: moderation-providers-smoke
moderation-providers-smoke: ## Azure/Aliyun 内容审核 provider 单测（httpx mock）
	@cd backend && uv run pytest tests/test_moderation.py tests/test_moderation_providers.py -q
	@echo "OK: moderation-providers-smoke passed"

# ---------- Backup & Compliance (Phase 6.4) ----------
BACKUP_DIR ?= backups

.PHONY: sandbox-smoke
sandbox-smoke: ## Docker Python 沙箱 + /health/tools/sandbox
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	echo "→ /health/tools/sandbox"; \
	curl -fsS http://localhost:8000/health/tools/sandbox | jq -e '.status != "down"' >/dev/null; \
	cd backend && uv run python -m scripts.sandbox_smoke

.PHONY: mcp-smoke
mcp-smoke: ## MCP mock 工具 + /health/tools/mcp
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	echo "→ /health/tools/mcp"; \
	curl -fsS http://localhost:8000/health/tools/mcp | jq -e '.status != "down"' >/dev/null; \
	cd backend && MCP_MOCK_MODE=always uv run python -m scripts.mcp_smoke

.PHONY: image-gen-smoke
image-gen-smoke: ## 文生图 mock + /health/tools/image_gen
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	echo "→ /health/tools/image_gen"; \
	curl -fsS http://localhost:8000/health/tools/image_gen | jq -e '.status != "down"' >/dev/null; \
	cd backend && IMAGE_GEN_MOCK_MODE=always uv run python -m scripts.image_gen_smoke

.PHONY: vision-smoke
vision-smoke: ## Qwen-VL 注册 + /health/tools/vision
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && LLM_MOCK_MODE=always uv run python -m scripts.vision_smoke; \
	if curl -fsS http://localhost:8000/health/tools/vision >/dev/null 2>&1; then \
	  curl -fsS http://localhost:8000/health/tools/vision | jq -e '.status != "down" and (.detail | test("Qwen"))' >/dev/null; \
	  echo "OK: /health/tools/vision live"; \
	else \
	  echo "OK: vision-smoke passed (backend not running — unit tests only)"; \
	fi

.PHONY: token-plan-smoke
token-plan-smoke: ## Hy Token Plan 骨架 + /health/tools/token_plan
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run pytest tests/test_hunyuan_token_plan.py -q && uv run python -m scripts.token_plan_smoke; \
	if curl -fsS http://localhost:8000/health/tools/token_plan >/dev/null 2>&1; then \
	  curl -fsS http://localhost:8000/health/tools/token_plan | jq -e '.status != "down" and (.detail | test("hy3-preview"))' >/dev/null; \
	  echo "OK: /health/tools/token_plan live"; \
	else \
	  echo "OK: token-plan-smoke passed (backend not running — unit tests only)"; \
	fi

.PHONY: token-plan-live
token-plan-live: ## Hy3 preview 真实 API 联调（需 .env HUNYUAN_TOKEN_PLAN_API_KEY）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run python -m scripts.token_plan_live

.PHONY: agent-fc-live
agent-fc-live: token-plan-live ## FC + Hy3 preview 真实联调（可选，依赖 Token Plan key）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run python -m scripts.agent_fc_live

.PHONY: search-live
search-live: ## Tavily 联网搜索真实 API（需 .env TAVILY_API_KEY）
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run python -m scripts.search_live

.PHONY: agent-fc-smoke
agent-fc-smoke: ## Agent FC 注册表 + /health/tools/agent_fc
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd backend && uv run pytest tests/test_agent_fc.py -q && uv run python -m scripts.agent_fc_smoke; \
	if curl -fsS http://localhost:8000/health/tools/agent_fc >/dev/null 2>&1; then \
	  curl -fsS http://localhost:8000/health/tools/agent_fc | jq -e '.status == "ok" and (.detail | test("calculator"))' >/dev/null; \
	  echo "OK: /health/tools/agent_fc live"; \
	else \
	  echo "OK: agent-fc-smoke passed (backend not running — unit tests only)"; \
	fi

.PHONY: release-smoke
release-smoke: ## Phase 5 工具链聚合 smoke（无需外网 / 可选 backend live）
	@$(MAKE) agent-fc-smoke
	@$(MAKE) token-plan-smoke
	@$(MAKE) vision-smoke
	@$(MAKE) image-gen-smoke
	@$(MAKE) mcp-smoke
	@$(MAKE) sandbox-smoke
	@echo "OK: release-smoke passed"

.PHONY: backup-pg
backup-pg: ## pg_dump Postgres → backups/chatgpt-*.sql.gz
	@chmod +x infra/backup/pg-backup.sh
	@ENV_FILE=$(ENV_FILE) BACKUP_DIR=$(BACKUP_DIR) bash infra/backup/pg-backup.sh

.PHONY: backup-minio
backup-minio: ## mc mirror MinIO bucket → backups/minio/
	@chmod +x infra/backup/minio-backup.sh
	@ENV_FILE=$(ENV_FILE) BACKUP_DIR=$(BACKUP_DIR) bash infra/backup/minio-backup.sh

.PHONY: backup-all
backup-all: ## Postgres + MinIO 一次性备份
	@chmod +x infra/backup/backup-all.sh infra/backup/pg-backup.sh infra/backup/minio-backup.sh
	@ENV_FILE=$(ENV_FILE) BACKUP_DIR=$(BACKUP_DIR) bash infra/backup/backup-all.sh

.PHONY: backup-smoke
backup-smoke: backup-pg ## 创建备份并校验 gzip
	@LATEST=$$(ls -t $(BACKUP_DIR)/chatgpt-*.sql.gz 2>/dev/null | head -1); \
	if [ -z "$$LATEST" ]; then echo "FAIL: no backup file"; exit 1; fi; \
	gzip -t "$$LATEST"; \
	echo "OK: backup-smoke passed ($$LATEST)"

.PHONY: backup-all-smoke
backup-all-smoke: backup-all ## Postgres + MinIO 备份并校验产物
	@PG=$$(ls -t $(BACKUP_DIR)/chatgpt-*.sql.gz 2>/dev/null | head -1); \
	MINIO=$$(ls -td $(BACKUP_DIR)/minio/chatgpt-files-* 2>/dev/null | head -1); \
	if [ -z "$$PG" ]; then echo "FAIL: no pg backup"; exit 1; fi; \
	if [ -z "$$MINIO" ]; then echo "FAIL: no minio backup dir"; exit 1; fi; \
	gzip -t "$$PG"; \
	echo "OK: backup-all-smoke passed pg=$$PG minio=$$MINIO"

.PHONY: backup-helm-smoke
backup-helm-smoke: ## 渲染 Helm 备份 CronJob 模板（backup.enabled=true）
	@helm template backup-test infra/helm/chatgpt-clone \
		--set backup.enabled=true \
		| grep -E 'kind: (CronJob|PersistentVolumeClaim)' >/dev/null
	@echo "OK: backup-helm-smoke passed"

.PHONY: backup-s3-smoke
backup-s3-smoke: ## Postgres+MinIO 备份并上传到 S3 兼容存储（默认 MinIO offsite bucket）
	@chmod +x infra/backup/*.sh
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	ENDPOINT="$${BACKUP_S3_ENDPOINT:-http://host.docker.internal:9000}"; \
	BUCKET="$${BACKUP_S3_BUCKET:-chatgpt-backups-offsite}"; \
	USER="$${BACKUP_S3_ACCESS_KEY:-$${MINIO_ROOT_USER:-minioadmin}}"; \
	PASS="$${BACKUP_S3_SECRET_KEY:-$${MINIO_ROOT_PASSWORD:-minioadmin}}"; \
	echo "→ ensure offsite bucket $$BUCKET"; \
	docker run --rm --add-host host.docker.internal:host-gateway --entrypoint /bin/sh minio/mc:latest -c \
	  "mc alias set local '$$ENDPOINT' '$$USER' '$$PASS' && mc mb -p local/$$BUCKET 2>/dev/null || true"; \
	echo "→ backup-all + S3 upload + metrics"; \
	BACKUP_S3_ENABLED=true \
	BACKUP_S3_ENDPOINT="$$ENDPOINT" \
	BACKUP_S3_BUCKET="$$BUCKET" \
	BACKUP_S3_ACCESS_KEY="$$USER" \
	BACKUP_S3_SECRET_KEY="$$PASS" \
	BACKUP_METRICS_ENABLED=true \
	BACKUP_PUSHGATEWAY_URL="$${BACKUP_PUSHGATEWAY_URL:-http://127.0.0.1:9091}" \
	ENV_FILE=$(ENV_FILE) BACKUP_DIR=$(BACKUP_DIR) bash infra/backup/backup-all.sh; \
	echo "→ verify S3 objects"; \
	OBJECTS=$$(docker run --rm --add-host host.docker.internal:host-gateway --entrypoint /bin/sh minio/mc:latest -c \
	  "mc alias set local '$$ENDPOINT' '$$USER' '$$PASS' && mc ls -r local/$$BUCKET" | wc -l | tr -d ' '); \
	if [ "$$OBJECTS" = "0" ]; then echo "FAIL: no objects in s3://$$BUCKET"; exit 1; fi; \
	echo "OK: $$OBJECTS object(s) in s3://$$BUCKET"

.PHONY: backup-prod-smoke
backup-prod-smoke: backup-s3-smoke ## S3 离站备份 + Pushgateway 指标 + Prometheus 告警规则
	@echo "→ Pushgateway ready"; \
	curl -fsS http://localhost:9091/-/ready >/dev/null
	@echo "→ Prometheus backup metrics"; \
	for i in $$(seq 1 12); do \
	  TS=$$(curl -fsS -G 'http://localhost:9090/api/v1/query' \
	    --data-urlencode 'query=backup_last_success_timestamp{job="chatgpt_backup"}' \
	    | jq -r '.data.result[0].value[1] // empty'); \
	  if [ -n "$$TS" ] && [ "$$TS" != "0" ]; then \
	    echo "OK: backup_last_success_timestamp=$$TS"; \
	    break; \
	  fi; \
	  if [ "$$i" = "12" ]; then \
	    echo "FAIL: backup_last_success_timestamp not in Prometheus after 60s"; exit 1; \
	  fi; \
	  sleep 5; \
	done
	@echo "→ backup alert rules loaded"; \
	BACKUP_RULES=$$(curl -fsS http://localhost:9090/api/v1/rules \
	  | jq -r '[.data.groups[]?.rules[]? | select(.name | startswith("Backup"))] | length'); \
	if [ "$$BACKUP_RULES" -lt 2 ]; then \
	  echo "FAIL: expected Backup* alert rules, got $$BACKUP_RULES"; exit 1; \
	fi; \
	echo "OK: backup-prod-smoke passed ($$BACKUP_RULES backup alert rule(s))"

.PHONY: compliance-smoke
compliance-smoke: ## 注册用户 → 导出 JSON → 删除账号
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	curl -fsS http://localhost:8000/ | jq -e '.compliance.export == "enabled"' >/dev/null; \
	cd backend && uv run python -m scripts.compliance_smoke

.PHONY: loadtest-smoke
loadtest-smoke: ## k6 压测 /health/summary（需 k6 与 backend :8000）
	@command -v k6 >/dev/null 2>&1 || (echo "k6 not installed — brew install k6" && exit 1); \
	k6 run infra/loadtest/k6/health-summary.js

# ---------- Helm (Phase 6.1) ----------
HELM_CHART ?= infra/helm/chatgpt-clone

.PHONY: helm-lint
helm-lint: ## Helm chart lint
	@command -v helm >/dev/null 2>&1 || (echo "helm not installed — brew install helm" && exit 1)
	helm lint $(HELM_CHART)

.PHONY: helm-template
helm-template: ## Render Helm manifests (dry-run)
	@command -v helm >/dev/null 2>&1 || (echo "helm not installed — brew install helm" && exit 1)
	helm template chatgpt-clone $(HELM_CHART) > /dev/null
	@echo "OK: helm template rendered"

.PHONY: helm-smoke
helm-smoke: helm-lint helm-template ## Lint + template + assert core resources
	@helm template chatgpt-clone $(HELM_CHART) | grep -q 'kind: Deployment'
	@helm template chatgpt-clone $(HELM_CHART) | grep -c 'kind: Deployment' | grep -q '^2$$'
	@helm template chatgpt-clone $(HELM_CHART) | grep -q 'path: /health/live'
	@helm template chatgpt-clone $(HELM_CHART) | grep -q 'path: /health/ready'
	@echo "OK: helm-smoke passed (2 Deployments, health probes present)"

.PHONY: helm-smoke-autoscale
helm-smoke-autoscale: helm-lint ## 验证 HPA + PDB 模板（values-kind.yaml）
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-kind.yaml | grep -c 'kind: HorizontalPodAutoscaler' | grep -q '^2$$'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-kind.yaml | grep -c 'kind: PodDisruptionBudget' | grep -q '^2$$'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-kind.yaml | grep -q 'averageUtilization: 80'
	@echo "OK: helm-smoke-autoscale passed (2 HPA, 2 PDB)"

.PHONY: helm-rollouts-smoke
helm-rollouts-smoke: helm-lint ## 验证 Argo Rollouts 模板（canary + blueGreen）
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		| grep -c '^kind: Rollout' | grep -q '^2$$'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		| grep -q 'canaryService'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		| grep -q 'stableService'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		| grep -c '^kind: Deployment' | grep -q '^0$$'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		--set rollouts.strategy=blueGreen | grep -q 'activeService'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-rollouts.yaml \
		--set rollouts.strategy=blueGreen | grep -q 'previewService'
	@echo "OK: helm-rollouts-smoke passed (2 Rollouts, canary + blueGreen strategies)"

.PHONY: helm-security-smoke
helm-security-smoke: helm-lint ## WAF Ingress annotations + Vault ExternalSecret 模板
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'nginx.ingress.kubernetes.io/enable-modsecurity'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'nginx.ingress.kubernetes.io/enable-owasp-core-rules'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'kind: ExternalSecret'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'kind: ClusterSecretStore'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -c 'kind: Secret' | grep -q '^1$$'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'name: chatgpt-clone-secrets'
	@helm template chatgpt-clone $(HELM_CHART) -f $(HELM_CHART)/values-security.yaml \
		| grep -q 'remoteRef:' 
	@echo "OK: helm-security-smoke passed (WAF + ExternalSecret + vault-token)"

# ---------- kind (local Kubernetes) ----------
KIND_CLUSTER ?= chatgpt-clone
KIND_CONTEXT ?= kind-$(KIND_CLUSTER)
# Mac ARM: DOCKER_DEFAULT_PLATFORM=linux/amd64 breaks kind (apiserver never healthy)
# kind v0.31 defaults to K8s 1.35 — too heavy for Docker Desktop; pin lighter image
KIND_NODE_IMAGE ?= kindest/node:v1.31.14@sha256:6f86cf509dbb42767b6e79debc3f2c32e4ee01386f0489b3b2be24b0a55aac2b
KIND_CREATE_OPTS ?= --wait 900s --image $(KIND_NODE_IMAGE)

.PHONY: kind-preflight
kind-preflight: ## 检查 Docker / 架构（kind 失败时先跑这个）
	@command -v docker >/dev/null 2>&1 || (echo "ERROR: install Docker Desktop" && exit 1)
	@docker info >/dev/null 2>&1 || (echo "ERROR: Docker is not running. Start Docker Desktop and retry." && exit 1)
	@if [ -n "$$DOCKER_DEFAULT_PLATFORM" ] && [ "$$DOCKER_DEFAULT_PLATFORM" != "linux/arm64" ] && [ "$$(uname -m)" = "arm64" ]; then \
		echo "WARN: DOCKER_DEFAULT_PLATFORM=$$DOCKER_DEFAULT_PLATFORM can break kind on Apple Silicon."; \
		echo "      Fix: unset DOCKER_DEFAULT_PLATFORM  (or export DOCKER_DEFAULT_PLATFORM=linux/arm64)"; \
	fi
	@mem=$$(docker info 2>/dev/null | awk -F': ' '/Total Memory/{print $$2}' | tr -d ' '); \
	if echo "$$mem" | grep -qi 'gib'; then \
		mem_gb=$$(echo "$$mem" | sed 's/GiB//'); \
		if [ "$${mem_gb%%.*}" -lt 8 ] 2>/dev/null; then \
			echo "WARN: Docker memory $$mem — kind needs >= 8GiB; increase in Docker Desktop → Resources"; \
		fi; \
	fi
	@running=$$(docker ps -q 2>/dev/null | wc -l | tr -d ' '); \
	if [ "$$running" -gt 8 ] 2>/dev/null; then \
		echo "WARN: $$running containers running — stop extras before kind-create (make down)"; \
	fi
	@echo "Node image: $(KIND_NODE_IMAGE)"
	@echo "OK: kind-preflight passed"

.PHONY: kind-create
kind-create: kind-preflight ## 创建 kind 集群（不健康时自动重建）
	@command -v kind >/dev/null 2>&1 || (echo "install: brew install kind" && exit 1)
	@set +e; \
	_kind_create() { \
		env -u DOCKER_DEFAULT_PLATFORM kind create cluster \
			--name $(KIND_CLUSTER) \
			--config infra/kind/kind-config.yaml \
			$(KIND_CREATE_OPTS); \
	}; \
	_kind_wait_ready() { \
		if ! docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qx '$(KIND_CLUSTER)-control-plane'; then \
			echo "ERROR: control-plane container missing — kind create failed completely"; \
			return 1; \
		fi; \
		i=1; while [ $$i -le 24 ]; do \
			kind export kubeconfig --name $(KIND_CLUSTER) 2>/dev/null || true; \
			if kubectl --context $(KIND_CONTEXT) get nodes --request-timeout=15s >/dev/null 2>&1; then return 0; fi; \
			echo "Waiting for API ready ($$i/24)..."; sleep 15; i=$$((i+1)); \
		done; return 1; \
	}; \
	if kind get clusters 2>/dev/null | grep -qx '$(KIND_CLUSTER)'; then \
		echo "kind cluster '$(KIND_CLUSTER)' already exists"; \
		kind export kubeconfig --name $(KIND_CLUSTER); \
		if kubectl --context $(KIND_CONTEXT) get nodes --request-timeout=15s >/dev/null 2>&1; then \
			echo "Cluster already healthy"; \
		else \
			echo "Cluster unhealthy, deleting and recreating..."; \
			kind delete cluster --name $(KIND_CLUSTER) || true; \
			sleep 3; \
			_kind_create || echo "WARN: kind create returned error — checking if API comes up anyway..."; \
		fi; \
	else \
		_kind_create || echo "WARN: kind create returned error — checking if API comes up anyway..."; \
	fi; \
	kind export kubeconfig --name $(KIND_CLUSTER); \
	if ! _kind_wait_ready; then \
		echo ""; \
		echo "ERROR: kind cluster failed (apiserver healthz never passed)."; \
		echo "  Docker Desktop on Mac often needs >= 8GiB RAM for kind."; \
		echo "  Skip kind for now — Phase 6.1 Helm MVP works without it:"; \
		echo "    make helm-smoke && make up-deps migrate seed && make e2e"; \
		echo "  Or try: Docker 8GiB + Restart, make down, make kind-delete, make kind-create"; \
		exit 1; \
	fi; \
	kubectl --context $(KIND_CONTEXT) get nodes; \
	echo "OK: kind cluster ready ($(KIND_CONTEXT))"

.PHONY: kind-doctor
kind-doctor: ## 快速诊断 apiserver 卡住（在另一终端跑）
	@echo "=== Docker ==="
	@docker info 2>/dev/null | grep -E 'Operating System|Total Memory|CPUs|Architecture' || echo "Docker not reachable"
	@echo "=== kind clusters ==="
	@kind get clusters 2>&1 || true
	@echo "=== control-plane container ==="
	@docker ps -a --filter name=$(KIND_CLUSTER)-control-plane --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}' 2>/dev/null || true
	@echo "=== apiserver/etcd logs (last 20 lines) ==="
	@docker exec $(KIND_CLUSTER)-control-plane crictl ps -a 2>/dev/null | grep -E 'kube-apiserver|etcd' || echo "(container not running — cluster create failed mid-way)"
	@for c in $$(docker exec $(KIND_CLUSTER)-control-plane crictl ps -a -q --name kube-apiserver 2>/dev/null); do \
		echo "--- kube-apiserver $$c ---"; \
		docker exec $(KIND_CLUSTER)-control-plane crictl logs --tail=20 $$c 2>/dev/null; \
	done || true
	@for c in $$(docker exec $(KIND_CLUSTER)-control-plane crictl ps -a -q --name etcd 2>/dev/null); do \
		echo "--- etcd $$c ---"; \
		docker exec $(KIND_CLUSTER)-control-plane crictl logs --tail=20 $$c 2>/dev/null; \
	done || true

.PHONY: kind-diagnose
kind-diagnose: ## 导出 kind 日志（apiserver 启动失败时用）
	@kind export logs --name $(KIND_CLUSTER) ./.kind-logs 2>/dev/null || true
	@echo "Logs written to ./.kind-logs (see nodes/*/kubelet.log, containers/*apiserver*)"

.PHONY: kind-delete
kind-delete: ## 删除 kind 集群
	@kind delete cluster --name $(KIND_CLUSTER) 2>/dev/null || true

.PHONY: kind-build-images
kind-build-images: ## 构建 backend/frontend 镜像 (tag: local)
	docker build -t chatgpt-clone-backend:local -f backend/backend.Dockerfile --target runtime backend
	docker build -t chatgpt-clone-frontend:local -f frontend/Dockerfile --target runner frontend

.PHONY: kind-load-images
kind-load-images: ## 将 local 镜像导入 kind
	@kind get clusters 2>/dev/null | grep -qx '$(KIND_CLUSTER)' || (echo "run: make kind-create" && exit 1)
	kind load docker-image chatgpt-clone-backend:local --name $(KIND_CLUSTER)
	kind load docker-image chatgpt-clone-frontend:local --name $(KIND_CLUSTER)

.PHONY: kind-install
kind-install: ## Helm 安装到 kind（使用 values-kind.yaml）
	@command -v helm >/dev/null 2>&1 || (echo "install: brew install helm" && exit 1)
	helm upgrade --install chatgpt-clone $(HELM_CHART) \
		-f $(HELM_CHART)/values-kind.yaml \
		--kube-context $(KIND_CONTEXT)

.PHONY: kind-wait
kind-wait: ## 等待 kind 内 Deployment 就绪
	kubectl --context $(KIND_CONTEXT) rollout status deployment/chatgpt-clone-backend --timeout=180s
	kubectl --context $(KIND_CONTEXT) rollout status deployment/chatgpt-clone-frontend --timeout=180s

.PHONY: kind-smoke
kind-smoke: ## 集群内 curl 后端 /health/live
	kubectl --context $(KIND_CONTEXT) run curl-smoke-$$(date +%s) --rm -i --restart=Never \
		--image=curlimages/curl:8.5.0 -- \
		curl -fsS http://chatgpt-clone-backend:8000/health/live
	@echo "OK: kind-smoke passed"

.PHONY: kind-port-forward
kind-port-forward: ## 端口转发 backend:8000 frontend:3000（前台运行）
	@echo "Forward: http://localhost:8000 (API)  http://localhost:3000 (UI)"
	kubectl --context $(KIND_CONTEXT) port-forward svc/chatgpt-clone-backend 8000:8000 & \
	kubectl --context $(KIND_CONTEXT) port-forward svc/chatgpt-clone-frontend 3000:3000

.PHONY: kind-up
kind-up: kind-create up-deps migrate seed kind-build-images kind-load-images kind-install kind-wait kind-smoke ## kind 一键：集群+依赖+迁移+部署+smoke

.PHONY: skip-kind-up
skip-kind-up: helm-smoke up-deps migrate seed ## 无 kind：Helm smoke + 依赖 + 迁移 + seed
	@echo "OK: skip-kind-up ready (Helm + Postgres/Redis/MinIO + DB)"
	@echo "  Mac Colima 推荐 k3d: make k3d-up"
	@echo "  Terminal 2: LLM_MOCK_MODE=always make be"
	@echo "  Terminal 3: make e2e"

# ---------- k3d (local Kubernetes — Mac/Colima 推荐) ----------
K3D_CLUSTER ?= chatgpt-clone
K3D_CONTEXT ?= k3d-$(K3D_CLUSTER)
K3D_API_PORT ?= 6550
K3D_DOCKER_CONFIG ?= /tmp/docker-noproxy-chatgpt

.PHONY: k3d-preflight
k3d-preflight: ## 检查 docker/k3d/kubectl/helm（Colima 本地 K8s）
	@command -v docker >/dev/null 2>&1 || (echo "ERROR: install Docker / Colima" && exit 1)
	@docker info >/dev/null 2>&1 || (echo "ERROR: Docker not running" && exit 1)
	@command -v k3d >/dev/null 2>&1 || (echo "install: brew install k3d" && exit 1)
	@command -v kubectl >/dev/null 2>&1 || (echo "install: brew install kubectl" && exit 1)
	@command -v helm >/dev/null 2>&1 || (echo "install: brew install helm" && exit 1)
	@mkdir -p $(K3D_DOCKER_CONFIG)
	@[ -f $(K3D_DOCKER_CONFIG)/config.json ] || echo '{}' > $(K3D_DOCKER_CONFIG)/config.json
	@chmod +x infra/k3d/*.sh
	@echo "OK: k3d-preflight passed"

.PHONY: k3d-create
k3d-create: k3d-preflight ## 创建 k3d 集群（已存在且健康则跳过）
	@if k3d cluster list 2>/dev/null | grep -q '$(K3D_CLUSTER)'; then \
		echo "k3d cluster '$(K3D_CLUSTER)' already exists"; \
		kubectl --context $(K3D_CONTEXT) get nodes --request-timeout=15s >/dev/null 2>&1 \
			&& echo "Cluster already healthy" \
			|| (echo "Cluster unhealthy — deleting..."; k3d cluster delete $(K3D_CLUSTER)); \
	fi
	@if ! k3d cluster list 2>/dev/null | grep -q '$(K3D_CLUSTER)'; then \
		k3d cluster create $(K3D_CLUSTER) \
			--api-port $(K3D_API_PORT) \
			--wait --timeout 300s; \
	fi
	@kubectl --context $(K3D_CONTEXT) get nodes
	@echo "OK: k3d cluster ready ($(K3D_CONTEXT))"

.PHONY: k3d-delete
k3d-delete: ## 删除 k3d 集群
	@k3d cluster delete $(K3D_CLUSTER) 2>/dev/null || true

.PHONY: k3d-gateway
k3d-gateway: k3d-preflight ## 打印 Docker 网关 IP（Pod → 宿主机 Postgres/Redis）
	@bash infra/k3d/host-gateway.sh $(K3D_CLUSTER)

.PHONY: k3d-build-images
k3d-build-images: k3d-preflight ## 构建 backend/frontend :local（无 Docker 代理，Colima 友好）
	DOCKER_CONFIG=$(K3D_DOCKER_CONFIG) docker build -t chatgpt-clone-backend:local \
		-f backend/backend.Dockerfile --target runtime backend
	DOCKER_CONFIG=$(K3D_DOCKER_CONFIG) docker build -t chatgpt-clone-frontend:local \
		-f frontend/Dockerfile --target runner frontend
	@echo "OK: k3d-build-images (images visible via DOCKER_CONFIG=$(K3D_DOCKER_CONFIG))"

.PHONY: k3d-import-images
k3d-import-images: k3d-preflight ## 导入 pause + app 镜像到 k3d
	@k3d cluster list 2>/dev/null | grep -q '$(K3D_CLUSTER)' || (echo "run: make k3d-create" && exit 1)
	@K3D_DOCKER_CONFIG=$(K3D_DOCKER_CONFIG) bash infra/k3d/import-pause.sh $(K3D_CLUSTER)
	@K3D_DOCKER_CONFIG=$(K3D_DOCKER_CONFIG) bash infra/k3d/import-app-images.sh $(K3D_CLUSTER)

.PHONY: k3d-install
k3d-install: k3d-preflight ## Helm 安装（values-k3d.yaml + 自动探测宿主机网关）
	@GW=$$(bash infra/k3d/host-gateway.sh $(K3D_CLUSTER)); \
	echo "→ host gateway $$GW (Postgres/Redis on compose ports)"; \
	helm upgrade --install chatgpt-clone $(HELM_CHART) \
		-f $(HELM_CHART)/values-k3d.yaml \
		--kube-context $(K3D_CONTEXT) \
		--set secrets.databaseUrl="postgresql+psycopg://chatgpt:chatgpt_pw@$$GW:5432/chatgpt" \
		--set secrets.redisUrl="redis://$$GW:6379/0"

.PHONY: k3d-wait
k3d-wait: ## 等待 k3d 内 Deployment 就绪
	kubectl --context $(K3D_CONTEXT) rollout status deployment/chatgpt-clone-backend --timeout=180s
	kubectl --context $(K3D_CONTEXT) rollout status deployment/chatgpt-clone-frontend --timeout=180s

.PHONY: k3d-smoke
k3d-smoke: ## 集群内 curl /health/live + /health/ready（无需拉 curl 镜像）
	kubectl --context $(K3D_CONTEXT) exec deployment/chatgpt-clone-backend -- \
		curl -fsS http://localhost:8000/health/live
	kubectl --context $(K3D_CONTEXT) exec deployment/chatgpt-clone-backend -- \
		curl -fsS http://localhost:8000/health/ready
	@echo "OK: k3d-smoke passed"

.PHONY: k3d-port-forward
k3d-port-forward: ## 端口转发 backend:8000 frontend:3000（前台运行）
	@echo "Forward: http://localhost:8000 (API)  http://localhost:3000 (UI)"
	kubectl --context $(K3D_CONTEXT) port-forward svc/chatgpt-clone-backend 8000:8000 & \
	kubectl --context $(K3D_CONTEXT) port-forward svc/chatgpt-clone-frontend 3000:3000

.PHONY: k3d-up
k3d-up: k3d-create up-deps migrate seed k3d-build-images k3d-import-images k3d-install k3d-wait k3d-smoke ## k3d 一键：集群+deps+镜像+Helm+smoke（Mac 推荐）

.PHONY: k3d-rollouts-install-controller
k3d-rollouts-install-controller: k3d-preflight ## 安装 Argo Rollouts CRD + controller
	@chmod +x infra/k3d/install-rollouts-controller.sh
	@bash infra/k3d/install-rollouts-controller.sh $(K3D_CONTEXT)

.PHONY: k3d-rollouts-install
k3d-rollouts-install: k3d-preflight ## Helm 切换为 Rollout（values-k3d + values-k3d-rollouts）
	@GW=$$(bash infra/k3d/host-gateway.sh $(K3D_CLUSTER)); \
	echo "→ host gateway $$GW"; \
	helm upgrade --install chatgpt-clone $(HELM_CHART) \
		-f $(HELM_CHART)/values-k3d.yaml \
		-f $(HELM_CHART)/values-k3d-rollouts.yaml \
		--kube-context $(K3D_CONTEXT) \
		--set secrets.databaseUrl="postgresql+psycopg://chatgpt:chatgpt_pw@$$GW:5432/chatgpt" \
		--set secrets.redisUrl="redis://$$GW:6379/0"

.PHONY: k3d-rollouts-wait
k3d-rollouts-wait: ## 等待 backend/frontend Rollout Healthy
	@chmod +x infra/k3d/wait-rollouts.sh
	@bash infra/k3d/wait-rollouts.sh $(K3D_CONTEXT) 240

.PHONY: k3d-rollouts-smoke
k3d-rollouts-smoke: ## Rollout 健康 + /health + 触发一次金丝雀并完成
	@kubectl --context $(K3D_CONTEXT) get rollout chatgpt-clone-backend chatgpt-clone-frontend >/dev/null
	@bash infra/k3d/wait-rollouts.sh $(K3D_CONTEXT) 120
	@POD=$$(kubectl --context $(K3D_CONTEXT) get pods -l app.kubernetes.io/component=backend \
	  -o jsonpath='{.items[0].metadata.name}'); \
	kubectl --context $(K3D_CONTEXT) exec "$$POD" -- curl -fsS http://localhost:8000/health/live; \
	kubectl --context $(K3D_CONTEXT) exec "$$POD" -- curl -fsS http://localhost:8000/health/ready
	@echo "→ trigger canary via pod template annotation"
	@kubectl --context $(K3D_CONTEXT) patch rollout chatgpt-clone-backend --type=merge \
	  -p "{\"spec\":{\"template\":{\"metadata\":{\"annotations\":{\"rollout-smoke-ts\":\"$$(date +%s)\"}}}}}" >/dev/null
	@bash infra/k3d/wait-rollouts.sh $(K3D_CONTEXT) 240
	@kubectl --context $(K3D_CONTEXT) get rollout chatgpt-clone-backend -o jsonpath='{.status.currentPodHash}{"\n"}{.status.stableRS}{"\n"}' | head -2
	@echo "OK: k3d-rollouts-smoke passed"

.PHONY: k3d-rollouts-up
k3d-rollouts-up: k3d-create up-deps migrate seed k3d-build-images k3d-import-images k3d-rollouts-install-controller k3d-rollouts-install k3d-rollouts-smoke ## k3d + Argo Rollouts 一键验收

# ---------- Frontend ----------
.PHONY: dev-stop
dev-stop: ## 停止占用 8000/3000 的旧 dev 进程(EADDRINUSE 时用)
	@for port in 8000 3000; do \
		pids=$$(lsof -ti tcp:$$port 2>/dev/null || true); \
		if [ -n "$$pids" ]; then \
			echo "Killing PID(s) on port $$port: $$pids"; \
			kill $$pids 2>/dev/null || kill -9 $$pids 2>/dev/null || true; \
		else \
			echo "Port $$port is free"; \
		fi; \
	done

.PHONY: fe
fe: ## 前端 dev(本地非容器,自动加载根目录 .env)
	@set -a && [ -f $(ENV_FILE) ] && . ./$(ENV_FILE); set +a; \
	cd frontend && npm run dev

.PHONY: fe-clean
fe-clean: ## 清理 Next.js 缓存(修复 vendor-chunks 等 .next 损坏)
	rm -rf frontend/.next

.PHONY: fe-install
fe-install: ## 前端依赖安装
	cd frontend && npm install

.PHONY: fe-build
fe-build: ## 前端构建
	cd frontend && npm run build

# ---------- Backend ----------
.PHONY: be
be: ## 后端 dev(本地非容器)
	cd backend && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

.PHONY: be-install
be-install: ## 后端依赖安装
	cd backend && uv sync

.PHONY: worker
worker: ## Celery worker (本地非容器,需 Redis)
	cd backend && uv run celery -A app.workers.celery_app worker --loglevel=info -Q ingest,celery --concurrency=2

.PHONY: purge-celery
purge-celery: ## 清空 Celery 队列中积压的 ingest 任务
	cd backend && celery -A app.workers.celery_app purge -f

.PHONY: seed
seed: ## 注入数据库种子(含超管账号) — 优先用本地 backend 直接跑
	@if [ -d backend ]; then \
		cd backend && uv run python -m scripts.seed; \
	else \
		$(DC) exec backend python -m scripts.seed; \
	fi

.PHONY: migrate
migrate: ## 运行 Alembic 迁移 (本地 backend venv)
	cd backend && uv run alembic upgrade head

.PHONY: migration
migration: ## 生成新 Alembic 迁移: make migration m="add foo"
	cd backend && alembic revision --autogenerate -m "$(m)"

.PHONY: db-reset
db-reset: ## 危险: 重置开发数据库 (drop + migrate + seed)
	$(DC) exec -T postgres psql -U chatgpt -d chatgpt -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" && \
	$(MAKE) migrate && \
	$(MAKE) seed

# ---------- Test / Lint ----------
.PHONY: test
test: test-fe test-be ## 跑全部测试

.PHONY: test-fe
test-fe: ## 前端测试
	cd frontend && npm test

.PHONY: test-be
test-be: ## 后端测试
	cd backend && uv run pytest

.PHONY: e2e
e2e: ## Playwright E2E (需先启动 backend uvicorn + LLM_MOCK_MODE=always)
	cd frontend && npx playwright test

PLAYWRIGHT_IMAGE ?= mcr.microsoft.com/playwright:v1.62.1-noble

.PHONY: e2e-docker
e2e-docker: ## Docker Playwright E2E（WSL 无需安装浏览器系统库）
	docker run --rm --ipc=host \
		-v "$(CURDIR):/work" \
		-w /work/frontend \
		-e PLAYWRIGHT_BASE_URL=http://localhost:3000 \
		$(PLAYWRIGHT_IMAGE) \
		bash -lc 'node e2e/docker-port-proxy.mjs & \
			proxy_pid=$$!; trap "kill $$proxy_pid" EXIT; \
			npx playwright test --config=playwright.docker.config.ts'

.PHONY: e2e-install
e2e-install: ## 安装 Playwright 浏览器(首次)
	cd frontend && npx playwright install chromium

.PHONY: lint
lint: lint-fe lint-be ## 全部 lint

.PHONY: lint-fe
lint-fe: ## 前端 lint
	cd frontend && npm run lint

.PHONY: lint-be
lint-be: ## 后端 lint
	cd backend && uv run ruff check .

.PHONY: clean
clean: ## 清理本地缓存与构建产物
	rm -rf frontend/.next frontend/node_modules/.cache backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache
