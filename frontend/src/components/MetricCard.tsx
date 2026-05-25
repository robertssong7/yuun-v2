"use client";

import clsx from "clsx";
import Link from "next/link";

import MetricRing from "./MetricRing";
import type { Metric, MetricKey } from "@/lib/api";

const PRETTY: Record<MetricKey, string> = {
  fine_lines: "Fine lines & wrinkles",
  laxity: "Skin firmness",
  hyperpigmentation: "Dark spots",
  vascularity: "Visible vessels",
  symmetry: "Facial symmetry",
  hairline: "Hairline",
};

const EXPERIMENTAL: Set<MetricKey> = new Set(["hairline"]);

export default function MetricCard({ metric }: { metric: Metric }) {
  const muted = metric.confidence < 0.5;
  const isExperimental = EXPERIMENTAL.has(metric.key);
  const isCategorical = metric.category != null;

  return (
    <Link
      href={`/trend/${metric.key}`}
      className={clsx(
        "block bg-bg-elev rounded-2xl p-5 border transition",
        muted ? "border-bg-soft" : "border-bg-soft hover:border-ink-faint"
      )}
    >
      <div className="flex items-start justify-between">
        <div>
          <h3 className="text-base font-display tracking-tight">
            {PRETTY[metric.key]}
          </h3>
          <p className="text-[11px] uppercase tracking-widest text-ink-dim mt-0.5">
            {isExperimental && <span className="text-warn">experimental · </span>}
            {isCategorical && metric.category
              ? metric.category.replace("_", " ")
              : metric.percentile != null
                ? `${metric.percentile.toFixed(0)}th percentile`
                : "—"}
          </p>
        </div>
        <ConfidenceDot value={metric.confidence} />
      </div>

      <div className="mt-3 flex items-center justify-center">
        <MetricRing
          score={metric.score}
          confidence={metric.confidence}
          caption={isCategorical ? metric.category?.replace("_", " ") : "score"}
        />
      </div>

      <p className={clsx(
        "text-sm leading-snug mt-3 text-center",
        muted ? "text-ink-faint" : "text-ink-dim"
      )}>
        {metric.label}
      </p>

      {muted && (
        <p className="mt-2 text-[11px] text-warn text-center">
          low-confidence reading · try a brighter, more even setting
        </p>
      )}
    </Link>
  );
}

function ConfidenceDot({ value }: { value: number }) {
  const colour =
    value >= 0.75 ? "bg-score-good" :
    value >= 0.5  ? "bg-score-ok" :
    value >= 0.25 ? "bg-warn" :
                    "bg-bad";
  return (
    <div className="flex items-center gap-1.5 text-[11px] text-ink-dim">
      <span className={clsx("h-2 w-2 rounded-full", colour)} />
      conf {value.toFixed(2)}
    </div>
  );
}
