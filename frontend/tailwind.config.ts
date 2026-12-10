import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        shell: "var(--cb-pill)",
        shellSurface: "var(--cb-glass-2)",
        shellBorder: "var(--cb-line-2)",
        canvas: "var(--cb-bg)",
        surface: "var(--cb-surface)",
        stone: "var(--cb-well)",
        hairline: "var(--cb-line)",
        controlBorder: "var(--cb-line-2)",
        ink: "var(--cb-text)",
        inkMuted: "var(--cb-muted)",
        signal: "var(--cb-primary)",
        signalHover: "var(--cb-primary-ink)",
        signalAccent: "var(--cb-primary-2)",
      },
      fontFamily: {
        sans: [
          "Urbanist",
          "Avenir Next",
          "Avenir",
          "Segoe UI Variable Display",
          "Segoe UI",
          "Helvetica Neue",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Consolas",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};

export default config;
