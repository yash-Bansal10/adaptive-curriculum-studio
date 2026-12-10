"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { MotionConfig } from "motion/react";

export type CorbelPalette = "ocean" | "pastel" | "sage" | "mono";
export type CorbelTheme = "light" | "dark";

export const CORBEL_PALETTES: Array<{ id: CorbelPalette; label: string; swatches: [string, string, string] }> = [
  { id: "ocean", label: "Ocean", swatches: ["#173f5f", "#9fcbef", "#9fdce0"] },
  { id: "pastel", label: "Pastel", swatches: ["#a9d2f1", "#a7e1ca", "#f6b4a3"] },
  { id: "sage", label: "Sage", swatches: ["#234a3a", "#bfe0c4", "#ece2a8"] },
  { id: "mono", label: "Mono", swatches: ["#121212", "#ffffff", "#d2d2cd"] },
];

interface CorbelThemeContextValue {
  theme: CorbelTheme;
  palette: CorbelPalette;
  setTheme: (next: CorbelTheme) => void;
  toggleTheme: () => void;
  setPalette: (next: CorbelPalette) => void;
  cyclePalette: () => void;
}

const CorbelThemeContext = createContext<CorbelThemeContextValue | null>(null);

const THEME_KEY = "acs_corbel_theme";
const PALETTE_KEY = "acs_corbel_palette";

export function CorbelThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<CorbelTheme>("light");
  const [palette, setPaletteState] = useState<CorbelPalette>("ocean");

  useEffect(() => {
    try {
      const savedTheme = window.localStorage.getItem(THEME_KEY);
      if (savedTheme === "light" || savedTheme === "dark") {
        setThemeState(savedTheme);
      }
      const savedPalette = window.localStorage.getItem(PALETTE_KEY);
      if (
        savedPalette === "ocean" ||
        savedPalette === "pastel" ||
        savedPalette === "sage" ||
        savedPalette === "mono"
      ) {
        setPaletteState(savedPalette);
      }
    } catch {
      /* localStorage unavailable in restricted contexts */
    }
  }, []);

  const setTheme = useCallback((next: CorbelTheme) => {
    setThemeState(next);
    try {
      window.localStorage.setItem(THEME_KEY, next);
    } catch {
      /* ignore storage errors */
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => {
      const next: CorbelTheme = prev === "dark" ? "light" : "dark";
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch {
        /* ignore storage errors */
      }
      return next;
    });
  }, []);

  const setPalette = useCallback((next: CorbelPalette) => {
    setPaletteState(next);
    try {
      window.localStorage.setItem(PALETTE_KEY, next);
    } catch {
      /* ignore storage errors */
    }
  }, []);

  const cyclePalette = useCallback(() => {
    setPaletteState((prev) => {
      const idx = CORBEL_PALETTES.findIndex((p) => p.id === prev);
      const next = CORBEL_PALETTES[(idx + 1) % CORBEL_PALETTES.length]?.id ?? "ocean";
      try {
        window.localStorage.setItem(PALETTE_KEY, next);
      } catch {
        /* ignore storage errors */
      }
      return next;
    });
  }, []);

  return (
    <CorbelThemeContext.Provider
      value={{ theme, palette, setTheme, toggleTheme, setPalette, cyclePalette }}
    >
      <MotionConfig reducedMotion="user">
        <div
          data-theme={theme}
          data-palette={palette}
          className="cb relative isolate min-h-screen w-full min-w-0 overflow-x-clip flex flex-col"
        >
          <div
            className="cb-mesh pointer-events-none fixed inset-0 -z-10 overflow-hidden"
            aria-hidden="true"
          >
            <i />
            <i />
            <i />
          </div>
          {children}
        </div>
      </MotionConfig>
    </CorbelThemeContext.Provider>
  );
}

export function useCorbelTheme(): CorbelThemeContextValue {
  const ctx = useContext(CorbelThemeContext);
  if (!ctx) {
    throw new Error("useCorbelTheme must be used inside CorbelThemeProvider");
  }
  return ctx;
}
