"use client";

import { useCallback, useEffect, useState } from "react";
import { MOBILE_MEDIA_QUERY } from "@/lib/mobile-layout";
import { useMediaQuery } from "@/hooks/use-media-query";

export function useMobileSidebar() {
  const isMobile = useMediaQuery(MOBILE_MEDIA_QUERY);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!isMobile) setOpen(false);
  }, [isMobile]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  const toggle = useCallback(() => setOpen((value) => !value), []);
  const close = useCallback(() => setOpen(false), []);

  return { isMobile, open, toggle, close };
}
