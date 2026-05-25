"use client";

import clsx from "clsx";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { api, getToken } from "@/lib/api";

type Step =
  | "welcome"
  | "name"
  | "fitzpatrick"
  | "age"
  | "gender"
  | "capture-tips"
  | "ready";

const STEPS: Step[] = [
  "welcome", "name", "fitzpatrick", "age", "gender", "capture-tips", "ready"
];

const FITZ_OPTIONS: { value: "I" | "II" | "III" | "IV" | "V" | "VI"; label: string; hint: string }[] = [
  { value: "I",   label: "I",   hint: "very fair — burns easily, never tans" },
  { value: "II",  label: "II",  hint: "fair — usually burns, tans minimally" },
  { value: "III", label: "III", hint: "medium — sometimes burns, tans gradually" },
  { value: "IV",  label: "IV",  hint: "olive — burns minimally, tans well" },
  { value: "V",   label: "V",   hint: "brown — rarely burns, tans darkly" },
  { value: "VI",  label: "VI",  hint: "deeply pigmented — never burns" }
];

const AGE_OPTIONS = ["18-25", "26-35", "36-45", "46-55", "56-65", "66+"] as const;
const GENDER_OPTIONS = ["female", "male", "nonbinary", "prefer not to say"] as const;

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState<Step>("welcome");
  const [name, setName] = useState("");
  const [fitz, setFitz] = useState<typeof FITZ_OPTIONS[number]["value"] | null>(null);
  const [age, setAge] = useState<typeof AGE_OPTIONS[number] | null>(null);
  const [gender, setGender] = useState<typeof GENDER_OPTIONS[number] | null>(null);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) router.replace("/");
  }, [router]);

  // If the user is already onboarded, jump to the dashboard.
  useEffect(() => {
    (async () => {
      try {
        const { user } = await api.getMe();
        if (user?.onboarding_complete) router.replace("/dashboard");
      } catch { /* token may be wrong — stay on /onboarding */ }
    })();
  }, [router]);

  function next() {
    const i = STEPS.indexOf(step);
    if (i < STEPS.length - 1) setStep(STEPS[i + 1]);
  }
  function prev() {
    const i = STEPS.indexOf(step);
    if (i > 0) setStep(STEPS[i - 1]);
  }

  async function finish() {
    setSaving(true);
    setErr(null);
    try {
      await api.saveMe({
        display_name: name || null,
        fitzpatrick_band: fitz,
        age_band: age,
        gender_presentation: gender,
        onboarding_complete: true
      });
      router.replace("/dashboard");
    } catch (e) {
      setErr(String(e));
      setSaving(false);
    }
  }

  const stepIdx = STEPS.indexOf(step);

  return (
    <main className="min-h-screen flex flex-col">
      <header className="px-6 pt-6 flex items-center justify-between text-ink-dim">
        <div className="font-display text-lg">윤 yuun</div>
        <div className="flex gap-1.5">
          {STEPS.map((s, i) => (
            <span key={s} className={clsx(
              "h-1 w-7 rounded-full",
              i <= stepIdx ? "bg-accent" : "bg-bg-soft"
            )} />
          ))}
        </div>
      </header>

      <section className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-xl">
          {step === "welcome" && (
            <div className="text-center space-y-6">
              <h1 className="text-4xl font-display tracking-tight">welcome.</h1>
              <p className="text-ink-dim leading-relaxed">
                Yuun is a personal skin self-tracking tool. Over weeks and months, it
                follows six visible features of your skin using your phone or laptop
                camera — fine lines, firmness, dark spots, visible vessels, symmetry,
                and hairline. It's wellness, not diagnosis.
              </p>
              <p className="text-ink-faint text-sm leading-relaxed">
                A few short questions first, then we'll take your first scan.
              </p>
              <button onClick={next} className="rounded-xl px-8 py-3 bg-accent text-bg font-semibold">
                Begin
              </button>
            </div>
          )}

          {step === "name" && (
            <Card title="What should we call you?">
              <input
                autoFocus
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="first name or nickname"
                className="w-full bg-bg-soft rounded-xl px-4 py-3 text-lg outline-none focus:ring-2 focus:ring-accent"
              />
              <Nav onBack={prev} onNext={next} nextDisabled={!name.trim()} />
            </Card>
          )}

          {step === "fitzpatrick" && (
            <Card title="Pick the closest match for your skin." subtitle="This calibrates your readings against people with similar baseline skin.">
              <div className="grid grid-cols-2 gap-3">
                {FITZ_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    onClick={() => setFitz(opt.value)}
                    className={clsx(
                      "rounded-xl px-4 py-3 text-left border transition",
                      fitz === opt.value
                        ? "border-accent bg-accent/10"
                        : "border-bg-soft hover:border-ink-faint"
                    )}
                  >
                    <div className="text-2xl font-display numeral">{opt.label}</div>
                    <div className="text-xs text-ink-dim mt-1 leading-snug">{opt.hint}</div>
                  </button>
                ))}
              </div>
              <Nav onBack={prev} onNext={next} nextDisabled={!fitz} />
            </Card>
          )}

          {step === "age" && (
            <Card title="Age band">
              <div className="grid grid-cols-3 gap-3">
                {AGE_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    onClick={() => setAge(opt)}
                    className={clsx(
                      "rounded-xl py-4 numeral text-xl border transition",
                      age === opt
                        ? "border-accent bg-accent/10"
                        : "border-bg-soft hover:border-ink-faint"
                    )}
                  >
                    {opt}
                  </button>
                ))}
              </div>
              <Nav onBack={prev} onNext={next} nextDisabled={!age} />
            </Card>
          )}

          {step === "gender" && (
            <Card title="How do you present?">
              <div className="space-y-2">
                {GENDER_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    onClick={() => setGender(opt)}
                    className={clsx(
                      "w-full rounded-xl py-3 text-left px-4 border transition",
                      gender === opt
                        ? "border-accent bg-accent/10"
                        : "border-bg-soft hover:border-ink-faint"
                    )}
                  >
                    {opt}
                  </button>
                ))}
              </div>
              <Nav onBack={prev} onNext={next} nextDisabled={!gender} />
            </Card>
          )}

          {step === "capture-tips" && (
            <Card title="A few capture tips." subtitle="Yuun reads slow, stable features — consistency matters more than perfection.">
              <ul className="space-y-3 text-ink-dim text-sm">
                <li>• Capture at roughly the same time of day.</li>
                <li>• Face a window or a bright screen — even light on both sides of your face.</li>
                <li>• Hold the camera at eye level; keep a neutral expression.</li>
                <li>• Yuun flashes the whole screen bright white during capture for three seconds — that's the light source.</li>
                <li>• If a capture comes back too dark, blurry, or off-centre, Yuun will say why and let you retake.</li>
              </ul>
              <Nav onBack={prev} onNext={next} />
            </Card>
          )}

          {step === "ready" && (
            <Card title="You're set." subtitle="Save your profile and head to the dashboard.">
              <div className="space-y-2 text-ink-dim text-sm">
                <Row k="Name" v={name || "—"} />
                <Row k="Skin type (Fitzpatrick)" v={fitz ?? "—"} />
                <Row k="Age band" v={age ?? "—"} />
                <Row k="Presents as" v={gender ?? "—"} />
              </div>
              {err && <p className="text-bad text-sm mt-3">{err}</p>}
              <Nav onBack={prev} onNext={finish} nextLabel={saving ? "saving…" : "Save & continue"} nextDisabled={saving} />
            </Card>
          )}
        </div>
      </section>

      <footer className="px-6 pb-6 text-center text-ink-faint text-[11px]">
        Wellness and self-tracking tool. Not a diagnostic device.
      </footer>
    </main>
  );
}

function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-6">
      <header>
        <h2 className="text-2xl font-display tracking-tight">{title}</h2>
        {subtitle && <p className="text-ink-dim text-sm mt-1">{subtitle}</p>}
      </header>
      <div className="bg-bg-elev rounded-2xl p-6 border border-bg-soft">
        {children}
      </div>
    </div>
  );
}

function Nav({ onBack, onNext, nextLabel = "Continue", nextDisabled }: {
  onBack: () => void; onNext: () => void; nextLabel?: string; nextDisabled?: boolean;
}) {
  return (
    <div className="mt-6 flex items-center justify-between">
      <button onClick={onBack} className="text-ink-dim hover:text-ink text-sm">Back</button>
      <button
        onClick={onNext}
        disabled={nextDisabled}
        className={clsx(
          "rounded-xl px-6 py-2.5 font-semibold transition",
          nextDisabled
            ? "bg-bg-soft text-ink-faint cursor-not-allowed"
            : "bg-accent text-bg hover:bg-accent-deep"
        )}
      >
        {nextLabel}
      </button>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex items-center justify-between border-b border-bg-soft py-2">
      <span>{k}</span>
      <span className="text-ink">{v}</span>
    </div>
  );
}
