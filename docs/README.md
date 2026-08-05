# ChatGPT Clone — 项目文档索引

> 版本：MVP 1.0 · 更新：2026-05-29 · Phase 0–6 已完成

| 文档 | 说明 |
|------|------|
| [PLAN.md](./PLAN.md) | 原始分 Phase 实施计划与进度快照 |
| [PRODUCT_DESIGN.md](./PRODUCT_DESIGN.md) | **产品设计文档**（用户、场景、功能、信息架构） |
| [REQUIREMENTS.md](./REQUIREMENTS.md) | **需求规格说明书**（功能/非功能需求、约束） |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | **代码与架构设计文档**（模块、接口、数据、部署） |
| [TEST_CASES.md](./TEST_CASES.md) | **测试用例**（单元/集成/E2E/Smoke） |
| [ACCEPTANCE_REPORT.md](./ACCEPTANCE_REPORT.md) | **验收报告**（MVP 交付结论与证据） |
| [DEPENDENCY_SETUP.md](./DEPENDENCY_SETUP.md) | **新人开发环境与依赖安装**（Windows/WSL2 + Docker） |
| [runbooks/SLO.md](./runbooks/SLO.md) | SLO 与可用性目标 |
| [runbooks/alerts.md](./runbooks/alerts.md) | 告警配置 Runbook |
| [runbooks/local-development.md](./runbooks/local-development.md) | 本地开发启动、健康验收与 WSL 代理排障 |

## 快速启动

```bash
make up-deps && make be    # 后端 :8000
make fe                    # 前端 :3000
make health                # 汇总健康
make release-smoke         # Phase 5 工具链离线 smoke
```

种子超管：`admin@test.local` / `Admin@123456`
