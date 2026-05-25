"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import MetricCard from "@/components/MetricCard";
import { api, getToken, type Metric, type PilotUser } from "@/lib/api";

type LatestSession = {
  session_id: string;
  captured_at: string;
  capture_quality_score: number;
  metrics: Metric[];
  recommendation_text: string | null;
};

const METRIC_ORDER: Metric["key"][] = [
  "fine_lines", "laxity", "hyperpigmentation",
  "vascularity", "symmetry", "hairline",
];

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<PilotUser | null>(null);
  const [latest, setLatest] = useState<LatestSession | null>(null);
  const [sessionCount, setSessionCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
      return;
    }
    (async () => {
      try {
        const { user } = await api.getMe();
        if (!user || !user.onboarding_complete) {
          router.replace("/onboarding");
          return;
        }
        setUser(user);
        const { sessions } = await api.listSessions();
        setSessionCount(sessions.length);
        // Find the most-recent accepted session.
        const accepted = sessions.find((s) => !s.capture_quality_rejected);
        if (accepted) {
          const detail = await api.getSession(accepted.id);
          setLatest({
            session_id: detail.session.id,
            captured_at: detail.session.captured_at,
            capture_quality_score: detail.session.capture_quality_score,
            metrics: detail.metrics,
            recommendation_text: detail.recommendation?.text ?? null,
          });
        }
      } catch (e) {
        setError(String(e));
      } finally {
        setLoading(false);
      }
    })();
  }, [router]);

  if (loading) {
    return <main className="min-h-screen flex items-center justify-center text-ink-dim">loading…</main>;
  }

  return (
    <main className="min-h-screen pb-24">
      <Header user={user} />

      <section className="px-6 max-w-5xl mx-auto">
        {latest ? (
          <>
            <HeadlineCard latest={latest} sessionCount={sessionCount} />
            <h2 className="mt-10 mb-4 text-xs uppercase tracking-widest text-ink-dim">
              Six tracked features · meaningful change over 90 days, not day-to-day
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {METRIC_ORDER.map((k) => {
                const m = latest.metrics.find((x) => x.key === k);
                if (!m) return null;
                return <MetricCard key={k} metric={m} />;
              })}
            </div>
            {latest.recommendation_text && (
              <div className="mt-10 bg-bg-elev rounded-2xl p-6 border border-bg-soft">
                <div className="text-xs uppercase tracking-widest text-ink-dim mb-2">
                  Today's note
                </div>
                <p className="text-ink leading-relaxed whitespace-pre-wrap">
                  {latest.recommendation_text}
                </p>
              </div>
            )}
          </>
        ) : (
          <EmptyState />
        )}
        {error && (
          <p className="text-bad text-sm mt-6 text-center">{error}</p>
        )}
      </section>

      <Footer />
    </main>
  );
}

function Header({ user }: { user: PilotUser | null }) {
  return (
    <header className="px-6 pt-6 pb-4 flex items-center justify-between max-w-5xl mx-auto">
      <div>
        <div className="text-ink-dim text-xs uppercase tracking-widest">
          {user?.display_name ? `hi, ${user.display_name}` : "윤 yuun"}
        </div>
        <h1 className="text-2xl font-display tracking-tight mt-1">Dashboard</h1>
      </div>
      <div className="flex gap-3">
        <Link
          href="/history"
          className="rounded-xl px-4 py-2 text-sm text-ink-dim hover:text-ink border border-bg-soft"
        >
          History
        </Link>
        <Link
          href="/scan"
          className="rounded-xl px-4 py-2 text-sm bg-accent text-bg font-semibold hover:bg-accent-deep"
        >
          New scan
        </Link>
      </div>
    </header>
  );
}

function HeadlineCard({ latest, sessionCount }: {
  latest: LatestSession; sessionCount: number;
}) {
  const composite = compositeScore(latest.metrics);
  const captureScore = latest.capture_quality_score;

  return (
    <div className="bg-bg-elev rounded-3xl p-7 border border-bg-soft mt-2">
      <div className="text-xs uppercase tracking-widest text-ink-dim">
        Most recent scan · {new Date(latest.captured_at + "Z").toLocaleDateString()}
      </div>
      <div className="mt-3 flex items-end gap-6 flex-wrap">
        <div>
          <div className="numeral text-7xl font-display tracking-tight">
            {composite}
          </div>
          <div className="text-ink-dim text-xs mt-1">composite reading</div>
        </div>
        <div className="space-y-1 text-sm">
          <div className="flex gap-2">
            <span className="text-ink-dim w-28">Capture quality</span>
            <span className="numeral">{captureScore}/100</span>
          </div>
          <div className="flex gap-2">
            <span className="text-ink-dim w-28">Sessions so far</span>
            <span className="numeral">{sessionCount}</span>
          </div>
        </div>
      </div>
      <p className="mt-4 text-ink-dim text-sm leading-relaxed">
        Yuun reads slow, stable features. Look at the 90-day trend rather than
        today's number — that's where the real signal lives. Low-confidence
        metrics are muted below.
      </p>
    </div>
  );
}

function compositeScore(metrics: Metric[]): number {
  const scored = metrics.filter((m) => m.score != null);
  if (scored.length === 0) return 0;
  // Confidence-weighted mean.
  const num = scored.reduce((acc, m) => acc + (m.score as number) * m.confidence, 0);
  const den = scored.reduce((acc, m) => acc + m.confidence, 0) || 1;
  return Math.round(num / den);
}

function EmptyState() {
  return (
    <div className="mt-12 bg-bg-elev rounded-3xl p-10 border border-bg-soft text-center">
      <div className="text-4xl numeral font-display mb-2">윤</div>
      <h2 className="text-xl font-display mb-2">Ready for your first scan.</h2>
      <p className="text-ink-dim text-sm mb-6">
        Yuun will set your baseline today and read trend movement over weeks
        and 90-day windows.
      </p>
      <Link
        href="/scan"
        className="inline-block rounded-xl px-6 py-3 bg-accent text-bg font-semibold"
      >
        Take baseline scan
      </Link>
    </div>
  );
}

function Footer() {
  // Global disclaimer lives in app/layout.tsx — no per-page disclaimer needed.
  return null;
}
