/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Semantic roles — prefer these over raw palette names. Hex values keep
        // Tailwind opacity modifiers (bg-accent/10) working everywhere.
        background: '#f7f6f2',
        surface: '#ffffff',
        ink: '#151515',
        border: '#e2e8f0',
        muted: '#64748b',
        accent: {
          DEFAULT: '#37003c',
          ink: '#2a002f',
          soft: '#f4ecf5',
        },
        glow: '#00e07a',
        success: { DEFAULT: '#15803d', soft: '#dcfce7' },
        danger: { DEFAULT: '#b42318', soft: '#fee4e2' },
        warning: { DEFAULT: '#b54708', soft: '#fffaeb' },
        info: { DEFAULT: '#175cd3', soft: '#eff8ff' },
        neutral: { DEFAULT: '#475569', soft: '#f1f5f9' },
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'Inter', 'system-ui', 'sans-serif'],
        body: ['Inter', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['"SF Mono"', 'ui-monospace', 'Consolas', 'Menlo', 'monospace'],
      },
      fontSize: {
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      borderRadius: {
        xl: '0.875rem',
        lg: '0.625rem',
        md: '0.5rem',
        sm: '0.375rem',
      },
      boxShadow: {
        card: '0 1px 2px rgba(21, 21, 21, 0.04), 0 1px 3px rgba(21, 21, 21, 0.06)',
        'card-hover': '0 4px 12px rgba(21, 21, 21, 0.08)',
      },
    },
  },
  plugins: [],
}
