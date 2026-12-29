<script setup lang="ts">
const { data, error } = await useFetch<{ status: string }>('/api/health', { lazy: true })

const backend = computed(() => {
  if (error.value) return 'unavailable'
  return data.value?.status ?? 'checking…'
})
</script>

<template>
  <main>
    <h1>Study Buddy</h1>
    <p>Welcome! Your study collections will live here soon.</p>
    <p><small>Backend: {{ backend }}</small></p>
  </main>
</template>

<style>
body {
  margin: 0;
  font-family: system-ui, sans-serif;
  color-scheme: light dark;
}

main {
  min-height: 100dvh;
  box-sizing: border-box;
  padding: 1.5rem;
  display: grid;
  place-content: center;
  text-align: center;
}
</style>
