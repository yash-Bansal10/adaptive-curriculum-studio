"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getAccessToken } from "@/lib/auth-storage";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    const token = getAccessToken();
    router.replace(token ? "/onboarding" : "/login");
  }, [router]);

  return (
    <main className="min-h-screen flex items-center justify-center bg-canvas text-inkMuted text-sm">
      Loading studio session...
    </main>
  );
}
