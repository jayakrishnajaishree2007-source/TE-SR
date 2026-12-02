/** @type {import('tailwindcss').Config} */
// TE-SR design system. Shared tokens live in src/styles/tokens.css and are
// mapped here so every page draws from one palette, type scale and radius set.
const brand = {
  50: '#eef4ff', 100: '#dbe7ff', 200: '#bfd3ff', 300: '#93b4ff', 400: '#6b93fb',
  500: '#4f76f0', 600: '#3d5bd9', 700: '#3348b0', 800: '#2c3d8a', 900: '#27356d', 950: '#18203f',
};

export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      fontSize: {
        '2xs': ['11px', { lineHeight: '16px' }],
      },
      fontWeight: {
        // Calmer weights: the old UI shouted with 800/900 everywhere.
        bold: '600',
        extrabold: '700',
        black: '700',
      },
      colors: {
        brand,
        // indigo/violet were used as the "accent" in dozens of places with
        // slightly different hues. Point them all at one brand scale.
        indigo: brand,
        violet: brand,
        canvas: 'var(--canvas)',
        surface: { DEFAULT: 'var(--surface)', 2: 'var(--surface-2)', 3: 'var(--surface-3)' },
        line: { DEFAULT: 'var(--line)', strong: 'var(--line-strong)' },
        noc: {
          bg: 'var(--canvas)',
          card: 'var(--surface)',
          border: 'var(--line)',
          accent: '#38bdf8',
          danger: '#f43f5e',
          warning: '#fbbf24',
          success: '#34d399',
          purple: '#a855f7',
        },
      },
      borderRadius: {
        card: '12px',
      },
      boxShadow: {
        card: '0 1px 0 rgba(255,255,255,0.03) inset, 0 1px 2px rgba(0,0,0,0.3)',
        pop: '0 12px 32px -8px rgba(0,0,0,0.6)',
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow-pulse': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        float: 'none',
      },
    },
  },
  plugins: [],
};
