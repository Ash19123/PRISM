/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#07101f", 900: "#0a1628", 850: "#0e1c36", 800: "#12233f", 700: "#1a3052", 600: "#234066", 500: "#2f5080" },
        line: "#1b2f52",
        indigo: { 200: "#bde4fc", 300: "#7cc8fb", 400: "#4db7f8", 500: "#2da8f5", 600: "#1587d8" },
        violet: { 200: "#bae6fd", 300: "#7dd3fc", 400: "#38bdf8", 500: "#0ea5e9", 600: "#0284c7" },
        ok: "#34d399", bad: "#fb7185", warn: "#fbbf24", mute: "#8fa3c4",
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"], mono: ["JetBrains Mono", "ui-monospace", "Consolas", "monospace"] },
      boxShadow: { glow: "0 0 0 1px rgba(45,168,245,.35), 0 8px 40px -12px rgba(45,168,245,.45)" },
    },
  },
  plugins: [],
};
