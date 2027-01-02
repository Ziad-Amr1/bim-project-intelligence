"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils/cn";

export function HoldToConfirmButton({
  onConfirm,
  durationMs = 1100,
  disabled = false,
  className,
  children,
  holdingLabel = "Keep holding…",
  ariaLabel,
}: {
  onConfirm: () => void;
  durationMs?: number;
  disabled?: boolean;
  className?: string;
  children: ReactNode;
  holdingLabel?: string;
  ariaLabel?: string;
}) {
  const [holding, setHolding] = useState(false);
  const [progress, setProgress] = useState(0);
  const rafRef = useRef<number | null>(null);
  const startRef = useRef<number>(0);
  const confirmedRef = useRef(false);

  function cancelHold() {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    setHolding(false);
    setProgress(0);
  }

  function startHold() {
    if (disabled || holding) return;
    confirmedRef.current = false;
    setHolding(true);
    startRef.current = performance.now();

    const tick = (now: number) => {
      const ratio = Math.min(1, (now - startRef.current) / durationMs);
      setProgress(ratio);
      if (ratio >= 1) {
        confirmedRef.current = true;
        cancelHold();
        onConfirm();
        return;
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  return (
    <button
      type="button"
      disabled={disabled}
      aria-label={ariaLabel}
      aria-busy={holding}
      onPointerDown={(e) => {
        if (e.button === 0) startHold();
      }}
      onPointerUp={cancelHold}
      onPointerLeave={cancelHold}
      onPointerCancel={cancelHold}
      onKeyDown={(e) => {
        if ((e.key === " " || e.key === "Enter") && !e.repeat) {
          e.preventDefault();
          startHold();
        }
      }}
      onKeyUp={(e) => {
        if (e.key === " " || e.key === "Enter") {
          e.preventDefault();
          cancelHold();
        }
      }}
      className={cn(
        "relative inline-flex h-9 select-none items-center justify-center overflow-hidden rounded-md px-4 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50",
        "bg-status-error/90 text-white hover:bg-status-error",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-0 left-0 bg-black/30"
        style={{
          width: `${Math.round(progress * 100)}%`,
          transition: holding ? "none" : "width var(--motion-fast) var(--ease-out)",
        }}
      />
      <span className="relative z-10 inline-flex items-center gap-1.5">
        {holding ? holdingLabel : children}
      </span>
    </button>
  );
}
