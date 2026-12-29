<script setup lang="ts">
import type { CollectionSummary } from '~/types'

const { data: collections, error, refresh } = useApi<CollectionSummary[]>('/api/collections')

async function logOut() {
  await $fetch('/api/logout', { method: 'POST' })
  await navigateTo('/login')
}
</script>

<template>
  <main class="page">
    <div class="top">
      <h1>Study Buddy</h1>
      <button type="button" class="button" @click="logOut">Log out</button>
    </div>

    <div v-if="error" role="alert" class="message">
      <p>Your collections could not be loaded.</p>
      <button class="button" @click="refresh()">Try again</button>
    </div>
    <p v-else-if="!collections" class="message muted">Loading…</p>
    <p v-else-if="!collections.length" class="message muted">There are no collections yet.</p>

    <section v-for="collection in collections" v-else :key="collection.key">
      <header>
        <div>
          <h2>{{ collection.name }}</h2>
          <p class="muted">
            {{ collection.description }}
            <template v-if="collection.description"> · </template>{{ collection.questionCount }} cards
          </p>
        </div>
        <NuxtLink v-if="collection.questionCount" class="button" :to="`/study/${collection.key}`" :aria-label="`Study ${collection.name}`">
          Study
        </NuxtLink>
      </header>
      <SectionList v-if="collection.sections.length" :collection="collection.key" :sections="collection.sections" />
    </section>
  </main>
</template>

<style scoped>
.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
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
