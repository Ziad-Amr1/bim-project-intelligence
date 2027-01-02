"use client";

import { useRef, useState, type ReactNode } from "react";
import { Trash2 } from "lucide-react";

import { cn } from "@/lib/utils/cn";

const REVEAL_WIDTH = 88;
const TRIGGER_THRESHOLD = 46;

export function SwipeActionCard({
  children,
  onAction,
  actionLabel = "Delete",
  className,
}: {
  children: ReactNode;
  onAction: () => void;
  actionLabel?: string;
  className?: string;
}) {
  const [offset, setOffset] = useState(0);
  const [dragging, setDragging] = useState(false);
  const startX = useRef(0);
  const startOffset = useRef(0);
  const swipedRef = useRef(false);

  function onPointerDown(e: React.PointerEvent<HTMLDivElement>) {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    startX.current = e.clientX;
    startOffset.current = offset;
    swipedRef.current = false;
    setDragging(true);
  }

  function onPointerMove(e: React.PointerEvent<HTMLDivElement>) {
    if (!dragging) return;
    const dx = e.clientX - startX.current;
    if (Math.abs(dx) > 8) swipedRef.current = true;
    // Allow left-swipe up to -REVEAL_WIDTH with subtle resistance beyond
    const raw = startOffset.current + dx;
    const clamped = raw > 0 ? 0 : raw < -REVEAL_WIDTH ? -REVEAL_WIDTH - (Math.abs(raw) - REVEAL_WIDTH) * 0.2 : raw;
    setOffset(clamped);
  }

  function finishDrag() {
    if (!dragging) return;
    setDragging(false);
    if (offset <= -TRIGGER_THRESHOLD) {
      setOffset(-REVEAL_WIDTH);
    } else {
      setOffset(0);
    }
  }

  return (
    <div className={cn("relative overflow-hidden rounded-lg", className)}>
      {/* Revealed contextual action behind card */}
      <div
        className="absolute inset-y-0 right-0 flex items-center justify-end bg-status-error/90 px-3"
        style={{ width: REVEAL_WIDTH }}
      >
        <button
          type="button"
          tabIndex={offset < 0 ? 0 : -1}
          aria-label={actionLabel}
          onClick={(e) => {
            e.stopPropagation();
            setOffset(0);
            onAction();
          }}
          className="flex flex-col items-center gap-0.5 text-[11px] font-medium text-white focus-visible:outline-none focus-visible:underline"
        >
          <Trash2 className="size-4" aria-hidden="true" />
          <span>{actionLabel}</span>
        </button>
      </div>

      {/* Foreground swipeable card */}
      <div
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={finishDrag}
        onPointerCancel={finishDrag}
        onClickCapture={(e) => {
          if (swipedRef.current) {
            e.stopPropagation();
            swipedRef.current = false;
          }
        }}
        style={{
          transform: `translateX(${offset}px)`,
          transition: dragging ? "none" : "transform var(--motion-standard) var(--ease-out)",
        }}
        className="relative z-10 touch-pan-y bg-surface"
      >
        {children}
      </div>
    </div>
  );
}
