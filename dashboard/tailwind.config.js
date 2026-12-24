/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // FPL design system palette
        fpl: {
          aubergine: '#37003c',
          green: '#00e07a',
          ink: '#151515',
          paper: '#f7f6f2',
          slate: '#1e293b',
          slateLight: '#f1f5f9',
        },
        // Semantic roles (Geist-style)
        background: 'var(--ds-background, #f7f6f2)',
        ink: 'var(--ds-ink, #151515)',
        border: 'var(--ds-border, #e2e8f0)',
        muted: 'var(--ds-muted, #64748b)',
        accent: 'var(--ds-accent, #37003c)',
      },
      fontFamily: {
        display: ['Space Grotesk', 'Inter', 'system-ui', 'sans-serif'],
        body: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['SF Mono', 'Consolas', 'Menlo', 'monospace'],
      },
      borderRadius: {
        lg: '0.5rem',
        md: '0.375rem',
        sm: '0.25rem',
      },
    },
  },
  plugins: [],
}
