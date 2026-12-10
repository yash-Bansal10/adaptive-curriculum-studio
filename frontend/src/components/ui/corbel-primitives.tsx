"use client";

import {
  useEffect,
  useRef,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import {
  animate,
  motion,
  useMotionValue,
  useReducedMotion,
  useTransform,
} from "motion/react";
import { cn } from "@/lib/utils";

export const CORBEL_EXPO: [number, number, number, number] = [0.16, 1, 0.3, 1];
export const CORBEL_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

export function initialsOf(name: string): string {
  const parts = name
    .replace(/&/g, "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w.charAt(0).toUpperCase());
  return parts.join("") || "AC";
}

export function CountUp({
  value,
  format = (n) => String(Math.round(n)),
  duration = 0.9,
  className,
}: {
  value: number;
  format?: (n: number) => string;
  duration?: number;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(value);
  const text = useTransform(mv, (v) => format(v));

  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const controls = animate(mv, value, { duration, ease: [0.33, 1, 0.68, 1] });
    return () => controls.stop();
  }, [duration, mv, reduce, value]);

  return <motion.span className={cn("tabular-nums", className)}>{text}</motion.span>;
}

export function RiseTitle({
  text,
  as = "h1",
  className,
}: {
  text: string;
  as?: "h1" | "h2";
  className?: string;
}) {
  const Tag = as === "h1" ? motion.h1 : motion.h2;
  return (
    <Tag
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.45, ease: CORBEL_EXPO }}
      className={cn("font-semibold tracking-[-0.025em] text-ink", className)}
    >
      {text}
    </Tag>
  );
}

export function GlassPane({
  children,
  className,
  delay = 0,
  "aria-label": ariaLabel,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
  "aria-label"?: string;
}) {
  return (
    <motion.section
      aria-label={ariaLabel}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: CORBEL_EXPO, delay }}
      className={cn("cb-pane p-5", className)}
    >
      {children}
    </motion.section>
  );
}

export function Segmented<T extends string>({
  items,
  value,
  onChange,
  label,
  small = false,
  tabs = false,
  counts,
  className,
}: {
  items: ReadonlyArray<{ id: T; label: string }>;
  value: T;
  onChange: (v: T) => void;
  label: string;
  small?: boolean;
  tabs?: boolean;
  counts?: Partial<Record<T, number>>;
  className?: string;
}) {
  const idx = Math.max(
    0,
    items.findIndex((x) => x.id === value),
  );
  const trackRef = useRef<HTMLDivElement | null>(null);

  function handleKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const nextIdx = (idx + (e.key === "ArrowRight" ? 1 : items.length - 1)) % items.length;
    const next = items[nextIdx];
    if (!next) return;
    onChange(next.id);
    const buttons = trackRef.current?.querySelectorAll("button");
    buttons?.[nextIdx]?.focus();
  }

  return (
    <div
      ref={trackRef}
      role={tabs ? "tablist" : "group"}
      aria-label={label}
      onKeyDown={handleKeyDown}
      className={cn(
        "relative inline-grid auto-cols-fr grid-flow-col rounded-full bg-stone p-[3px] shadow-[inset_0_0_0_1px_var(--cb-line)]",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-y-[3px] left-[3px]"
        style={{ width: `calc((100% - 6px) / ${items.length})` }}
      >
        <motion.span
          className="block h-full rounded-full bg-[var(--cb-glass-3)] shadow-[0_2px_8px_rgba(20,40,56,.1)] [.cb[data-theme=dark]_&]:bg-white/15"
          initial={false}
          animate={{ x: `${idx * 100}%` }}
          transition={{ duration: 0.45, ease: CORBEL_EXPO }}
        />
      </span>
      {items.map((item) => {
        const active = item.id === value;
        const count = counts?.[item.id];
        return (
          <button
            key={item.id}
            type="button"
            role={tabs ? "tab" : undefined}
            aria-selected={tabs ? active : undefined}
            aria-pressed={tabs ? undefined : active}
            tabIndex={tabs && !active ? -1 : 0}
            onClick={() => onChange(item.id)}
            className={cn(
              "relative z-[1] inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-semibold transition-colors",
              small ? "h-7 px-3 text-xs" : "h-8 px-3.5 text-xs",
              active ? "text-ink" : "text-inkMuted hover:text-ink",
            )}
          >
            {item.label}
            {count !== undefined && (
              <span
                className={cn(
                  "min-w-5 rounded-full px-1.5 text-center text-[11px] font-semibold leading-[18px]",
                  active
                    ? "bg-[var(--cb-primary-soft)] text-[var(--cb-primary-ink)]"
                    : "bg-stone text-inkMuted",
                )}
              >
                {count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function KpiTile({
  tone,
  label,
  value,
  sublabel,
  rightSlot,
  delay = 0,
}: {
  tone: "sky" | "mint" | "lemon" | "coral";
  label: string;
  value: ReactNode;
  sublabel: string;
  rightSlot?: ReactNode;
  delay?: number;
}) {
  return (
    <motion.article
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.48, ease: CORBEL_EASE, delay }}
      whileHover={{ y: -2, transition: { duration: 0.3, ease: CORBEL_EASE } }}
      className={cn("cb-tile grid min-w-0 gap-2.5 px-5 py-4", `cb-${tone}`)}
    >
      <div className="text-xs font-semibold text-inkMuted">{label}</div>
      <div className="flex items-end justify-between gap-3">
        <div className="min-w-0">
          <div className="text-2xl font-semibold leading-tight tracking-[-0.025em] text-ink tabular-nums">
            {value}
          </div>
          <div className="mt-1 text-xs text-inkMuted truncate">{sublabel}</div>
        </div>
        {rightSlot && (
          <div className="shrink-0" aria-hidden="true">
            {rightSlot}
          </div>
        )}
      </div>
    </motion.article>
  );
}

export function MiniRing({ ratio }: { ratio: number }) {
  const clamped = Math.max(0, Math.min(1, ratio));
  return (
    <span className="relative inline-block h-11 w-11">
      <svg viewBox="0 0 44 44" className="h-full w-full -rotate-90">
        <circle cx="22" cy="22" r="17" fill="none" strokeWidth={5} stroke="var(--cb-well)" />
        <motion.circle
          cx="22"
          cy="22"
          r="17"
          fill="none"
          strokeWidth={5}
          stroke="var(--cb-primary)"
          strokeLinecap="round"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: clamped }}
          transition={{ duration: 0.9, ease: CORBEL_EXPO }}
        />
      </svg>
      <span className="absolute inset-0 grid place-items-center text-[11px] font-bold text-ink tabular-nums">
        {Math.round(clamped * 100)}%
      </span>
    </span>
  );
}

export function MiniBars({ values }: { values: number[] }) {
  const max = Math.max(1, ...values);
  return (
    <span className="flex h-10 items-end gap-1">
      {values.map((v, i) => {
        const pct = Math.max(14, Math.round((v / max) * 100));
        return (
          <span
            key={i}
            className="w-2.5 h-full rounded-[4px] bg-[var(--cb-well)] overflow-hidden relative flex items-end"
          >
            <motion.span
              className="w-full rounded-[4px]"
              style={{
                background: i === values.length - 1 ? "var(--cb-primary)" : "var(--cb-c2)",
              }}
              initial={{ height: "0%" }}
              animate={{ height: `${pct}%` }}
              transition={{ duration: 0.7, ease: CORBEL_EXPO, delay: i * 0.06 }}
            />
          </span>
        );
      })}
    </span>
  );
}
