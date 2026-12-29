export default defineNuxtConfig({
  compatibilityDate: '2026-12-29',
  // Everything sits behind a login, so the frontend is a static single-page app.
  ssr: false,
  css: ['~/assets/css/main.css'],
  app: {
    head: {
      title: 'Study Buddy',
      htmlAttrs: { lang: 'en' },
    },
  },
  nitro: {
    // Development only. In production, vercel.json sends /api to the backend.
    devProxy: {
      '/api': { target: 'http://127.0.0.1:8000/api', changeOrigin: true },
    },
  },
})
