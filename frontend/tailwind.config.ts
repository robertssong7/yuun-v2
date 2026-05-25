import type { Config } from "tailwindcss";

// Whoop-inspired dark palette with a single accent green and warning amber.
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: { DEFAULT: "#0A0B0F", elev: "#13151B", soft: "#1B1E26" },
        ink: { DEFAULT: "#F2F4F7", dim: "#9AA0A6", faint: "#4B5160" },
        accent: { DEFAULT: "#43E5A4", deep: "#1AB37A" },
        warn: { DEFAULT: "#F2B340", deep: "#A87A1F" },
        bad: "#E5564B",
        score: {
          low: "#E5564B",
          mid: "#F2B340",
          ok: "#A3D977",
          good: "#43E5A4"
        }
      },
      fontFamily: {
        display: ["var(--font-display)", "ui-sans-serif", "system-ui"],
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"]
      },
      borderRadius: { xl: "1rem", "2xl": "1.25rem", "3xl": "1.5rem" }
    }
  },
  plugins: []
};

export default config;
