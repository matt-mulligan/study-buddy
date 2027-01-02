<script setup lang="ts">
import type { CollectionSummary } from '~/types'

const { data: collections, error, execute, refresh } = useApi<CollectionSummary[]>('/api/collections', { immediate: false })
const { flush } = useOutbox()
// Send any last answers first, so that they are counted.
onMounted(async () => {
  await flush()
  await execute()
})

const call = useApiCall()
const problem = ref('')

async function remove(collection: CollectionSummary) {
  if (!confirm(`Delete “${collection.name}” and everything in it, including your progress? This cannot be undone. Exporting it first keeps the cards, but not your progress.`)) return
  problem.value = ''
  try {
    await call(`/api/collections/${collection.key}`, { method: 'DELETE' })
  }
  catch (error) {
    problem.value = errorMessage(error)
  }
  await refresh()
}

async function logOut() {
  await $fetch('/api/logout', { method: 'POST' })
  await navigateTo('/login')
}
</script>

<template>
  <main class="page">
    <div class="top">
      <h1>Study Buddy</h1>
      <div>
        <NuxtLink class="button" to="/import">Import</NuxtLink>
        <button type="button" class="button" @click="logOut">Log out</button>
      </div>
    </div>

    <SaveStatus class="message" />
    <p v-if="problem" role="alert" class="message">{{ problem }}</p>

    <div v-if="error" role="alert" class="message">
      <p>Your collections could not be loaded.</p>
      <button class="button" @click="refresh()">Try again</button>
    </div>
    <p v-else-if="!collections" class="message muted">Loading…</p>
    <div v-else-if="!collections.length" class="message">
      <p>You have no collections yet. Import one of your own, or start with a sample.</p>
      <NuxtLink class="button" to="/import">Import a collection</NuxtLink>
    </div>

    <template v-else>
      <BatchSize />
      <section v-for="collection in collections" :key="collection.key">
        <header>
          <div>
            <h2>{{ collection.name }}</h2>
            <p v-if="collection.description" class="muted">{{ collection.description }}</p>
            <p>
              <strong>{{ describeWaiting(collection.waiting) }}</strong>{{ ' ' }}
              <span class="muted">({{ collection.questionCount }} cards)</span>
            </p>
          </div>
          <NuxtLink v-if="collection.questionCount" class="button" :to="`/study/${collection.key}`" :aria-label="`Study ${collection.name}`">
            Study
          </NuxtLink>
        </header>
        <SectionList v-if="collection.sections.length" :collection="collection.key" :sections="collection.sections" />
        <footer>
          <NuxtLink :to="{ path: '/import', query: { to: collection.key } }" :aria-label="`Add to ${collection.name}`">Add</NuxtLink>
          <a :href="`/api/collections/${collection.key}/export`" :aria-label="`Export ${collection.name}`" download>Export</a>
          <button type="button" :aria-label="`Delete ${collection.name}`" @click="remove(collection)">Delete</button>
        </footer>
      </section>
    </template>
  </main>
</template>

<style scoped>
.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.top h1 {
  font-size: 1.4rem;
}

.top .button {
  padding: 0.5rem 0.8rem;
  white-space: nowrap;
}

.top > div {
  display: flex;
  gap: 0.5rem;
}

footer {
  display: flex;
  gap: 0.5rem;
  margin: 1rem -0.5rem -0.5rem;
  font-size: 0.95rem;
}

footer > * {
  padding: 0.5rem;
  border: 0;
  background: none;
  color: var(--accent);
  text-decoration: none;
}

footer button {
  margin-left: auto;
  color: var(--wrong);
}

.message {
  margin-top: 1.5rem;
}

.message .button {
  margin-top: 0.75rem;
}

section {
  margin-top: 1.25rem;
  padding: 1.25rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

header + ul {
  margin-top: 1rem;
}

h2 {
  font-size: 1.2rem;
}
</style>
