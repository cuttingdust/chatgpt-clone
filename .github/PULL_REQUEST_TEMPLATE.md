# Pull Request

## 变更摘要(What)

<!-- 一句话说明这个 PR 做了什么 -->

## 变更动机(Why)

<!-- 为什么需要这个改动?对应的 Issue / 子 Phase 编号 -->

关联 Phase / Issue:`Phase X.Y.Z` / `#NNN`

## 改动类型

- [ ] feat       新功能
- [ ] fix        修复 bug
- [ ] refactor   重构(无行为变化)
- [ ] perf       性能优化
- [ ] docs       文档
- [ ] test       测试
- [ ] chore      构建 / 工具链 / 依赖
- [ ] ops        基础设施 / CI / 部署

## 自测清单

- [ ] 本地 `make lint` 通过
- [ ] 本地 `make test` 通过
- [ ] 本地 `make health` 通过(若改动后端)
- [ ] 涉及新接口的,已加入 Bruno smoke 集合
- [ ] 数据库变更已生成对应 Alembic migration
- [ ] 文档已同步更新

## 截图 / 录屏(可选)

<!-- UI 改动建议附前后对比 -->

## 风险与回滚

<!-- 潜在风险点;如何回滚 -->
