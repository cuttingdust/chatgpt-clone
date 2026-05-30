// No-op stub used when NEXT_PUBLIC_USE_MOCK !== "true".
// Lets Next.js resolve the `msw/browser` subpath at build time without
// requiring the real (browser-only) MSW worker code.
module.exports = {
  setupWorker: () => ({
    start: async () => undefined,
    stop: () => undefined,
    use: () => undefined,
    resetHandlers: () => undefined,
  }),
};
