"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, LogOut, Moon, Palette, Plus, Sun } from "lucide-react";
import { CORBEL_PALETTES, useCorbelTheme } from "@/components/ui/corbel-theme";
import { initialsOf } from "@/components/ui/corbel-primitives";
import { clearAuthSession } from "@/lib/auth-storage";
import type { UserPublicDTO } from "@/types/api";

interface TopBarProps {
  user: UserPublicDTO | null;
  showBackToCourses?: boolean;
  rightSlot?: React.ReactNode;
}

export function TopBar({ user, showBackToCourses = false, rightSlot }: TopBarProps) {
  const router = useRouter();
  const { theme, toggleTheme, palette, cyclePalette } = useCorbelTheme();
  const activePalette = CORBEL_PALETTES.find((p) => p.id === palette) ?? CORBEL_PALETTES[0];

  function handleLogout() {
    clearAuthSession();
    router.replace("/login");
  }

  return (
    <header className="w-full max-w-[100rem] mx-auto px-4 sm:px-6 pt-4 pb-2 flex flex-wrap items-center justify-between gap-3 shrink-0">
      <div className="flex items-center gap-3 min-w-0">
        <Link
          href="/onboarding"
          className="inline-flex items-center gap-2.5 text-sm font-bold tracking-[-0.02em] text-ink hover:opacity-85 transition-opacity min-w-0 rounded-xl"
        >
          <span
            className="grid h-9 w-9 place-items-center rounded-[12px] bg-shell text-[var(--cb-on-pill)] font-mono text-xs font-bold shrink-0 shadow-[var(--cb-shadow-lift)]"
            aria-hidden="true"
          >
            AC
          </span>
          <span className="truncate text-[15px] sm:text-base">Adaptive Curriculum Studio</span>
        </Link>

        {showBackToCourses && (
          <Link href="/onboarding" className="cb-btn h-8 px-3 text-xs shrink-0">
            <ArrowLeft className="w-3.5 h-3.5 text-signal" strokeWidth={2} aria-hidden="true" />
            <span>All Courses</span>
          </Link>
        )}

        {!showBackToCourses && user && (
          <Link href="/onboarding" className="hidden sm:inline-flex cb-btn h-8 px-3 text-xs shrink-0">
            <Plus className="w-3.5 h-3.5 text-signal" strokeWidth={2} aria-hidden="true" />
            <span>New Course</span>
          </Link>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 min-w-0">
        {rightSlot}

        <button
          type="button"
          onClick={cyclePalette}
          aria-label={`Palette: ${activePalette.label}. Switch color palette`}
          title={`Palette: ${activePalette.label}`}
          className="cb-btn h-8 px-2.5 text-xs"
        >
          <Palette className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
          <span className="hidden md:inline">{activePalette.label}</span>
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          title={theme === "dark" ? "Light theme" : "Dark theme"}
          className="cb-btn h-8 w-8 px-0 justify-center"
        >
          {theme === "dark" ? (
            <Sun className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Moon className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>

        {user && (
          <div className="flex items-center gap-2 pl-1">
            <div className="hidden md:flex items-center gap-2 rounded-full bg-shellSurface px-2.5 py-1 shadow-[inset_0_0_0_1px_var(--cb-line)] min-w-0">
              <span className="cb-av h-6 w-6 text-[11px]" aria-hidden="true">
                {initialsOf(user.full_name)}
              </span>
              <span className="text-xs font-semibold text-ink max-w-32 truncate">
                {user.full_name}
              </span>
              <span className="font-mono text-[11px] uppercase px-1.5 py-0.5 rounded-full bg-stone text-inkMuted shrink-0">
                {user.role}
              </span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              className="cb-btn h-8 px-3 text-xs"
            >
              <LogOut className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
