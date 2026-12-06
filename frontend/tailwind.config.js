/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#050816", 900: "#080d1f", 850: "#0b1228", 800: "#0f1733", 700: "#16204a", 600: "#1f2b5e", 500: "#2b3a78" },
        line: "#1d2850",
        indigo: { 400: "#818cf8", 500: "#6366f1", 600: "#4f46e5" },
        violet: { 400: "#a78bfa", 500: "#8b5cf6", 600: "#7c3aed" },
        ok: "#34d399", bad: "#fb7185", warn: "#fbbf24", mute: "#8a94bd",
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"], mono: ["JetBrains Mono", "ui-monospace", "Consolas", "monospace"] },
      boxShadow: { glow: "0 0 0 1px rgba(99,102,241,.35), 0 8px 40px -12px rgba(99,102,241,.45)" },
    },
  },
  plugins: [],
};
