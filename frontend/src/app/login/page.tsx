"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, Eye, EyeOff, Lock, Mail, Moon, Palette, Sun, User } from "lucide-react";
import { RiseTitle, Segmented } from "@/components/ui/corbel-primitives";
import { CORBEL_PALETTES, useCorbelTheme } from "@/components/ui/corbel-theme";
import { ApiRequestError, apiRequest } from "@/lib/api-client";
import { setAuthSession } from "@/lib/auth-storage";
import type { TokenResponse, UserRole } from "@/types/api";

const SYSTEM_SPEC_ROWS = [
  { key: "Orchestration", value: "5-Agent LangGraph Cyclic StateGraph" },
  { key: "Reflection", value: "Pedagogical Critic Gate (max 2 revisions)" },
  { key: "Retrieval", value: "Offline BM25 + Local Vector Index" },
  { key: "Code Grader", value: "AST-Allowlisted Python Subprocess (3s)" },
  { key: "LLM Routing", value: "Gemini <-> Groq Failover + SQLite Cache" },
];

export default function LoginPage() {
  const router = useRouter();
  const { theme, toggleTheme, palette, cyclePalette } = useCorbelTheme();
  const activePalette = CORBEL_PALETTES.find((p) => p.id === palette) ?? CORBEL_PALETTES[0];

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState<UserRole>("student");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    if (!email.trim()) {
      setError("Enter your email address.");
      return;
    }
    if (mode === "register" && fullName.trim().length < 2) {
      setError("Full name must be at least 2 characters.");
      return;
    }
    if (mode === "register" && password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setSubmitting(true);
    try {
      const endpoint = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const payload =
        mode === "login"
          ? { email, password }
          : { email, full_name: fullName, password, role };

      const data = await apiRequest<TokenResponse>(endpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setAuthSession(data.access_token, data.user);
      router.push("/onboarding");
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setError(err.message);
      } else {
        setError("Unable to reach the authentication service. Ensure the backend server is running.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen w-full max-w-[100rem] mx-auto px-4 sm:px-6 py-6 flex flex-col justify-between gap-6">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span
            className="grid h-9 w-9 place-items-center rounded-[12px] bg-shell text-[var(--cb-on-pill)] font-mono text-xs font-bold shadow-[var(--cb-shadow-lift)]"
            aria-hidden="true"
          >
            AC
          </span>
          <span className="text-base font-bold tracking-[-0.02em] text-ink">
            Adaptive Curriculum Studio
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={cyclePalette}
            aria-label={`Palette: ${activePalette.label}. Switch color palette`}
            className="cb-btn h-8 px-3 text-xs"
          >
            <Palette className="w-3.5 h-3.5 text-signal" strokeWidth={1.75} aria-hidden="true" />
            <span>{activePalette.label}</span>
          </button>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="cb-btn h-8 w-8 px-0 justify-center"
          >
            {theme === "dark" ? (
              <Sun className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
            ) : (
              <Moon className="w-3.5 h-3.5" strokeWidth={1.75} aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      <div className="my-auto grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
        <section className="lg:col-span-5 cb-ocean p-7 sm:p-9 flex flex-col justify-between">
          <div>
            <span className="inline-flex items-center rounded-full bg-white/15 px-3 py-1 text-xs font-semibold mb-5">
              Multi-Agent Adaptive Learning Workbench
            </span>

            <h1 className="text-2xl lg:text-3xl font-semibold tracking-[-0.025em] leading-tight max-w-md">
              Closed-loop curriculum synthesis and adaptive diagnostics.
            </h1>
            <p className="mt-3 text-sm opacity-85 leading-relaxed max-w-md">
              Build personalized learning graphs, complete Critic-audited assignments, and inspect
              live multi-agent reasoning in one workbench.
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-hairline">
            <div className="text-xs font-mono uppercase tracking-wider opacity-75 mb-3">
              Runtime Architecture
            </div>
            <dl className="divide-y divide-hairline text-xs">
              {SYSTEM_SPEC_ROWS.map((row) => (
                <div key={row.key} className="py-2.5 flex items-baseline justify-between gap-4">
                  <dt className="opacity-75 font-mono">{row.key}</dt>
                  <dd className="font-semibold text-right">{row.value}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="lg:col-span-7 flex items-center justify-center">
          <div className="w-full max-w-lg cb-pane p-6 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-4 pb-5 mb-6 border-b border-hairline">
              <RiseTitle
                as="h2"
                text={mode === "login" ? "Sign in to workspace" : "Create workspace account"}
                className="text-xl"
              />
              <Segmented
                small
                label="Authentication mode"
                items={[
                  { id: "login", label: "Sign In" },
                  { id: "register", label: "Register" },
                ]}
                value={mode}
                onChange={(next) => {
                  setMode(next);
                  setError(null);
                }}
              />
            </div>

            {error && (
              <div
                role="alert"
                className="mb-5 flex items-start gap-2.5 rounded-[14px] bg-[var(--cb-down-soft)] px-4 py-3 text-xs font-medium text-[var(--cb-down)]"
              >
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label htmlFor="fullName" className="block text-xs font-semibold text-inkMuted mb-1.5">
                      Full Name
                    </label>
                    <div className="relative">
                      <User
                        className="w-4 h-4 text-inkMuted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                        strokeWidth={1.75}
                        aria-hidden="true"
                      />
                      <input
                        id="fullName"
                        type="text"
                        required
                        minLength={2}
                        autoComplete="name"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Aarav Sharma"
                        className="cb-input pl-10 text-sm"
                      />
                    </div>
                  </div>

                  <div>
                    <span id="roleGroupLabel" className="block text-xs font-semibold text-inkMuted mb-1.5">
                      Account Role
                    </span>
                    <Segmented
                      label="Account Role"
                      items={[
                        { id: "student", label: "Student" },
                        { id: "teacher", label: "Teacher" },
                      ]}
                      value={role}
                      onChange={setRole}
                      className="w-full"
                    />
                  </div>
                </>
              )}

              <div>
                <label htmlFor="email" className="block text-xs font-semibold text-inkMuted mb-1.5">
                  Email Address
                </label>
                <div className="relative">
                  <Mail
                    className="w-4 h-4 text-inkMuted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  <input
                    id="email"
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="student@kiet.edu"
                    className="cb-input pl-10 text-sm"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="password" className="block text-xs font-semibold text-inkMuted mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock
                    className="w-4 h-4 text-inkMuted absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                    strokeWidth={1.75}
                    aria-hidden="true"
                  />
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={mode === "register" ? 8 : 1}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === "register" ? "Minimum 8 characters" : "Enter your password"}
                    className="cb-input pl-10 pr-11 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-full text-inkMuted hover:text-ink hover:bg-stone transition-colors"
                  >
                    {showPassword ? (
                      <EyeOff className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
                    ) : (
                      <Eye className="w-4 h-4" strokeWidth={1.75} aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="cb-btn cb-btn-ink w-full h-11 text-sm mt-2"
              >
                {submitting
                  ? mode === "login"
                    ? "Signing in..."
                    : "Creating account..."
                  : mode === "login"
                    ? "Sign In"
                    : "Create Account & Continue"}
              </button>
            </form>
          </div>
        </section>
      </div>

      <footer className="text-xs text-inkMuted text-center">
        Local RAG &middot; Dual Gemini/Groq Failover &middot; AST-Sandboxed Evaluation
      </footer>
    </main>
  );
}
