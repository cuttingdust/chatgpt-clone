# k3d 本地 K8s（Mac / Colima 推荐）

本机 **kind** 在 Colima / Docker Desktop 上常因 apiserver 超时失败；**k3d** 是已验证的替代方案。

## 一键验收

```bash
make down          # 可选：减少 compose 容器争抢
make k3d-up        # 集群 + deps + 镜像 + Helm + smoke
make k3d-port-forward   # 另开终端：localhost:8000 / :3000
```

## 分步

| 命令 | 说明 |
|------|------|
| `make k3d-preflight` | 检查 docker/k3d/kubectl/helm |
| `make k3d-create` | 创建集群 `chatgpt-clone` |
| `make up-deps migrate seed` | Postgres/Redis/MinIO + 迁移 |
| `make k3d-build-images` | 构建 `:local` 镜像（绕过 Docker 代理坑） |
| `make k3d-import-images` | 导入 pause + app 镜像到 k3d |
| `make k3d-install` | Helm（`values-k3d.yaml` + 自动探测网关 IP） |
| `make k3d-wait` | 等待 Deployment Ready |
| `make k3d-smoke` | 集群内 `/health/live` + `/health/ready` |
| `make k3d-delete` | 删除集群 |

## 已知坑（Colima）

1. **Docker 构建代理** — `~/.docker/config.json` 里 `host.docker.internal:7890` 会导致 `apt` 在 build 容器内失败。`make k3d-build-images` 使用 `/tmp/docker-noproxy-chatgpt` 隔离配置。
2. **pause 镜像** — k3s 需 `rancher/mirrored-pause:3.6`；集群内拉不到 Hub 时 `import-pause.sh` 从宿主机导入。
3. **宿主机 DB 地址** — `host.k3d.internal` DNS 在 Colima 上可能不可用；`host-gateway.sh` 探测 Docker 网关（通常 `172.21.0.1`）访问 `:5432` / `:6379`。

手动探测网关：

```bash
bash infra/k3d/host-gateway.sh chatgpt-clone
```

## 与 kind 对比

| | kind | k3d |
|---|------|-----|
| Mac Colima | ❌ 常失败 | ✅ ~1 分钟 |
| Makefile | `make kind-up` | `make k3d-up` |
| values | `values-kind.yaml` | `values-k3d.yaml` |

kind 仍保留供 Linux CI 或 Docker Desktop 稳定环境使用。

## Argo Rollouts（金丝雀）

需先安装 Rollouts Controller，再用 Rollout 替代 Deployment：

```bash
make k3d-rollouts-install-controller
make k3d-rollouts-install
make k3d-rollouts-smoke      # Healthy + /health + 金丝雀 env bump
make k3d-rollouts-up         # 一键（含 k3d-create + deps + 镜像）
```

`values-k3d-rollouts.yaml` 使用 `trafficRouting: none`（无需 ingress-nginx）。Ingress 切流见 `infra/helm/rollouts/README.md`。
