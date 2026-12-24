export default {
  content: [
    "./index.html",
    "./src/**/*.{js,jsx}",
  ],
  theme: {
    extend: {
      colors: {
        'light-bg': '#f4f5f7',
        'card-bg': '#ffffff',
        'border-color': '#e2e8f0',
        'text-primary': '#1e293b',
        'text-secondary': '#64748b',
        'accent-orange': '#f97316',
        'accent-red': '#dc2626',
        'accent-green': '#16a34a',
        'accent-blue': '#2563eb',
      },
      spacing: {
        'sidebar': '240px',
      }
    },
  },
  plugins: [],
}