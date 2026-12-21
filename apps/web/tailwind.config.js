/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        /* ── Industrial blueprint palette (SiliconBox shell / landing / projects) ── */
        sidebar: "hsl(var(--sidebar))",
        paper: "hsl(var(--paper))",
        ink: "hsl(var(--ink))",
        canvas: "hsl(var(--canvas))",
        warning: {
          DEFAULT: "hsl(var(--warning))",
          foreground: "hsl(var(--warning-foreground))",
          soft: "hsl(var(--warning-soft))",
        },
        brand: {
          DEFAULT: "hsl(var(--brand))",
          foreground: "hsl(var(--brand-foreground))",
          soft: "hsl(var(--brand-soft))",
          ink: "hsl(var(--brand-ink))",
        },
        /* Legacy status palettes are re-pointed at the blueprint system so
           older feature tabs (emerald = positive, amber = attention) keep their
           meaning without introducing green or warm beige into the product. */
        emerald: {
          50: "#EEF3FE",
          100: "#DDE7FD",
          200: "#C4D5FB",
          300: "#9CB9F5",
          400: "#6C93EC",
          500: "#3E70E4",
          600: "#2255DF",
          700: "#1D46B8",
          800: "#1B3C94",
          900: "#1B3575",
          950: "#12224A",
        },
        amber: {
          50: "#FDF3EA",
          100: "#FBE5D2",
          200: "#F6C9A4",
          300: "#EEA26E",
          400: "#E07B3A",
          500: "#C95F1C",
          600: "#A5460D",
          700: "#84370B",
          800: "#6A2D0C",
          900: "#57270F",
          950: "#2F1206",
        },
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          '"Segoe UI"',
          '"Helvetica Neue"',
          '"PingFang SC"',
          '"Hiragino Sans GB"',
          '"Microsoft YaHei"',
          '"Noto Sans SC"',
          "sans-serif",
        ],
        /* The blueprint design is a single sans-serif voice. Any legacy
           `font-serif` utility resolves to the same Chinese system sans stack. */
        serif: [
          "-apple-system",
          "BlinkMacSystemFont",
          '"Segoe UI"',
          '"Helvetica Neue"',
          '"PingFang SC"',
          '"Hiragino Sans GB"',
          '"Microsoft YaHei"',
          '"Noto Sans SC"',
          "sans-serif",
        ],
        mono: [
          '"SF Mono"',
          '"JetBrains Mono"',
          '"Fira Code"',
          "ui-monospace",
          "Menlo",
          "Consolas",
          "monospace",
        ],
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      boxShadow: {
        instrument:
          "0 1px 2px hsl(215 57% 15% / 0.04), 0 22px 44px -30px hsl(214 68% 15% / 0.38)",
        sheet:
          "0 1px 0 hsl(var(--foreground) / 0.03), 0 10px 26px -20px hsl(214 68% 15% / 0.28)",
        blueprint: "0 18px 40px -26px hsl(214 68% 15% / 0.55)",
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
        rise: {
          from: { opacity: "0", transform: "translateY(10px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "pulse-soft": {
          "0%, 100%": { opacity: "0.35" },
          "50%": { opacity: "0.9" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
        rise: "rise 0.5s cubic-bezier(0.22, 0.61, 0.36, 1) both",
        "pulse-soft": "pulse-soft 2.8s ease-in-out infinite",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};
