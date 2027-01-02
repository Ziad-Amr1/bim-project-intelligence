"use client";

import { create } from "zustand";

import { playNotificationSound, type SoundTone } from "@/lib/utils/sound";

export type ToastVariant = SoundTone;

export interface ToastItem {
  id: string;
  variant: ToastVariant;
  title: string;
  description?: string;
  durationMs: number;
  createdAt: number;
}

interface ToastOptions {
  description?: string;
  durationMs?: number;
  sound?: boolean;
  dedupeKey?: string;
}

interface ToastStore {
  toasts: ToastItem[];
  push: (variant: ToastVariant, title: string, options?: ToastOptions) => string;
  dismiss: (id: string) => void;
  clear: () => void;
}

const MAX_VISIBLE_TOASTS = 5;
const activeTimers = new Map<string, ReturnType<typeof setTimeout>>();

export const useToastStore = create<ToastStore>((set, get) => ({
  toasts: [],
  push: (variant, title, options = {}) => {
    const id =
      options.dedupeKey ||
      (typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);

    const durationMs = options.durationMs ?? (variant === "error" ? 7000 : 4500);

    const existingTimer = activeTimers.get(id);
    if (existingTimer) {
      clearTimeout(existingTimer);
      activeTimers.delete(id);
    }

    const nextItem: ToastItem = {
      id,
      variant,
      title,
      description: options.description,
      durationMs,
      createdAt: Date.now(),
    };

    set((state) => {
      const filtered = state.toasts.filter((t) => t.id !== id);
      const updated = [...filtered, nextItem].slice(-MAX_VISIBLE_TOASTS);
      return { toasts: updated };
    });

    const shouldPlaySound = options.sound ?? variant !== "info";
    if (shouldPlaySound) {
      playNotificationSound(variant, options.dedupeKey || `${variant}:${title}`);
    }

    if (durationMs > 0) {
      const timer = setTimeout(() => {
        activeTimers.delete(id);
        get().dismiss(id);
      }, durationMs);
      activeTimers.set(id, timer);
    }

    return id;
  },
  dismiss: (id) => {
    const timer = activeTimers.get(id);
    if (timer) {
      clearTimeout(timer);
      activeTimers.delete(id);
    }
    set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) }));
  },
  clear: () => {
    for (const timer of activeTimers.values()) clearTimeout(timer);
    activeTimers.clear();
    set({ toasts: [] });
  },
}));

export const toast = {
  success: (title: string, options?: ToastOptions) =>
    useToastStore.getState().push("success", title, options),
  warning: (title: string, options?: ToastOptions) =>
    useToastStore.getState().push("warning", title, options),
  error: (title: string, options?: ToastOptions) =>
    useToastStore.getState().push("error", title, options),
  info: (title: string, options?: ToastOptions) =>
    useToastStore.getState().push("info", title, options),
};
