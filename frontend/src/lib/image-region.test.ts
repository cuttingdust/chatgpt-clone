import { describe, expect, it } from "vitest";
import {
  clampNormalizedRegion,
  computeRenderedImageRect,
  pointerSelectionToNormalizedRegion,
} from "@/lib/image-region";

describe("image-region", () => {
  it("computes object-contain rendered rect", () => {
    const rect = computeRenderedImageRect({ width: 400, height: 300 }, { width: 800, height: 800 });
    expect(rect.width).toBe(300);
    expect(rect.height).toBe(300);
    expect(rect.x).toBe(50);
    expect(rect.y).toBe(0);
  });

  it("maps pointer drag to normalized region", () => {
    const region = pointerSelectionToNormalizedRegion(
      { x: 60, y: 20 },
      { x: 160, y: 120 },
      { width: 400, height: 300 },
      { width: 800, height: 800 },
    );
    expect(region).not.toBeNull();
    expect(region!.x).toBeCloseTo(1 / 30, 2);
    expect(region!.y).toBeCloseTo(20 / 300, 2);
    expect(region!.w).toBeGreaterThan(0.1);
    expect(region!.h).toBeGreaterThan(0.1);
  });

  it("rejects tiny regions", () => {
    expect(clampNormalizedRegion({ x: 0, y: 0, w: 0.001, h: 0.5 })).toBeNull();
  });
});
