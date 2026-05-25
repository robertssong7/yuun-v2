import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Yuun — skin self-tracking",
  description:
    "Yuun (윤) — six-metric skin self-tracking with capture-quality and " +
    "per-metric confidence. Personal pilot. Wellness/self-tracking only — " +
    "not a diagnostic device."
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans">
        {children}
        {/* Global disclaimer — single source of truth for the not-this posture. */}
        <div className="fixed bottom-0 inset-x-0 z-50 pointer-events-none px-4 pb-2 text-center text-[10px] text-ink-faint">
          Wellness and self-tracking tool. Not a diagnostic device.
        </div>
      </body>
    </html>
  );
}
