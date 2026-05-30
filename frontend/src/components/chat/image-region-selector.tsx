"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  type NormalizedRegion,
  type Point,
  normalizedRegionToOverlayStyle,
  pointerSelectionToNormalizedRegion,
} from "@/lib/image-region";
import { cn } from "@/lib/utils";

interface ImageRegionSelectorProps {
  src: string;
  alt?: string;
  className?: string;
  value: NormalizedRegion | null;
  onChange: (region: NormalizedRegion | null) => void;
}

export function ImageRegionSelector({
  src,
  alt = "",
  className,
  value,
  onChange,
}: ImageRegionSelectorProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [natural, setNatural] = useState({ width: 0, height: 0 });
  const [containerSize, setContainerSize] = useState({ width: 0, height: 0 });
  const [dragStart, setDragStart] = useState<Point | null>(null);
  const [dragCurrent, setDragCurrent] = useState<Point | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) return;
      setContainerSize({
        width: entry.contentRect.width,
        height: entry.contentRect.height,
      });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const localPoint = useCallback((clientX: number, clientY: number): Point | null => {
    const el = containerRef.current;
    if (!el) return null;
    const rect = el.getBoundingClientRect();
    return { x: clientX - rect.left, y: clientY - rect.top };
  }, []);

  const previewRegion =
    dragStart && dragCurrent
      ? pointerSelectionToNormalizedRegion(
          dragStart,
          dragCurrent,
          containerSize,
          natural,
        )
      : value;

  const finishDrag = useCallback(
    (end: Point | null) => {
      if (dragStart && end) {
        const region = pointerSelectionToNormalizedRegion(
          dragStart,
          end,
          containerSize,
          natural,
        );
        onChange(region);
      }
      setDragStart(null);
      setDragCurrent(null);
    },
    [containerSize, dragStart, natural, onChange],
  );

  return (
    <div
      ref={containerRef}
      className={cn(
        "relative mx-auto flex h-[min(60vh,520px)] w-full max-w-3xl select-none touch-none items-center justify-center overflow-hidden rounded-lg bg-black/40",
        className,
      )}
      data-testid="image-region-selector"
      onPointerDown={(e) => {
        if (natural.width <= 0) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        const pt = localPoint(e.clientX, e.clientY);
        if (!pt) return;
        setDragStart(pt);
        setDragCurrent(pt);
        onChange(null);
      }}
      onPointerMove={(e) => {
        if (!dragStart) return;
        const pt = localPoint(e.clientX, e.clientY);
        if (pt) setDragCurrent(pt);
      }}
      onPointerUp={(e) => {
        if (!dragStart) return;
        e.currentTarget.releasePointerCapture(e.pointerId);
        finishDrag(localPoint(e.clientX, e.clientY));
      }}
      onPointerLeave={(e) => {
        if (!dragStart || e.buttons !== 0) return;
        finishDrag(localPoint(e.clientX, e.clientY));
      }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={alt}
        className="max-h-full max-w-full object-contain"
        draggable={false}
        onLoad={(e) => {
          const img = e.currentTarget;
          setNatural({ width: img.naturalWidth, height: img.naturalHeight });
        }}
        data-testid="image-region-selector-img"
      />

      {previewRegion && containerSize.width > 0 && natural.width > 0 && (
        <div
          className="pointer-events-none absolute border-2 border-sky-400 bg-sky-400/20 shadow-[0_0_0_9999px_rgba(0,0,0,0.35)]"
          style={normalizedRegionToOverlayStyle(previewRegion, containerSize, natural)}
          data-testid="image-region-selection"
        />
      )}

      <p className="pointer-events-none absolute bottom-3 left-0 right-0 text-center text-xs text-white/80">
        拖拽框选区域
      </p>
    </div>
  );
}
