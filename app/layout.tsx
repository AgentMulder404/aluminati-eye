import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Aluminati Eye — GPU Intelligence Oracle",
  description:
    "Live web intelligence for GPU cost optimization, powered by Bright Data MCP",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-neutral-950 text-white min-h-screen antialiased">
        <header className="border-b border-neutral-800 px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-lg font-bold tracking-tight">
              Aluminati Eye
            </span>
            <span className="text-[10px] bg-emerald-900/50 text-emerald-400 px-2 py-0.5 rounded font-mono">
              powered by Bright Data MCP
            </span>
          </div>
          <span className="text-xs text-neutral-600 font-mono">
            GPU Intelligence Oracle
          </span>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
