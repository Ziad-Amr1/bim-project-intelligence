"use client";

import { useEffect, useState, type RefObject } from "react";
import { Check, Copy } from "lucide-react";

export function SelectionToolbar({
  containerRef,
}: {
  containerRef: RefObject<HTMLElement | null>;
}) {
  const [pos, setPos] = useState<{ top: number; left: number; text: string } | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    function updateSelection() {
      const container = containerRef.current;
      const sel = window.getSelection();
      if (!container || !sel || sel.isCollapsed || sel.rangeCount === 0) {
        setPos(null);
        return;
      }
      const text = sel.toString().trim();
      if (!text) {
        setPos(null);
        return;
      }
      const range = sel.getRangeAt(0);
      if (!container.contains(range.commonAncestorContainer)) {
        setPos(null);
        return;
      }
      const rect = range.getBoundingClientRect();
      if (rect.width === 0 && rect.height === 0) {
        setPos(null);
        return;
      }
      const top = Math.max(8, rect.top - 40);
      const left = Math.min(window.innerWidth - 110, Math.max(12, rect.left + rect.width / 2 - 44));
      setPos({ top, left, text });
      setCopied(false);
    }

    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setPos(null);
    }

    document.addEventListener("selectionchange", updateSelection);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("selectionchange", updateSelection);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [containerRef]);

  if (!pos) return null;

  async function handleCopy() {
    if (!pos) return;
    try {
      await navigator.clipboard.writeText(pos.text);
      setCopied(true);
      window.setTimeout(() => setPos(null), 700);
    } catch {
      setPos(null);
    }
  }

  return (
    <div
      role="toolbar"
      aria-label="Selection actions"
      style={{ top: pos.top, left: pos.left }}
      className="reka-pop-in fixed z-50 flex items-center gap-1 rounded-md border border-primary/40 bg-elevated px-2 py-1 shadow-lg"
    >
      <button
        type="button"
        onMouseDown={(e) => e.preventDefault()}
        onClick={handleCopy}
        className="inline-flex items-center gap-1 text-[11px] font-medium text-foreground hover:text-primary focus-visible:outline-none"
      >
        {copied ? <Check className="size-3 text-status-success" aria-hidden="true" /> : <Copy className="size-3" aria-hidden="true" />}
        <span>{copied ? "Copied" : "Copy"}</span>
      </button>
    </div>
  );
}
