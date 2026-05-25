"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { api, getToken } from "@/lib/api";

type Row = Awaited<ReturnType<typeof api.listSessions>>["sessions"][number];

export default function HistoryPage() {
  const router = useRouter();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
      return;
    }
    (async () => {
      try {
        const { sessions } = await api.listSessions();
        setRows(sessions);
      } catch (e) {
        setError(String(e));
      }
    })();
  }, [router]);

  return (
    <main className="min-h-screen pb-24">
      <header className="px-6 pt-6 pb-4 flex items-center justify-between max-w-3xl mx-auto">
        <Link href="/dashboard" className="text-ink-dim hover:text-ink text-sm">
          ← dashboard
        </Link>
        <h1 className="text-xl font-display">History</h1>
        <span />
      </header>

      <section className="px-6 max-w-3xl mx-auto">
        {rows === null ? (
          <p className="text-ink-dim">loading…</p>
        ) : rows.length === 0 ? (
          <p className="text-ink-dim">No sessions yet.</p>
        ) : (
          <ul className="space-y-2">
            {rows.map((s) => {
              const rejected = !!s.capture_quality_rejected;
              return (
                <li key={s.id}>
                  <Link
                    href={`/sessions/${s.id}`}
                    className="flex items-center justify-between bg-bg-elev hover:border-ink-faint border border-bg-soft rounded-2xl px-5 py-4"
                  >
                    <div>
                      <div className="text-sm">
                        {new Date(s.captured_at + "Z").toLocaleString()}
                      </div>
                      <div className="text-[11px] uppercase tracking-widest text-ink-dim mt-1">
                        {rejected ? "capture rejected" : `${s.metric_count} metrics scored`}
                      </div>
                    </div>
                    <div className="numeral text-2xl tabular-nums">
                      <span className={rejected ? "text-bad" : "text-ink"}>
                        {s.capture_quality_score}
                      </span>
                      <span className="text-ink-faint text-base">/100</span>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
        {error && <p className="text-bad text-sm mt-4">{error}</p>}
      </section>
    </main>
  );
}
