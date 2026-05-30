/**
 * Browser OpenTelemetry (Phase 6.2) — optional OTLP export via Next /api/otel proxy.
 * Mirrors backend/app/core/telemetry.py (auto/always/never + OTLP endpoint normalization).
 */

import { context, propagation } from "@opentelemetry/api";
import { ZoneContextManager } from "@opentelemetry/context-zone";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { registerInstrumentations } from "@opentelemetry/instrumentation";
import { FetchInstrumentation } from "@opentelemetry/instrumentation-fetch";
import { resourceFromAttributes } from "@opentelemetry/resources";
import { BatchSpanProcessor, WebTracerProvider } from "@opentelemetry/sdk-trace-web";
import {
  ATTR_SERVICE_NAME,
  ATTR_SERVICE_VERSION,
} from "@opentelemetry/semantic-conventions";

let initialized = false;

function apiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
}

export function tracesEnabled(): boolean {
  const mode = process.env.NEXT_PUBLIC_OTEL_TRACES_ENABLED ?? "auto";
  if (mode === "always") return true;
  if (mode === "never") return false;
  return Boolean(otlpTracesEndpoint());
}

export function otlpTracesEndpoint(): string {
  const base = (process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT ?? "")
    .trim()
    .replace(/\/$/, "");
  if (!base) return "";
  if (base.endsWith("/v1/traces")) return base;
  return `${base}/v1/traces`;
}

export function isTelemetryInitialized(): boolean {
  return initialized;
}

/** Inject W3C traceparent into outgoing API requests (links browser → backend spans). */
export function injectTraceHeaders(headers: Headers): void {
  if (!initialized) return;
  propagation.inject(context.active(), headers, {
    set: (carrier, key, value) => carrier.set(key, value),
  });
}

export function injectTraceHeadersRecord(headers: Record<string, string>): void {
  if (!initialized) return;
  propagation.inject(context.active(), headers, {
    set: (carrier, key, value) => {
      carrier[key] = value;
    },
  });
}

export function initBrowserTelemetry(): void {
  if (typeof window === "undefined") return;
  if (initialized || !tracesEnabled()) return;

  const endpoint = otlpTracesEndpoint();
  const serviceName =
    process.env.NEXT_PUBLIC_OTEL_SERVICE_NAME ?? "chatgpt-clone-frontend";
  const apiBase = apiBaseUrl();

  const provider = new WebTracerProvider({
    resource: resourceFromAttributes({
      [ATTR_SERVICE_NAME]: serviceName,
      [ATTR_SERVICE_VERSION]: process.env.NEXT_PUBLIC_APP_VERSION ?? "0.0.1",
      "deployment.environment": process.env.NEXT_PUBLIC_ENV ?? "dev",
    }),
    spanProcessors: [new BatchSpanProcessor(new OTLPTraceExporter({ url: endpoint }))],
  });

  provider.register({
    contextManager: new ZoneContextManager(),
  });

  registerInstrumentations({
    instrumentations: [
      new FetchInstrumentation({
        propagateTraceHeaderCorsUrls: [apiBase, /^https?:\/\/localhost:8000/],
        ignoreUrls: [/\/api\/otel\//, /\/_next\//, /favicon\.ico$/],
        clearTimingResources: true,
      }),
    ],
  });

  initialized = true;
}
