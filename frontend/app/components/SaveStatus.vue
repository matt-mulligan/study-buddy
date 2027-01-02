<script setup lang="ts">
const { unsent, refused, loggedOut } = useOutbox()
const route = useRoute()

watch(loggedOut, (out) => {
  if (!out || route.path === '/login') return
  loggedOut.value = false
  forgetAccount()
  void navigateTo({ path: '/login', query: { next: route.fullPath } })
}, { immediate: true })
</script>

<template>
  <div role="status">
    <p v-if="unsent" class="status">
      {{ unsent }} {{ unsent === 1 ? 'answer' : 'answers' }} not saved yet. Trying again…
    </p>
    <p v-if="refused" class="status">
      {{ refused }}
      <button type="button" @click="refused = ''">OK</button>
    </p>
  </div>
</template>

<style scoped>
.status {
  padding: 0.5rem 0.8rem;
  border: 1px solid var(--partial);
  border-radius: 0.6rem;
  color: var(--partial);
  font-size: 0.9rem;
}

.status + .status {
  margin-top: 0.5rem;
}

button {
  border: 0;
  background: none;
  font-weight: 600;
  text-decoration: underline;
}
</style>
