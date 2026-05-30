"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/utils";

interface DropdownPanelProps {
  open: boolean;
  onClose: () => void;
  anchorRef: React.RefObject<HTMLElement | null>;
  children: React.ReactNode;
  className?: string;
  width?: number;
  testId?: string;
}

export function DropdownPanel({
  open,
  onClose,
  anchorRef,
  children,
  className,
  width = 320,
  testId,
}: DropdownPanelProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const [mounted, setMounted] = useState(false);
  const [style, setStyle] = useState<{ top: number; left: number; width: number } | null>(null);

  useEffect(() => {
    setMounted(true);
  }, []);

  useLayoutEffect(() => {
    if (!open || !anchorRef.current) {
      setStyle(null);
      return;
    }

    const updatePosition = () => {
      const rect = anchorRef.current!.getBoundingClientRect();
      const panelWidth = Math.min(width, window.innerWidth - 16);
      const left = Math.min(Math.max(8, rect.left), window.innerWidth - panelWidth - 8);
      setStyle({
        top: rect.bottom + 4,
        left,
        width: panelWidth,
      });
    };

    updatePosition();
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [open, anchorRef, width]);

  useEffect(() => {
    if (!open) return;

    function handlePointerDown(event: MouseEvent | TouchEvent) {
      const target = event.target as Node;
      if (anchorRef.current?.contains(target) || panelRef.current?.contains(target)) return;
      onClose();
    }

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("touchstart", handlePointerDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("touchstart", handlePointerDown);
    };
  }, [open, onClose, anchorRef]);

  if (!mounted || !open || !style) return null;

  return createPortal(
    <div
      ref={panelRef}
      style={{
        position: "fixed",
        top: style.top,
        left: style.left,
        width: style.width,
        zIndex: 100,
      }}
      className={cn(
        "overflow-hidden rounded-lg border border-border bg-popover text-popover-foreground shadow-lg",
        className,
      )}
      data-testid={testId}
    >
      {children}
    </div>,
    document.body,
  );
}
