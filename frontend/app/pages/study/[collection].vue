<script setup lang="ts">
import type { Result, StudySession } from '~/types'

const route = useRoute()
const { data, error, status, refresh } = useFetch<StudySession>(
  () => `/api/collections/${encodeURIComponent(String(route.params.collection))}/session`,
  { query: { section: route.query.section }, lazy: true, cache: 'no-store', key: route.fullPath },
)
const { current, revealed, finished, total, counts, start, reveal, answer } = useStudySession()

watch(data, session => session && start(session.questions), { immediate: true })
useHead({ title: () => data.value ? `${data.value.title} · Study Buddy` : 'Study Buddy' })

const keys: Record<string, Result> = { 1: 'wrong', 2: 'partial', 3: 'right' }

function onKeydown(event: KeyboardEvent) {
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey || !current.value) return
  if (event.key === ' ') {
    // A focused button or link already responds to space by itself.
    if ((event.target as HTMLElement).closest('button, a')) return
    event.preventDefault()
    reveal()
  }
  else if (keys[event.key]) {
    answer(keys[event.key]!)
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <main class="page study">
    <header>
      <NuxtLink to="/">← Collections</NuxtLink>
      <span v-if="current" class="muted">{{ finished }} of {{ total }} done</span>
    </header>

    <div v-if="error" role="alert" class="centre">
      <template v-if="error.statusCode === 404">
        <h1>Not found</h1>
        <p>There is no collection or section at this address.</p>
      </template>
      <template v-else>
        <h1>Something went wrong</h1>
        <p>These cards could not be loaded.</p>
        <button class="button" @click="refresh()">Try again</button>
      </template>
    </div>

    <p v-else-if="status !== 'success'" class="centre muted">Loading…</p>

    <template v-else-if="current">
      <h1>{{ data?.title }}</h1>
      <progress :value="finished" :max="total" aria-label="Cards done" />
      <FlipCard :question="current" :revealed="revealed" @reveal="reveal" />
      <div class="actions">
        <ResultButtons v-if="revealed" @answer="answer" />
      </div>
    </template>

    <p v-else-if="!total" class="centre">There are no cards to study here yet.</p>

    <div v-else class="centre">
      <h1>All done</h1>
      <p>You studied {{ total }} {{ total === 1 ? 'card' : 'cards' }}. First time round:</p>
      <dl>
        <div><dt>Nailed it</dt><dd>{{ counts.right }}</dd></div>
        <div><dt>Partially knew it</dt><dd>{{ counts.partial }}</dd></div>
        <div><dt>Didn’t know it</dt><dd>{{ counts.wrong }}</dd></div>
      </dl>
      <button class="button" @click="refresh()">Study again</button>
      <NuxtLink class="button" to="/">Collections</NuxtLink>
    </div>
  </main>
</template>

<style scoped>
.study {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  min-height: 100dvh;
  padding-bottom: max(1.5rem, env(safe-area-inset-bottom));
}

header {
  display: flex;
  justify-content: space-between;
}

h1 {
  font-size: 1.3rem;
}

progress {
  width: 100%;
  accent-color: var(--accent);
}

.actions {
  min-height: 5rem;
}

.centre {
  margin: auto;
  text-align: center;
}

dl {
  margin: 1rem 0 1.5rem;
}

dl div {
  display: flex;
  justify-content: space-between;
  gap: 2rem;
  padding: 0.4rem 0;
  border-bottom: 1px solid var(--border);
}

dd {
  margin: 0;
  font-weight: 600;
}

.centre .button {
  margin: 0.75rem 0.25rem 0;
}
</style>
