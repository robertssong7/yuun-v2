"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { getToken, setToken } from "@/lib/api";
import { BUILD_TIME_TOKEN } from "@/lib/config";

export default function Gate() {
  const router = useRouter();
  const [value, setValue] = useState("");
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    // If we already have a token (saved in localStorage or baked at build),
    // skip the gate.
    if (getToken()) {
      router.replace("/onboarding");
    }
  }, [router]);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!value.trim()) {
      setErr("Paste your pilot access token to continue.");
      return;
    }
    setToken(value);
    router.replace("/onboarding");
  }

  return (
    <main className="min-h-screen flex items-center justify-center px-6">
      <div className="w-full max-w-md">
        <div className="text-center mb-10">
          <div className="text-5xl font-display tracking-tight mb-3 numeral">
            윤 <span className="text-ink-dim">/ yuun</span>
          </div>
          <p className="text-ink-dim text-sm">
            Personal skin self-tracking pilot — token-gated.
          </p>
        </div>

        <form onSubmit={submit} className="bg-bg-elev rounded-2xl p-6 border border-bg-soft">
          <label className="block text-xs uppercase tracking-widest text-ink-dim mb-2">
            Pilot access token
          </label>
          <input
            autoFocus
            type="password"
            value={value}
            onChange={(e) => { setValue(e.target.value); setErr(null); }}
            className="w-full bg-bg-soft rounded-xl px-4 py-3 text-ink placeholder:text-ink-faint outline-none focus:ring-2 focus:ring-accent"
            placeholder="paste token…"
          />
          {err && <p className="text-bad text-sm mt-2">{err}</p>}
          <button
            type="submit"
            className="mt-5 w-full rounded-xl py-3 bg-accent text-bg font-semibold hover:bg-accent-deep transition"
          >
            Enter
          </button>
          {BUILD_TIME_TOKEN && (
            <p className="text-ink-faint text-[11px] mt-3 text-center">
              A build-time token is also accepted automatically.
            </p>
          )}
        </form>

        <p className="text-center text-ink-faint text-[11px] mt-6 leading-relaxed">
          Wellness and self-tracking tool. Not a diagnostic device. Tracks visible
          skin features over time using established computer-vision methods.
        </p>
      </div>
    </main>
  );
}
