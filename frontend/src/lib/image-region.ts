/** Normalized image region (0–1 relative to natural image size). */

export interface NormalizedRegion {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface Size {
  width: number;
  height: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

const MIN_FRACTION = 0.02;

/** object-contain layout: image rect inside container. */
export function computeRenderedImageRect(
  container: Size,
  natural: Size,
): Rect {
  if (natural.width <= 0 || natural.height <= 0) {
    return { x: 0, y: 0, width: 0, height: 0 };
  }
  const scale = Math.min(container.width / natural.width, container.height / natural.height);
  const width = natural.width * scale;
  const height = natural.height * scale;
  return {
    x: (container.width - width) / 2,
    y: (container.height - height) / 2,
    width,
    height,
  };
}

export function clampNormalizedRegion(region: NormalizedRegion): NormalizedRegion | null {
  const x = Math.max(0, Math.min(1, region.x));
  const y = Math.max(0, Math.min(1, region.y));
  const w = Math.max(0, Math.min(1 - x, region.w));
  const h = Math.max(0, Math.min(1 - y, region.h));
  if (w < MIN_FRACTION || h < MIN_FRACTION) return null;
  return { x, y, w, h };
}

/** Map pointer drag in container coords to normalized region on the image. */
export function pointerSelectionToNormalizedRegion(
  start: Point,
  end: Point,
  container: Size,
  natural: Size,
): NormalizedRegion | null {
  const rendered = computeRenderedImageRect(container, natural);
  if (rendered.width <= 0 || rendered.height <= 0) return null;

  const x1 = Math.max(rendered.x, Math.min(start.x, end.x));
  const y1 = Math.max(rendered.y, Math.min(start.y, end.y));
  const x2 = Math.min(rendered.x + rendered.width, Math.max(start.x, end.x));
  const y2 = Math.min(rendered.y + rendered.height, Math.max(start.y, end.y));

  const selW = x2 - x1;
  const selH = y2 - y1;
  if (selW <= 0 || selH <= 0) return null;

  return clampNormalizedRegion({
    x: (x1 - rendered.x) / rendered.width,
    y: (y1 - rendered.y) / rendered.height,
    w: selW / rendered.width,
    h: selH / rendered.height,
  });
}

export function normalizedRegionToOverlayStyle(
  region: NormalizedRegion,
  container: Size,
  natural: Size,
): { left: number; top: number; width: number; height: number } {
  const rendered = computeRenderedImageRect(container, natural);
  return {
    left: rendered.x + region.x * rendered.width,
    top: rendered.y + region.y * rendered.height,
    width: region.w * rendered.width,
    height: region.h * rendered.height,
  };
}

export async function loadImageElement(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Failed to load image"));
    img.src = src;
  });
}

export async function cropImageFromUrl(
  src: string,
  region: NormalizedRegion,
  mimeType = "image/png",
): Promise<Blob> {
  const img = await loadImageElement(src);
  const normalized = clampNormalizedRegion(region);
  if (!normalized) throw new Error("选区过小");

  const sx = Math.round(normalized.x * img.naturalWidth);
  const sy = Math.round(normalized.y * img.naturalHeight);
  const sw = Math.max(1, Math.round(normalized.w * img.naturalWidth));
  const sh = Math.max(1, Math.round(normalized.h * img.naturalHeight));

  const canvas = document.createElement("canvas");
  canvas.width = sw;
  canvas.height = sh;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Canvas not supported");
  ctx.drawImage(img, sx, sy, sw, sh, 0, 0, sw, sh);

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("裁剪失败"))),
      mimeType,
    );
  });
}

export const DEFAULT_REGION_QUESTION = "请描述图中选中区域的内容";
