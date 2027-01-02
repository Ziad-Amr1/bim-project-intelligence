"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils/cn";

export function ElasticScrollArea({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [pull, setPull] = useState(0);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    };
  }, []);

  function onWheel(e: React.WheelEvent<HTMLDivElement>) {
    const el = ref.current;
    if (!el) return;
    const atTop = el.scrollTop <= 0 && e.deltaY < 0;
    const atBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 1 && e.deltaY > 0;
    if (!atTop && !atBottom) {
      if (pull !== 0) setPull(0);
      return;
    }
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;

    const delta = atTop ? Math.min(14, Math.abs(e.deltaY) * 0.14) : -Math.min(14, Math.abs(e.deltaY) * 0.14);
    setPull(delta);
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => setPull(0), 180);
  }

  return (
    <div
      ref={ref}
      onWheel={onWheel}
      className={cn("overflow-y-auto overscroll-contain", className)}
    >
      <div
        style={{
          transform: `translateY(${pull}px)`,
          transition: pull === 0 ? "transform var(--motion-standard) var(--ease-spring)" : "transform 60ms linear",
        }}
      >
        {children}
      </div>
    </div>
  );
}
