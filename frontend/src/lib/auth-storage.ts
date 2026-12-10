import type { UserPublicDTO } from "@/types/api";

const TOKEN_KEY = "acs_access_token";
const USER_KEY = "acs_user_profile";

function getStorage(): Storage | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage ?? null;
  } catch {
    return null;
  }
}

export function getAccessToken(): string | null {
  return getStorage()?.getItem(TOKEN_KEY) ?? null;
}

export function getStoredUser(): UserPublicDTO | null {
  const raw = getStorage()?.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserPublicDTO;
  } catch {
    return null;
  }
}

export function setAuthSession(token: string, user: UserPublicDTO): void {
  const storage = getStorage();
  if (!storage) return;
  storage.setItem(TOKEN_KEY, token);
  storage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  const storage = getStorage();
  if (!storage) return;
  storage.removeItem(TOKEN_KEY);
  storage.removeItem(USER_KEY);
}
