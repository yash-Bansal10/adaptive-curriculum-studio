import type { Metadata } from "next";
import { CorbelThemeProvider } from "@/components/ui/corbel-theme";
import "./globals.css";

export const metadata: Metadata = {
  title: "Adaptive Curriculum Studio",
  description:
    "Multi-agent LangGraph adaptive curriculum & assignment workbench with live telemetry",
  other: {
    "darkreader-lock": "",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body suppressHydrationWarning className="font-sans antialiased">
        <CorbelThemeProvider>{children}</CorbelThemeProvider>
      </body>
    </html>
  );
}
