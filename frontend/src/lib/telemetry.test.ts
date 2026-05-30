import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

describe("telemetry config", () => {
  const env = process.env;

  beforeEach(() => {
    vi.resetModules();
    process.env = { ...env };
  });

  afterEach(() => {
    process.env = env;
  });

  it("disables traces in auto mode without endpoint", async () => {
    process.env.NEXT_PUBLIC_OTEL_TRACES_ENABLED = "auto";
    delete process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT;
    const { tracesEnabled, otlpTracesEndpoint } = await import("./telemetry");
    expect(tracesEnabled()).toBe(false);
    expect(otlpTracesEndpoint()).toBe("");
  });

  it("normalizes OTLP endpoint to /v1/traces", async () => {
    process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT = "/api/otel";
    const { otlpTracesEndpoint, tracesEnabled } = await import("./telemetry");
    expect(otlpTracesEndpoint()).toBe("/api/otel/v1/traces");
    expect(tracesEnabled()).toBe(true);
  });

  it("respects never mode even with endpoint", async () => {
    process.env.NEXT_PUBLIC_OTEL_TRACES_ENABLED = "never";
    process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT = "/api/otel";
    const { tracesEnabled } = await import("./telemetry");
    expect(tracesEnabled()).toBe(false);
  });

  it("always mode enables without endpoint", async () => {
    process.env.NEXT_PUBLIC_OTEL_TRACES_ENABLED = "always";
    delete process.env.NEXT_PUBLIC_OTEL_EXPORTER_OTLP_ENDPOINT;
    const { tracesEnabled } = await import("./telemetry");
    expect(tracesEnabled()).toBe(true);
  });
});
