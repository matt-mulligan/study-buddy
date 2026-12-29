<script setup lang="ts">
defineProps<{ label: string }>()
defineEmits<{ speak: [] }>()
</script>

<template>
  <button type="button" :aria-label="label" @click.stop="$emit('speak')">
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M4 9v6h4l5 4V5L8 9z" />
      <path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12" />
    </svg>
  </button>
</template>

<style scoped>
button {
  display: inline-grid;
  place-items: center;
  width: 2.75rem;
  height: 2.75rem;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: none;
  color: var(--accent);
  vertical-align: middle;
}

button:hover {
  background: var(--bg);
}
</style>
