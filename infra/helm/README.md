# Helm Chart — chatgpt-clone

## 快速验收

```bash
command make helm-smoke
command make helm-smoke-autoscale   # HPA + PDB（values-kind 配置）
```

## HPA / PDB（Phase 6.1）

默认 `values.yaml` 关闭 autoscaling；`values-kind.yaml` 已开启示例配置。

```bash
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-kind.yaml
```

| 开关 | values 路径 | 说明 |
|------|-------------|------|
| HPA | `backend.autoscaling.enabled` / `frontend.autoscaling.enabled` | CPU 利用率目标，需 `resources.requests.cpu` |
| PDB | `backend.pdb.enabled` / `frontend.pdb.enabled` | `minAvailable` 保护 voluntary disruption |

生产建议同时设置 `resources.requests` 与 `limits`，并启用 PDB。

## 定时备份（Phase 6.4）

默认关闭。启用 Postgres + MinIO CronJob 与 PVC：

```bash
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  --set backup.enabled=true \
  --set backup.pvc.storageClassName=standard
make backup-helm-smoke
```

详见 `infra/backup/README.md`。

## 蓝绿 / 金丝雀（Argo Rollouts）

默认 `rollouts.enabled: false`（Deployment + RollingUpdate）。

启用金丝雀 / 蓝绿：

```bash
make helm-rollouts-smoke
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-rollouts.yaml
```

详见 [`rollouts/README.md`](rollouts/README.md) — 含 Controller 安装、`kubectl argo rollouts promote/undo`。

## kind 本地（Mac blocker）

见 `docs/PLAN.md` — 本机 kind 可能失败。

**Mac / Colima 推荐 k3d：**

```bash
make k3d-up
make k3d-port-forward   # localhost:8000 / :3000
```

详见 [`../k3d/README.md`](../k3d/README.md) 与 `values-k3d.yaml`。

## WAF + Vault（Phase 6.3）

```bash
make helm-security-smoke
make up-vault && make vault-smoke
```

- WAF：[`../security/waf/README.md`](../security/waf/README.md)
- Vault + ESO：[`../security/vault/README.md`](../security/vault/README.md)
- 叠加：`values-security.yaml`（`waf.enabled` + `vault.externalSecrets.enabled`）
