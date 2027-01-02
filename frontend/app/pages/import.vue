<script setup lang="ts">
import type { FetchError } from 'ofetch'
import type { CollectionSummary, ImportPreview, Sample } from '~/types'

const MAX_SIZE = 3_000_000

useHead({ title: 'Import · Study Buddy' })

const route = useRoute()
const call = useApiCall()
const { data: samples } = useApi<Sample[]>('/api/samples')
const { data: collections } = useApi<CollectionSummary[]>('/api/collections')

// Instructions for an AI. These are loaded ahead of time, because phones only
// allow copying straight after a tap.
const target = ref(typeof route.query.to === 'string' ? route.query.to : '')
const { data: instructions, status: instructionsStatus } = useApi<string>('/api/instructions', {
  query: { collection: computed(() => target.value || undefined) },
})
const copied = ref('')

async function copyInstructions() {
  try {
    await navigator.clipboard.writeText(instructions.value ?? '')
    copied.value = 'Copied. Paste it into an AI chat and add what you would like to learn.'
  }
  catch {
    copied.value = 'Copying did not work. Open “See the instructions” and copy them from there.'
  }
}
watch(target, () => copied.value = '')

const content = ref('')
const preview = ref<ImportPreview>()
const removeMissing = ref(false)
const problems = ref<string[]>([])
const busy = ref(false)
const summary = useTemplateRef('summary')
const result = useTemplateRef('result')

async function attempt(action: () => Promise<void>) {
  busy.value = true
  problems.value = []
  try {
    await action()
  }
  catch (error) {
    problems.value = (error as FetchError).data?.problems ?? [errorMessage(error)]
    preview.value = undefined
  }
  finally {
    busy.value = false
  }
  await nextTick()
  result.value?.focus()
}

const check = () => attempt(async () => {
  preview.value = await call<ImportPreview>('/api/imports/preview', {
    method: 'POST',
    body: { content: content.value, removeMissing: removeMissing.value },
  })
})

const save = () => attempt(async () => {
  await call('/api/imports', {
    method: 'POST',
    body: { content: content.value, removeMissing: removeMissing.value, fingerprint: preview.value!.fingerprint },
  })
  await navigateTo('/')
})

function checkThis(text: string) {
  content.value = text
  removeMissing.value = false
  return check()
}

async function chooseFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  if (file.size > MAX_SIZE) problems.value = ['The file is larger than 3 MB']
  else await checkThis(await file.text())
  input.value = '' // So that the same file can be chosen again after fixing it.
}

function startAgain() {
  preview.value = undefined
  problems.value = []
}
</script>

<template>
  <main class="page">
    <NuxtLink to="/">← Collections</NuxtLink>
    <h1>Import</h1>

    <div ref="result" tabindex="-1" class="result">
      <div v-if="problems.length" role="alert" class="panel problems">
        <h2>This could not be imported</h2>
        <p>Nothing has been changed.</p>
        <ul>
          <li v-for="(problem, i) in problems" :key="i">{{ problem }}</li>
        </ul>
      </div>

      <div v-if="preview" class="panel">
        <ImportSummary ref="summary" :preview="preview" :remove-missing="removeMissing" />
        <label v-if="!preview.isNew" class="tick">
          <input v-model="removeMissing" type="checkbox" :disabled="busy" @change="check">
          Also remove anything not in this file, along with your progress on it
        </label>
        <div class="actions">
          <button type="button" class="button main" :disabled="busy || summary?.nothingToDo" @click="save">
            {{ busy ? 'Working…' : 'Import' }}
          </button>
          <button type="button" class="button" :disabled="busy" @click="startAgain">Cancel</button>
        </div>
      </div>
    </div>

    <template v-if="!preview">
      <section class="panel">
        <h2>Your own collection</h2>
        <label class="button file">
          Choose a file
          <input type="file" accept=".json,application/json" :disabled="busy" @change="chooseFile">
        </label>
        <form @submit.prevent="checkThis(content)">
          <label for="content">Or paste it here</label>
          <textarea id="content" v-model="content" rows="6" spellcheck="false" autocapitalize="off" autocomplete="off" required />
          <button class="button" :disabled="busy || !content.trim()">{{ busy ? 'Checking…' : 'Check' }}</button>
        </form>
        <p class="muted">You will see what would change before anything is saved.</p>
      </section>

      <section class="panel">
        <h2>Get an AI to write one</h2>
        <label for="target">What should it write?</label>
        <select id="target" v-model="target">
          <option value="">A new collection</option>
          <option v-for="c in collections" :key="c.key" :value="c.key">More items for {{ c.name }}</option>
        </select>
        <button type="button" class="button" :disabled="instructionsStatus !== 'success'" @click="copyInstructions">
          Copy instructions for an AI
        </button>
        <p role="status">{{ copied }}</p>
        <p class="muted">Paste its answer above. AI makes mistakes, so check the facts before you learn them.</p>
        <details>
          <summary>See the instructions</summary>
          <pre>{{ instructions }}</pre>
        </details>
      </section>

      <section v-if="samples?.length" class="panel">
        <h2>Samples</h2>
        <ul class="samples">
          <li v-for="sample in samples" :key="sample.key">
            <div>
              <strong>{{ sample.name }}</strong>
              <p class="muted">{{ sample.description }} · {{ sample.itemCount }} items</p>
            </div>
            <button type="button" class="button" :disabled="busy" :aria-label="`Look at ${sample.name}`" @click="checkThis(sample.content)">
              Look
            </button>
          </li>
        </ul>
      </section>
    </template>
  </main>
</template>

<style scoped>
h1 {
  margin-top: 0.75rem;
}

h2 {
  margin-bottom: 0.5rem;
  font-size: 1.2rem;
}

.panel {
  margin-top: 1.25rem;
  padding: 1.25rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
}

.result:focus {
  outline: none;
}

.problems {
  border-color: var(--wrong);
  overflow-wrap: anywhere;
}

.problems ul {
  margin: 0.75rem 0 0;
  padding-left: 1.2rem;
}

form {
  display: grid;
  justify-items: start;
  gap: 0.5rem;
  margin: 1rem 0;
}

textarea,
select {
  width: 100%;
  padding: 0.6rem;
  border: 1px solid var(--border);
  border-radius: 0.6rem;
  background: var(--bg);
  color: inherit;
  font: inherit;
}

textarea {
  font-family: ui-monospace, monospace;
  resize: vertical;
}

select {
  margin: 0.4rem 0 0.75rem;
}

[role='status'] {
  margin: 0.5rem 0;
}

.file {
  cursor: pointer;
}

.file:focus-within {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

.file input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.tick {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.75rem 0;
  border-top: 1px solid var(--border);
}

.tick input {
  width: 1.25rem;
  height: 1.25rem;
}

.actions {
  display: flex;
  gap: 0.5rem;
  margin-top: 0.75rem;
}

.main {
  border-color: var(--accent);
  color: var(--accent);
  font-weight: 600;
}

pre {
  max-height: 20rem;
  overflow: auto;
  padding: 0.75rem;
  border-radius: 0.6rem;
  background: var(--bg);
  font-size: 0.8rem;
  white-space: pre-wrap;
}

details {
  margin-top: 0.75rem;
}

.samples {
  margin: 0;
  padding: 0;
  list-style: none;
}

.samples li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.6rem 0;
}
</style>
