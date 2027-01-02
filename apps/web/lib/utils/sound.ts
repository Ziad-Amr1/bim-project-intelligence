"use client";

import { useWorkspaceStore } from "@/lib/store/workspace-store";

export type SoundTone = "success" | "warning" | "error" | "info";

let audioCtx: AudioContext | null = null;
const recentEventTimes = new Map<string, number>();
const DEDUPE_COOLDOWN_MS = 2500;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  try {
    if (!audioCtx) {
      audioCtx = new Ctor();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  } catch {
    return null;
  }
}

export function playNotificationSound(tone: SoundTone, eventKey?: string): void {
  try {
    if (!useWorkspaceStore.getState().soundEnabled) return;

    const now = Date.now();
    const key = eventKey || `tone:${tone}`;
    const last = recentEventTimes.get(key) || 0;
    if (now - last < DEDUPE_COOLDOWN_MS) return;
    recentEventTimes.set(key, now);

    // Prune stale keys periodically
    if (recentEventTimes.size > 64) {
      for (const [k, ts] of recentEventTimes.entries()) {
        if (now - ts > DEDUPE_COOLDOWN_MS * 2) recentEventTimes.delete(k);
      }
    }

    const ctx = getAudioContext();
    if (!ctx) return;

    const start = ctx.currentTime;
    const notes: Array<{ freq: number; delay: number; dur: number; type: OscillatorType; gain: number }> =
      tone === "success"
        ? [
            { freq: 523.25, delay: 0, dur: 0.11, type: "sine", gain: 0.08 },
            { freq: 659.25, delay: 0.09, dur: 0.15, type: "sine", gain: 0.08 },
          ]
        : tone === "warning"
          ? [
              { freq: 440, delay: 0, dur: 0.1, type: "triangle", gain: 0.09 },
              { freq: 440, delay: 0.13, dur: 0.12, type: "triangle", gain: 0.08 },
            ]
          : tone === "error"
            ? [
                { freq: 330, delay: 0, dur: 0.13, type: "sawtooth", gain: 0.06 },
                { freq: 246.94, delay: 0.12, dur: 0.2, type: "sawtooth", gain: 0.06 },
              ]
            : [{ freq: 587.33, delay: 0, dur: 0.1, type: "sine", gain: 0.05 }];

    for (const note of notes) {
      const osc = ctx.createOscillator();
      const gainNode = ctx.createGain();
      osc.type = note.type;
      osc.frequency.setValueAtTime(note.freq, start + note.delay);

      gainNode.gain.setValueAtTime(0.0001, start + note.delay);
      gainNode.gain.exponentialRampToValueAtTime(note.gain, start + note.delay + 0.015);
      gainNode.gain.exponentialRampToValueAtTime(0.0001, start + note.delay + note.dur);

      osc.connect(gainNode);
      gainNode.connect(ctx.destination);
      osc.start(start + note.delay);
      osc.stop(start + note.delay + note.dur + 0.02);
    }
  } catch {
    // Never let audio restrictions interfere with UI notifications
  }
}
