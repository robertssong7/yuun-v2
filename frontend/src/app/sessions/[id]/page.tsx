"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";

import MetricCard from "@/components/MetricCard";
import { api, getToken, type Metric, type MetricKey } from "@/lib/api";

const METRIC_ORDER: MetricKey[] = [
  "fine_lines", "laxity", "hyperpigmentation",
  "vascularity", "symmetry", "hairline",
];

export default function SessionDetail() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const [session, setSession] = useState<{
    captured_at: string;
    capture_quality_score: number;
    capture_quality_rejected: number;
    capture_quality_reasons: string[];
  } | null>(null);
  const [metrics, setMetrics] = useState<Metric[]>([]);
  const [recText, setRecText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) router.replace("/");
  }, [router]);

  useEffect(() => {
    if (!params?.id) return;
    (async () => {
      try {
        const detail = await api.getSession(params.id);
        setSession(detail.session);
        setMetrics(detail.metrics);
        setRecText(detail.recommendation?.text ?? null);
      } catch (e) {
        setError(String(e));
      }
    })();
  }, [params?.id]);

  if (error) return <main className="p-6 text-bad">{error}</main>;
  if (!session) return <main className="p-6 text-ink-dim">loading…</main>;

  const rejected = !!session.capture_quality_rejected;

  return (
    <main className="min-h-screen pb-24">
      <header className="px-6 pt-6 max-w-5xl mx-auto flex items-center justify-between">
        <Link href="/history" className="text-ink-dim hover:text-ink text-sm">
          ← history
        </Link>
        <h1 className="text-lg font-display">Scan detail</h1>
        <span />
      </header>

      <section className="px-6 max-w-5xl mx-auto mt-4">
        <div className="bg-bg-elev rounded-2xl p-6 border border-bg-soft">
          <div className="text-xs uppercase tracking-widest text-ink-dim">
            {new Date(session.captured_at + "Z").toLocaleString()}
          </div>
          <div className="mt-2 flex items-baseline gap-3">
            <span className="numeral text-5xl">{session.capture_quality_score}</span>
            <span className="text-ink-dim text-sm">/100 capture quality</span>
            {rejected && (
              <span className="ml-3 text-bad text-xs uppercase tracking-widest">
                rejected
              </span>
            )}
          </div>
          {rejected && session.capture_quality_reasons.length > 0 && (
            <ul className="mt-4 text-sm space-y-1.5">
              {session.capture_quality_reasons.map((r, i) => (
                <li key={i} className="flex gap-2">
                  <span className="text-warn">•</span><span>{r}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {!rejected && metrics.length > 0 && (
          <>
            <h2 className="mt-8 mb-4 text-xs uppercase tracking-widest text-ink-dim">
              Six tracked features for this scan
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {METRIC_ORDER.map((k) => {
                const m = metrics.find((x) => x.key === k);
                return m ? <MetricCard key={k} metric={m} /> : null;
              })}
            </div>
          </>
        )}

        {recText && (
          <div className="mt-8 bg-bg-elev rounded-2xl p-6 border border-bg-soft">
            <div className="text-xs uppercase tracking-widest text-ink-dim mb-2">
              Note for this scan
            </div>
            <p className="text-ink leading-relaxed whitespace-pre-wrap">{recText}</p>
          </div>
        )}
      </section>
    </main>
  );
}
