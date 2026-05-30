# Frontend — ChatGPT Clone

Next.js 14 (App Router) + TypeScript + Tailwind + shadcn/ui + MSW + TanStack Query + Zustand。

## 本地启动

```bash
pnpm install
cp ../.env.example ../.env   # 仅首次
pnpm dev
```

打开 <http://localhost:3000>

## Mock 模式

通过 `NEXT_PUBLIC_USE_MOCK=true` 启用 MSW Mock,前端可以在后端没上线时独立 demo。
Phase 0 默认只 mock 了健康检查接口,后续 Phase 会扩展。

```bash
# 首次启用前需要生成 service worker
pnpm msw:init
```

## 脚本

| 脚本 | 作用 |
|---|---|
| `pnpm dev`        | 开发模式(:3000) |
| `pnpm build`      | 生产构建 |
| `pnpm start`      | 生产模式启动 |
| `pnpm lint`       | ESLint |
| `pnpm typecheck`  | TS 类型检查 |
| `pnpm test`       | Vitest 单元测试 |
| `pnpm test:e2e`   | Playwright E2E |

## 目录约定

```text
src/
├── app/         # App Router 路由 + layout + globals.css
├── components/  # 通用组件(含 shadcn/ui 衍生)
├── features/    # 按业务领域组织(chat / auth / kb / admin ...)
├── hooks/       # 自定义 hooks
├── lib/         # 纯工具函数(无副作用)
├── mocks/       # MSW handlers / browser / server
└── stores/      # Zustand stores
```
