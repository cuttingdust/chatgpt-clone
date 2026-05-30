# Docker 代码沙箱 (Phase 5.B)

在 **Docker 容器**内执行 Python 代码（无网络、只读根文件系统、内存/CPU 限制）。

## Smoke

```bash
command make sandbox-smoke
curl -fsS http://localhost:8000/health/tools/sandbox | jq
```

## 聊天调用

```text
/run python print(1+2)
/code python for i in range(3): print(i)
```python
print("hello")
```
```

## Mock 模式

无 Docker 或 `SANDBOX_MOCK_MODE=always` 时，在**本机子进程**执行（仅 dev/CI，非生产级隔离）：

```env
SANDBOX_MOCK_MODE=always
```

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `SANDBOX_ENABLED` | `auto` | `never` 关闭 |
| `SANDBOX_MOCK_MODE` | `auto` | 无 Docker 时 mock |
| `SANDBOX_DOCKER_IMAGE` | `python:3.12-alpine` | 执行镜像 |
| `SANDBOX_TIMEOUT_SECONDS` | `10` | 超时 |
| `SANDBOX_MEMORY` | `128m` | 容器内存上限 |
| `SANDBOX_CPUS` | `0.5` | CPU 限额 |
| `SANDBOX_MAX_CODE_CHARS` | `4000` | 代码长度上限 |

## 安全

静态拦截：`import os/subprocess`、`open(`、`eval(` 等。  
生产环境务必使用 Docker 模式（`SANDBOX_MOCK_MODE=never`）。
