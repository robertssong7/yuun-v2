"use client";

import clsx from "clsx";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { api, getToken, type ScanResult } from "@/lib/api";

type Phase = "preview" | "flash" | "uploading" | "result-rejected" | "result-ok";

export default function ScanPage() {
  const router = useRouter();

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const wakeLockRef = useRef<WakeLockSentinel | null>(null);

  const [phase, setPhase] = useState<Phase>("preview");
  const [countdown, setCountdown] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScanResult | null>(null);

  // ─── Token gate ──────────────────────────────────────────────────────────
  useEffect(() => {
    if (!getToken()) router.replace("/");
  }, [router]);

  // ─── Camera ──────────────────────────────────────────────────────────────
  const startCamera = useCallback(async () => {
    setError(null);
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("This browser doesn't expose a camera.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: "user",
          width: { ideal: 1280 },
          height: { ideal: 720 }
        },
        audio: false
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
    } catch (e) {
      setError("Camera permission denied or no camera found.");
    }
  }, []);

  useEffect(() => {
    void startCamera();
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
      wakeLockRef.current?.release().catch(() => {});
      wakeLockRef.current = null;
    };
  }, [startCamera]);

  // ─── White-flash capture ─────────────────────────────────────────────────
  async function captureNow() {
    setPhase("flash");
    setError(null);
    setResult(null);

    // Request a Screen Wake Lock — keeps the display from dimming so the
    // white flash actually lands on the face at full brightness. Not all
    // browsers expose this, so degrade gracefully.
    try {
      const wl = (navigator as Navigator & {
        wakeLock?: { request: (type: "screen") => Promise<WakeLockSentinel> };
      }).wakeLock;
      if (wl) wakeLockRef.current = await wl.request("screen");
    } catch { /* ignore */ }

    // 3-second countdown while the screen is white.
    for (let n = 3; n > 0; n--) {
      setCountdown(n);
      await new Promise((r) => setTimeout(r, 1000));
    }
    setCountdown(0);

    // Capture the current video frame into a canvas.
    const video = videoRef.current!;
    const canvas = canvasRef.current ?? document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d")!.drawImage(video, 0, 0, canvas.width, canvas.height);
    const blob: Blob = await new Promise((resolve) =>
      canvas.toBlob((b) => resolve(b!), "image/png", 0.92)
    );

    wakeLockRef.current?.release().catch(() => {});
    wakeLockRef.current = null;

    // Upload.
    setPhase("uploading");
    try {
      const res = await api.scan(blob);
      setResult(res);
      setPhase(res.rejected ? "result-rejected" : "result-ok");
    } catch (e) {
      setError(String(e));
      setPhase("preview");
    }
  }

  function retake() {
    setResult(null);
    setError(null);
    setPhase("preview");
  }

  // ─── Render ──────────────────────────────────────────────────────────────
  const isFlash = phase === "flash";

  return (
    <main
      className={clsx(
        "min-h-screen transition-colors duration-300",
        isFlash ? "bg-white text-bg" : "bg-bg text-ink"
      )}
    >
      <header
        className={clsx(
          "px-6 pt-6 flex items-center justify-between transition-opacity",
          isFlash && "opacity-30"
        )}
      >
        <button
          onClick={() => router.push("/dashboard")}
          className="text-ink-dim hover:text-ink text-sm"
        >
          ← back
        </button>
        <div className="font-display text-lg">윤 capture</div>
        <span />
      </header>

      <section className="flex flex-col items-center justify-center px-6 py-8">
        {/* Camera viewfinder — stays visible in both phases. */}
        <div
          className={clsx(
            "relative rounded-3xl overflow-hidden ring-1 transition-all",
            isFlash
              ? "ring-bg w-72 h-96"     // small, centered on the white field
              : "ring-bg-soft w-full max-w-lg aspect-[3/4]"
          )}
        >
          <video
            ref={videoRef}
            playsInline
            muted
            className="absolute inset-0 w-full h-full object-cover scale-x-[-1]"
          />
          {phase === "flash" && countdown > 0 && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/35">
              <span className="numeral text-white text-[8rem] leading-none drop-shadow">
                {countdown}
              </span>
            </div>
          )}
        </div>

        {/* Helper / one-line capture tip — only visible during the white state. */}
        {isFlash && (
          <p className="mt-6 text-bg text-sm font-medium">
            Face a window or light source, hold still.
          </p>
        )}

        {/* Controls / status — hidden during the flash so the screen stays bright. */}
        {!isFlash && (
          <div className="mt-8 w-full max-w-lg space-y-4">
            {phase === "preview" && (
              <>
                <p className="text-ink-dim text-sm text-center">
                  Centre your face. When you tap capture, the whole screen will turn
                  bright white for three seconds — that's your light source.
                </p>
                <button
                  onClick={() => void captureNow()}
                  className="w-full rounded-2xl py-4 bg-accent text-bg font-semibold text-lg"
                >
                  Capture
                </button>
              </>
            )}

            {phase === "uploading" && (
              <div className="text-center text-ink-dim">scoring capture…</div>
            )}

            {phase === "result-rejected" && result && (
              <RejectedCard quality={result.quality} onRetake={retake} />
            )}

            {phase === "result-ok" && result && (
              <AcceptedCard
                result={result}
                onView={() => router.push(`/sessions/${result.session_id}`)}
              />
            )}

            {error && <p className="text-bad text-sm text-center">{error}</p>}
          </div>
        )}

        <canvas ref={canvasRef} className="hidden" />
      </section>
    </main>
  );
}

function RejectedCard({
  quality,
  onRetake
}: {
  quality: ScanResult["quality"];
  onRetake: () => void;
}) {
  return (
    <div className="bg-bg-elev rounded-2xl p-5 border border-bg-soft">
      <div className="flex items-baseline justify-between">
        <h3 className="text-lg font-display">Let's retake.</h3>
        <span className="numeral text-bad text-2xl">{quality.score}/100</span>
      </div>
      <p className="text-ink-dim text-sm mt-1">
        Capture quality wasn't high enough for a fair reading.
      </p>
      <ul className="mt-3 space-y-1.5 text-sm">
        {quality.reasons.map((r, i) => (
          <li key={i} className="flex gap-2 items-start">
            <span className="text-warn">•</span>
            <span>{r}</span>
          </li>
        ))}
      </ul>
      <button
        onClick={onRetake}
        className="mt-5 w-full rounded-xl py-3 bg-accent text-bg font-semibold"
      >
        Retake
      </button>
    </div>
  );
}

function AcceptedCard({
  result,
  onView
}: {
  result: ScanResult;
  onView: () => void;
}) {
  return (
    <div className="bg-bg-elev rounded-2xl p-5 border border-bg-soft">
      <div className="flex items-baseline justify-between">
        <h3 className="text-lg font-display">Scan saved.</h3>
        <span className="numeral text-accent text-2xl">
          {result.quality.score}/100
        </span>
      </div>
      <p className="text-ink-dim text-sm mt-1">
        Capture quality was strong enough to score. Six readings ready.
      </p>
      <button
        onClick={onView}
        className="mt-5 w-full rounded-xl py-3 bg-accent text-bg font-semibold"
      >
        View today's reading
      </button>
    </div>
  );
}
