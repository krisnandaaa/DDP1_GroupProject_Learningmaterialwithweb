/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: [
    "./templates/**/*.html",
    "./accounts/**/*.py",
    "./courses/**/*.py",
    "./grade_tracker/**/*.py",
    "./question_bank/**/*.py",
    "./practice/**/*.py",
    "./competitions/**/*.py",
    "./dashboard/**/*.py",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          '"Segoe UI"',
          "Roboto",
          "sans-serif",
        ],
        mono: [
          '"JetBrains Mono"',
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "monospace",
        ],
      },
      colors: {
        navy: {
          950: "#111A2E",
          900: "#17233D",
          800: "#1E2C4A",
          700: "#27385C",
        },
        brand: {
          50: "#EAF0FF",
          100: "#D5E1FF",
          400: "#6B8BFF",
          500: "#4A6DF0",
          600: "#3054DE",
          700: "#2442BA",
          800: "#1C3494",
        },
        stepora: {
          green: "#1BAC85",
          greenSoft: "#E5F6F0",
          purple: "#7967DD",
          purpleSoft: "#F1ECFF",
          pink: "#D15C86",
          pinkSoft: "#FDEEF5",
          orange: "#FF9A02",
          orangeSoft: "#FFF6E5",
          surfaceSoft: "#F8F9FD",
          surfaceBlue: "#EEF2FB",
          surfaceLavender: "#F3F6FF",
        },
      },
    },
  },
  plugins: [],
};
