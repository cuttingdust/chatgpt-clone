# MCP Client (Phase 5.B)

通过 [Model Context Protocol](https://modelcontextprotocol.io/) 接入外部工具服务。

## 默认（Mock）

未配置 `MCP_SERVERS` 时自动使用 **mock** 工具（`echo`、`time`），无需安装 Node/npx，CI 与本地均可验收。

```bash
command make mcp-smoke
curl -fsS http://localhost:8000/health/tools/mcp | jq
```

## 对话里调用

在聊天输入：

```text
/mcp echo {"message":"hello"}
/mcp time {}
mcp:echo {"k":"v"}
调用 mcp echo {"ping":1}
```

指定外部 server（需在 `MCP_SERVERS` 中配置）：

```text
/mcp filesystem.read_file {"path":"/tmp/demo.txt"}
```

## 配置真实 MCP Server

`.env`：

```env
MCP_MOCK_MODE=never
MCP_SERVERS=[{"name":"everything","command":"npx","args":["-y","@modelcontextprotocol/server-everything"]}]
```

JSON 数组字段：

| 字段 | 说明 |
|------|------|
| `name` | 逻辑名，调用时用 `name.tool` |
| `command` | 启动命令（stdio） |
| `args` | 命令参数 |
| `env` | 可选环境变量 |

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `MCP_ENABLED` | `auto` | `never` 关闭 MCP |
| `MCP_MOCK_MODE` | `auto` | 无 server 时用 mock |
| `MCP_SERVERS` | `[]` | MCP server JSON 列表 |
| `MCP_CALL_TIMEOUT_SECONDS` | `45` | 单次工具调用超时 |

## 健康检查

- `GET /health/tools/mcp`
- `/health/summary` → `tools:mcp`
