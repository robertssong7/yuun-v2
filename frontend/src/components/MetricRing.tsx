"use client";

import clsx from "clsx";

type Props = {
  score: number | null;        // 0–100; null = no reading
  size?: number;               // px
  thickness?: number;          // px
  confidence?: number;         // 0–1 — mutes ring if < 0.5
  caption?: string;            // small label below score
};

function colourForScore(s: number): string {
  if (s >= 80) return "#43E5A4";   // accent green
  if (s >= 65) return "#A3D977";
  if (s >= 50) return "#F2B340";   // amber
  return "#E5564B";                // bad red
}

export default function MetricRing({
  score,
  size = 156,
  thickness = 10,
  confidence = 1,
  caption,
}: Props) {
  const muted = confidence < 0.5;
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  const pct = score === null ? 0 : Math.max(0, Math.min(100, score));
  const dash = circumference * (pct / 100);
  const ringColour = score === null ? "#4B5160" : colourForScore(pct);

  return (
    <div
      className={clsx("relative inline-flex items-center justify-center",
        muted && "opacity-55")}
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#1B1E26"
          strokeWidth={thickness}
          fill="none"
        />
        {score !== null && (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            stroke={ringColour}
            strokeWidth={thickness}
            strokeLinecap="round"
            strokeDasharray={`${dash} ${circumference}`}
            fill="none"
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="numeral text-4xl font-display text-ink leading-none">
          {score === null ? "—" : score}
        </div>
        {caption && (
          <div className="text-[10px] uppercase tracking-widest text-ink-dim mt-1">
            {caption}
          </div>
        )}
      </div>
    </div>
  );
}
