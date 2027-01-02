<script setup lang="ts">
defineProps<{ title?: string }>()
</script>

<!-- The pages that can be seen without logging in. -->
<template>
  <main class="page">
    <div>
      <h1>{{ title ?? 'Study Buddy' }}</h1>
      <slot />
    </div>
  </main>
</template>

<style scoped>
main {
  display: grid;
  place-content: center;
  min-height: 100dvh;
}

div {
  display: grid;
  gap: 1rem;
  width: min(21rem, 100vw - 2rem);
}
</style>
