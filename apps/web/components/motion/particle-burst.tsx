"use client";

import { useEffect, useState, type CSSProperties } from "react";

const PARTICLES = [
  { px: "-26px", py: "-22px", color: "#8B5CF6" },
  { px: "-14px", py: "-32px", color: "#A78BFA" },
  { px: "0px", py: "-36px", color: "#22C55E" },
  { px: "14px", py: "-32px", color: "#8B5CF6" },
  { px: "26px", py: "-22px", color: "#F3F1ED" },
  { px: "-30px", py: "-6px", color: "#A78BFA" },
  { px: "30px", py: "-6px", color: "#22C55E" },
  { px: "-18px", py: "14px", color: "#8B5CF6" },
  { px: "18px", py: "14px", color: "#A78BFA" },
  { px: "0px", py: "18px", color: "#F3F1ED" },
];

export function ParticleBurst({ trigger }: { trigger: number }) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (trigger <= 0) return;
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;

    setVisible(true);
    const id = window.setTimeout(() => setVisible(false), 620);
    return () => window.clearTimeout(id);
  }, [trigger]);

  if (!visible) return null;

  return (
    <span
      aria-hidden="true"
      className="pointer-events-none relative inline-block size-0 align-middle"
    >
      {PARTICLES.map((p, idx) => (
        <span
          key={idx}
          className="reka-particle absolute left-0 top-0 size-1.5 rounded-full"
          style={
            {
              backgroundColor: p.color,
              "--px": p.px,
              "--py": p.py,
            } as CSSProperties
          }
        />
      ))}
    </span>
  );
}
