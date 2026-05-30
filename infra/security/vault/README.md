# Vault + External Secrets (Phase 6.3)

Helm 可选 **External Secrets Operator (ESO)** 从 Vault KV v2 同步 `DATABASE_URL` / `REDIS_URL` / `BACKEND_SECRET_KEY`，替代 chart 内联 Secret。

## 本地 dev Vault

```bash
make up-vault          # docker compose profile security
make vault-seed        # 写入 KV secret/chatgpt-clone
make vault-smoke       # 健康检查 + KV 读取
```

默认：

| 项 | 值 |
|----|-----|
| 地址 | `http://localhost:8200` |
| Token | `dev-root-token`（`.env` 可覆盖 `VAULT_DEV_ROOT_TOKEN`） |
| KV 路径 | `secret/chatgpt-clone` |

## Helm 启用 External Secrets

```bash
make helm-security-smoke

helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-security.yaml
```

`values-security.yaml` 会：

- `secrets.create: false` — 不渲染内联 Secret
- `vault.externalSecrets.enabled: true` — 渲染 `ExternalSecret` + `ClusterSecretStore` + dev `vault-token` Secret

## 前置条件（K8s）

1. [External Secrets Operator](https://external-secrets.io/) 已安装。
2. Vault 可达（dev 可用 `host.k3d.internal:8200` 指向 compose Vault）。
3. `infra/security/vault/seed-dev.sh` 已写入 KV。

## 生产建议

| 项 | dev 骨架 | prod |
|----|----------|------|
| Vault 认证 | Token Secret | Kubernetes auth / AppRole |
| SecretStore | ClusterSecretStore + token | 独立 ClusterSecretStore，无 token 内联 |
| 密钥轮换 | 手动 | Vault dynamic secrets / ESO refreshInterval |

## KV 字段映射

| K8s Secret key | Vault property |
|----------------|----------------|
| `DATABASE_URL` | `database_url` |
| `REDIS_URL` | `redis_url` |
| `BACKEND_SECRET_KEY` | `backend_secret_key` |
