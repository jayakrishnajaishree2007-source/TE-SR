/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        noc: {
          bg: '#090d16',
          card: 'rgba(15, 23, 42, 0.75)',
          border: 'rgba(51, 65, 85, 0.6)',
          accent: '#38bdf8',
          danger: '#f43f5e',
          warning: '#fbbf24',
          success: '#34d399',
          purple: '#a855f7'
        }
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow-pulse': 'glowPulse 2s ease-in-out infinite alternate',
        'float': 'float 4s ease-in-out infinite'
      },
      keyframes: {
        glowPulse: {
          '0%': { filter: 'drop-shadow(0 0 5px rgba(56, 189, 248, 0.4))' },
          '100%': { filter: 'drop-shadow(0 0 20px rgba(56, 189, 248, 0.9))' }
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-6px)' }
        }
      }
    },
  },
  plugins: [],
}
