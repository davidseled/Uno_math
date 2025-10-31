// tailwind.config.js
/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/js/**/*.js",
    // Optionnel : si tu as des classes dynamiques en Python
    // "./**/*.py"
  ],
  theme: {
    extend: {
      // === POLICES ===
      fontFamily: {
        fredoka: ['"Fredoka One"', 'cursive'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },

      // === COULEURS UNO ===
      colors: {
        'uno-red': '#E53E3E',
        'uno-yellow': '#ECC94B',
        'uno-green': '#48BB78',
        'uno-blue': '#4299E1',
        'uno-black': '#1A202C',
        'uno-white': '#FFFFFF',
      },

      // === TAILLES DE CARTES (responsive) ===
      spacing: {
        'card-sm': '6rem',   // w-24 h-36
        'card-md': '7rem',   // w-28 h-40
        'card-lg': '8rem',   // w-32 h-48
        'card-xl': '9rem',   // w-36 h-52
      },

      // === ANIMATIONS ===
      animation: {
        pop: 'pop 0.4s ease-out',
        uno: 'uno 1s infinite',
        pulse: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        glow: 'glow 1.5s ease-in-out infinite alternate',
      },
      keyframes: {
        pop: {
          '0%': { transform: 'scale(0.5)', opacity: '0' },
          '100%': { transform: 'scale(1)', opacity: '1' },
        },
        uno: {
          '0%, 100%': { backgroundColor: '#ff4500' },
          '50%': { backgroundColor: '#ff8c00' },
        },
        pulse: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.7' },
        },
        glow: {
          'from': { boxShadow: '0 0 10px #00ff00' },
          'to': { boxShadow: '0 0 20px #00ff00, 0 0 30px #00ff00' },
        },
      },

      // === OMBRES PERSONNALISÉES ===
      boxShadow: {
        'card': '0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)',
        'card-hover': '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
        'glow-green': '0 0 20px rgba(34, 197, 94, 0.5)',
      },

      // === TRANSITIONS ===
      transitionDuration: {
        '300': '300ms',
      },
    },
  },
  plugins: [
    // Ajoute des plugins si besoin
    // require('@tailwindcss/forms'),
    // require('@tailwindcss/typography'),
  ],
  // Mode JIT pour performances maximales
  mode: 'jit',
};