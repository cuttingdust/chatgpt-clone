# Argo Rollouts — blue/green or canary (Phase 6.1)

Helm chart 可选 **Argo Rollouts** 替代 Deployment，支持金丝雀与蓝绿发布。

## 快速验收（无需 K8s 集群）

```bash
make helm-rollouts-smoke
```

渲染 `values-rollouts.yaml` 并断言 Rollout + stable/canary Service 存在。

## 1. 安装 Argo Rollouts Controller

在目标集群执行一次：

```bash
kubectl create namespace argo-rollouts
kubectl apply -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/latest/download/install.yaml
kubectl argo rollouts version   # 需 kubectl-argo-rollouts 插件（可选）
```

插件（可选）：

```bash
brew install argoproj/tap/kubectl-argo-rollouts
```

## 2. 启用 Rollout 部署

**金丝雀（默认）** — 20% → 暂停 → 50% → 5m → 100%：

```bash
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-rollouts.yaml
```

**蓝绿**：

```bash
helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-rollouts.yaml \
  --set rollouts.strategy=blueGreen
```

## 3. 发布新版本

```bash
# 更新镜像 tag
helm upgrade chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-rollouts.yaml \
  --set backend.image.tag=0.0.2 \
  --set frontend.image.tag=0.0.2

# 观察 rollout
kubectl argo rollouts get rollout chatgpt-clone-backend -w
kubectl argo rollouts get rollout chatgpt-clone-frontend -w
```

**金丝雀手动推进**（某步 `pause: {}` 时）：

```bash
kubectl argo rollouts promote chatgpt-clone-backend
kubectl argo rollouts promote chatgpt-clone-frontend
```

**蓝绿手动切流**（`autoPromotionEnabled: false` 时）：

```bash
kubectl argo rollouts promote chatgpt-clone-backend
```

**回滚**：

```bash
kubectl argo rollouts undo chatgpt-clone-backend
```

## 4. Ingress 流量切分

`values-rollouts.yaml` 默认 `trafficRouting: nginx`，需集群内 **ingress-nginx**。

Argo Rollouts 通过 `stableIngress` 注解自动调整 canary weight。

无 Ingress 时设 `rollouts.trafficRouting: none`，仅做 ReplicaSet 级金丝雀（Service 级，无入口权重）。

## values 开关

| 路径 | 说明 |
|------|------|
| `rollouts.enabled` | `true` 时用 Rollout 替代 Deployment |
| `rollouts.strategy` | `canary` / `blueGreen` |
| `rollouts.trafficRouting` | `nginx` / `none` |
| `rollouts.canary.steps` | 金丝雀步骤（setWeight / pause） |
| `rollouts.blueGreen.autoPromotionEnabled` | 自动切 preview → active |

## 与 HPA / PDB

- HPA `scaleTargetRef` 自动指向 Rollout
- PDB selector 不变，仍保护 backend/frontend Pod

## 本地 Mac / kind blocker

kind 在本机可能失败（见 `docs/PLAN.md`）。Rollout 模板用 `make helm-rollouts-smoke` 离线验收。

**k3d 联调（推荐 Mac）：**

```bash
make k3d-rollouts-up
# 或分步：k3d-rollouts-install-controller → k3d-rollouts-install → k3d-rollouts-smoke
```

真实 Ingress 金丝雀切流需集群内 **ingress-nginx** + `values-rollouts.yaml`（`trafficRouting: nginx`）。

## 参考

- [Argo Rollouts — Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/)
- [Argo Rollouts — BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/blue-green/)
- [NGINX traffic routing](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/nginx/)
