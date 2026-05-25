"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";

import { api, getToken, type MetricKey } from "@/lib/api";

const PRETTY: Record<MetricKey, string> = {
  fine_lines: "Fine lines & wrinkles",
  laxity: "Skin firmness",
  hyperpigmentation: "Dark spots",
  vascularity: "Visible vessels",
  symmetry: "Facial symmetry",
  hairline: "Hairline",
};

type Point = {
  captured_at: string;
  capture_quality_score: number;
  score: number | null;
  category: string | null;
  percentile: number | null;
  confidence: number;
  label: string;
};

export default function TrendPage() {
  const router = useRouter();
  const params = useParams<{ metric: MetricKey }>();
  const [points, setPoints] = useState<Point[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) router.replace("/");
  }, [router]);

  useEffect(() => {
    if (!params?.metric) return;
    (async () => {
      try {
        const { points } = await api.trend(params.metric);
        setPoints(points);
      } catch (e) {
        setError(String(e));
      }
    })();
  }, [params?.metric]);

  const metricKey = params?.metric;
  const pretty = metricKey ? PRETTY[metricKey] : "Trend";

  return (
    <main className="min-h-screen pb-24">
      <header className="px-6 pt-6 max-w-3xl mx-auto flex items-center justify-between">
        <Link href="/dashboard" className="text-ink-dim hover:text-ink text-sm">
          ← dashboard
        </Link>
        <h1 className="text-lg font-display">{pretty}</h1>
        <span />
      </header>

      <section className="px-6 max-w-3xl mx-auto mt-4">
        <p className="text-ink-dim text-sm leading-relaxed">
          90-day framing — track movement over weeks, not days. Faded points are
          low-confidence readings; consider them noise, not change.
        </p>

        {error && <p className="text-bad mt-4">{error}</p>}

        {points === null ? (
          <p className="text-ink-dim mt-8">loading…</p>
        ) : points.length === 0 ? (
          <p className="text-ink-dim mt-8">No readings yet for this feature.</p>
        ) : (
          <>
            <TrendChart points={points} />
            <table className="mt-6 w-full text-sm">
              <thead className="text-ink-faint text-[11px] uppercase tracking-widest">
                <tr><th className="text-left py-2">When</th><th className="text-right">Score</th><th className="text-right">Conf</th><th className="text-left pl-4">Note</th></tr>
              </thead>
              <tbody>
                {points.slice().reverse().map((p, i) => (
                  <tr key={i} className={p.confidence < 0.5 ? "opacity-50" : ""}>
                    <td className="py-2 text-ink-dim">{new Date(p.captured_at + "Z").toLocaleDateString()}</td>
                    <td className="text-right numeral">{p.score ?? "—"}</td>
                    <td className="text-right numeral">{p.confidence.toFixed(2)}</td>
                    <td className="pl-4 text-ink-dim truncate max-w-[260px]">{p.label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>
    </main>
  );
}

function TrendChart({ points }: { points: Point[] }) {
  const W = 640, H = 200, padL = 36, padR = 12, padT = 18, padB = 28;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const xs = points.map((_, i) => padL + (points.length === 1 ? plotW / 2 : (i * plotW) / (points.length - 1)));
  const ys = points.map((p) => {
    const score = p.score ?? 50;
    return padT + plotH - (Math.max(0, Math.min(100, score)) / 100) * plotH;
  });
  const path = points.map((_, i) => `${i === 0 ? "M" : "L"} ${xs[i].toFixed(1)} ${ys[i].toFixed(1)}`).join(" ");

  return (
    <div className="mt-6 bg-bg-elev rounded-2xl p-4 border border-bg-soft overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" className="block">
        {/* gridlines */}
        {[0, 25, 50, 75, 100].map((v) => {
          const y = padT + plotH - (v / 100) * plotH;
          return (
            <g key={v}>
              <line x1={padL} x2={W - padR} y1={y} y2={y} stroke="#1B1E26" />
              <text x={padL - 6} y={y + 3} fontSize="10" fill="#4B5160" textAnchor="end">{v}</text>
            </g>
          );
        })}
        {/* line — drawn dim */}
        {points.length > 1 && (
          <path d={path} fill="none" stroke="#4B5160" strokeWidth="1.5" />
        )}
        {/* points — full opacity for high-confidence, faded for low */}
        {points.map((p, i) => {
          const conf = p.confidence;
          const isLow = conf < 0.5;
          const colour =
            p.score == null ? "#4B5160" :
            p.score >= 80 ? "#43E5A4" :
            p.score >= 65 ? "#A3D977" :
            p.score >= 50 ? "#F2B340" : "#E5564B";
          return (
            <g key={i} opacity={isLow ? 0.32 : 1}>
              <circle cx={xs[i]} cy={ys[i]} r={5} fill={colour} stroke="#0A0B0F" strokeWidth="2" />
              {isLow && (
                <circle cx={xs[i]} cy={ys[i]} r={8.5} fill="none" stroke={colour} strokeWidth="1" strokeDasharray="2 2" />
              )}
            </g>
          );
        })}
      </svg>
      <div className="flex items-center gap-3 mt-2 text-[11px] text-ink-faint">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-score-good" /> high-confidence
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-score-good opacity-30" /> low-confidence (faded)
        </span>
      </div>
    </div>
  );
}
