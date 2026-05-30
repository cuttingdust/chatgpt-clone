"use client";

import * as React from "react";
import { cn } from "@/lib/utils";
import { ImageLightbox } from "@/components/ui/image-lightbox";

/**
 * Minimal avatar — image with letter-fallback if `src` missing/errored.
 * Set `previewable` to open a full-screen lightbox on click (when image loads).
 */
interface AvatarProps extends React.HTMLAttributes<HTMLDivElement> {
  src?: string | null;
  alt?: string;
  fallback?: string;
  size?: number;
  /** Tap/click to open full-screen image preview */
  previewable?: boolean;
}

export function Avatar({
  src,
  alt = "",
  fallback,
  size = 32,
  previewable = false,
  className,
  onClick,
  ...rest
}: AvatarProps) {
  const [errored, setErrored] = React.useState(false);
  const [previewOpen, setPreviewOpen] = React.useState(false);
  const initials =
    fallback?.trim().slice(0, 2).toUpperCase() ||
    alt.trim().slice(0, 2).toUpperCase() ||
    "?";
  const showImg = src && !errored;
  const canPreview = previewable && showImg && !!src;

  function handleClick(e: React.MouseEvent<HTMLDivElement>) {
    onClick?.(e);
    if (canPreview && !e.defaultPrevented) setPreviewOpen(true);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLDivElement>) {
    if (canPreview && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      setPreviewOpen(true);
    }
  }

  return (
    <>
      <div
        className={cn(
          "relative inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-full bg-muted text-xs font-medium text-muted-foreground",
          canPreview &&
            "cursor-zoom-in ring-offset-background transition hover:ring-2 hover:ring-ring/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          className,
        )}
        style={{ width: size, height: size }}
        onClick={handleClick}
        onKeyDown={canPreview ? handleKeyDown : undefined}
        role={canPreview ? "button" : undefined}
        tabIndex={canPreview ? 0 : undefined}
        aria-label={canPreview ? `${alt || "头像"}，点击查看大图` : undefined}
        data-testid={canPreview ? "avatar-previewable" : undefined}
        {...rest}
      >
        {showImg ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={src ?? undefined}
            alt={alt}
            width={size}
            height={size}
            className="pointer-events-none h-full w-full object-cover"
            onError={() => setErrored(true)}
          />
        ) : (
          <span aria-hidden="true">{initials}</span>
        )}
      </div>

      {canPreview && (
        <ImageLightbox
          src={src}
          alt={alt}
          open={previewOpen}
          onClose={() => setPreviewOpen(false)}
        />
      )}
    </>
  );
}
