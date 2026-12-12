"use client";

import { useEffect, useRef, useState } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";

interface LatexFormulaProps {
  expression: string;
  displayMode?: boolean;
  className?: string;
}

export function LatexFormula({
  expression,
  displayMode = true,
  className = "",
}: LatexFormulaProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    setFailed(false);
    try {
      katex.render(expression, el, {
        displayMode,
        throwOnError: true,
        strict: false,
      });
    } catch {
      setFailed(true);
    }
  }, [expression, displayMode]);

  if (failed) {
    return (
      <pre
        className={`rounded-[12px] bg-stone/70 px-3 py-2 font-mono text-xs text-ink overflow-x-auto ${className}`}
      >
        <code>{expression}</code>
      </pre>
    );
  }

  return (
    <div
      ref={containerRef}
      className={`rounded-[12px] bg-stone/70 px-3 py-2.5 text-ink overflow-x-auto shadow-[inset_0_0_0_1px_var(--cb-line)] [&_.katex-display]:my-0 [&_.katex]:text-[0.84rem] ${className}`}
    />
  );
}
