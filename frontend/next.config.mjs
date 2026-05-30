import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  experimental: {
    instrumentationHook: false,
  },
  async rewrites() {
    const otlpBase = (
      process.env.OTEL_EXPORTER_OTLP_ENDPOINT ?? "http://localhost:4318"
    ).replace(/\/$/, "");
    return [
      {
        source: "/api/backend/:path*",
        destination: `${process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"}/:path*`,
      },
      {
        source: "/api/otel/:path*",
        destination: `${otlpBase}/:path*`,
      },
    ];
  },
  webpack: (config) => {
    config.resolve.alias = {
      ...(config.resolve.alias ?? {}),
      // MSW v2 statically imports GraphQL handler. We don't use GraphQL.
      graphql: false,
    };
    // When MSW is not enabled, stub `msw/browser` so Next.js server bundles
    // can resolve the subpath (real export is browser-only).
    if (process.env.NEXT_PUBLIC_USE_MOCK !== "true") {
      config.resolve.alias["msw/browser$"] = path.resolve(
        __dirname,
        "msw-browser.stub.js",
      );
    }
    return config;
  },
};

export default nextConfig;
