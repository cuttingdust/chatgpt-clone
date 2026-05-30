# WAF — Ingress ModSecurity (Phase 6.3)

Helm 通过 **nginx ingress annotations** 启用 ModSecurity + OWASP Core Rule Set（CRS）。

## 启用

```bash
make helm-security-smoke   # 离线模板验收

helm upgrade --install chatgpt-clone infra/helm/chatgpt-clone \
  -f infra/helm/chatgpt-clone/values-security.yaml
```

| values 路径 | 说明 |
|-------------|------|
| `waf.enabled` | 注入 ModSecurity 相关 annotations |
| `waf.modsecurity` | `enable-modsecurity: true` |
| `waf.owaspCoreRules` | `enable-owasp-core-rules: true` |
| `waf.annotations` | 额外注解（如 `limit-rpm`） |

## 前置条件

1. **ingress-nginx** 且镜像/build 含 ModSecurity 模块（官方 chart 需 `--set controller.config.enable-modsecurity=true` 或 ModSecurity 专用镜像）。
2. `ingress.enabled: true` + `ingress.className: nginx`。

## 生产建议

| 场景 | 方案 |
|------|------|
| 自建 K8s | ingress-nginx + ModSecurity CRS |
| AWS | ALB + AWS WAF WebACL |
| 阿里云 | WAF 接入 SLB / CDN |
| Azure | Application Gateway WAF |

应用层已有 Prompt 注入检测与 ClamAV；WAF 负责边缘 HTTP 攻击（SQLi、XSS、扫描器等）。

## 验证

`make helm-security-smoke` 检查渲染出的 Ingress 含：

- `nginx.ingress.kubernetes.io/enable-modsecurity`
- `nginx.ingress.kubernetes.io/enable-owasp-core-rules`

集群内可用恶意 payload 请求验证 403（需 ModSecurity 就绪的 ingress-nginx）。
