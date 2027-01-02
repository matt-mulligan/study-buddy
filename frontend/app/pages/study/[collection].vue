<script setup lang="ts">
import type { FetchError } from 'ofetch'
import type { Phrase, Result, StudySession } from '~/types'

const route = useRoute()
const call = useApiCall()
const outbox = useOutbox()
const url = `/api/collections/${encodeURIComponent(String(route.params.collection))}`
const { section } = route.query

const data = shallowRef<StudySession>()
const error = shallowRef<FetchError>()
const loading = ref(true)
const practising = ref(false)

async function load(practise = false) {
  loading.value = true
  error.value = undefined
  practising.value = practise
  try {
    // Answers that have not arrived yet would come straight back as due.
    await outbox.flush()
    const limit = parseBatchSize(deviceStore.get('batch-size'), Infinity) ?? undefined
    const session = call<StudySession>(`${url}/session`, { query: { section, limit, practise } })
    // Answers are saved with who gave them, so that has to be known first.
    ;[data.value] = await Promise.all([session, loadAccount()])
    start(data.value.questions)
  }
  catch (reason) {
    error.value = reason as FetchError
  }
  loading.value = false
}

const {
  current, revealed, hintUsed, finished, total, counts, turn, multiPart, marks, allMarked, canUndo, response, suggested,
  start, reveal, showHint, respond, continueOn, answer, undo, mark, markNext, submitMarks,
} = useStudySession({
  save: (question, given) => outbox.save({
    collection: String(route.params.collection), question: question.id, ...given,
  }),
  undo: outbox.undo,
})
const { available, autoRead, canSpeak, speak, stop } = useSpeech()

const waiting = computed(() => data.value?.waiting)
const moreWaiting = computed(() => Boolean(waiting.value?.due || waiting.value?.new))

onMounted(() => load())
useHead({ title: () => data.value ? `${data.value.title} · Study Buddy` : 'Study Buddy' })

// Languages on the current card that this device cannot read.
const missingVoices = computed(() => {
  const question = current.value
  if (!question) return []
  const langs = new Set([...question.prompt, ...question.hint, ...question.answers].map(p => p.lang))
  return [...langs].filter(lang => !canSpeak([{ text: '', lang }])).map(languageName)
})

function languageName(lang: string) {
  try {
    return new Intl.DisplayNames(['en'], { type: 'language' }).of(lang) ?? lang
  }
  catch {
    return lang
  }
}

function readCard(withLabel = false) {
  const question = current.value
  if (!question) return stop()
  if (revealed.value) return speak(...question.answers.map(answer => partAloud(answer)))
  speak(withLabel && question.label ? [question.label] : [], question.prompt, hintUsed.value ? question.hint : [])
}

/** With several parts, say which one is being read. */
function partAloud(answer: Phrase & { label: string }): Phrase[] {
  const label = { text: answer.label, lang: data.value!.lang }
  return multiPart.value && canSpeak([label]) ? [label, answer] : [answer]
}

// Voices can arrive after the first card, so wait for them too.
watch([turn, revealed, available, autoRead], () => autoRead.value ? readCard(true) : stop())

// The question has just been read, so only read the hint.
watch(hintUsed, (used) => {
  if (used && !revealed.value && autoRead.value) speak(current.value!.hint)
})

// After a mouse click, let go of the button so that space goes back to flipping cards.
function releaseFocus(event: MouseEvent) {
  if (event.detail) (event.target as HTMLElement).closest('button')?.blur()
}

const keys: Record<string, Result> = { 1: 'wrong', 2: 'partial', 3: 'right' }

/** What a key does on the current card, if anything. */
function actionFor(key: string): (() => void) | undefined {
  const question = current.value
  if (key === 'u') return canUndo.value ? undo : undefined
  if (!question) return
  if (key === 'r') return () => readCard()
  if (key === 'h') return showHint
  if (key === ' ' || key === 'enter') {
    if (!revealed.value) return reveal
    if (question.type === 'choice') return () => continueOn()
    if (suggested.value) return () => answer(suggested.value!)
    return multiPart.value ? submitMarks : undefined
  }
  if (question.type === 'choice') {
    const option = question.options[Number(key) - 1]
    if (option) return () => respond(option.text)
    return key === 'g' && suggested.value === 'right' ? () => continueOn(true) : undefined
  }
  const result = keys[key]
  if (result) return () => multiPart.value ? markNext(result) : answer(result)
}

function onKeydown(event: KeyboardEvent) {
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return
  const target = event.target as HTMLElement
  // Leave typing alone. Enter submits the form by itself.
  if (target instanceof HTMLInputElement) return
  // A focused button or link already responds to these by itself.
  if ([' ', 'Enter'].includes(event.key) && target.closest('button, a')) return
  const action = actionFor(event.key.toLowerCase())
  if (!action) return
  // Otherwise the key would also be typed into the next card's answer.
  event.preventDefault()
  action()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <main class="page study" @click="releaseFocus">
    <header>
      <NuxtLink to="/">← Collections</NuxtLink>
      <button v-if="canUndo && !loading" type="button" class="undo" aria-label="Undo last answer" aria-keyshortcuts="u" @click="undo">
        Undo
      </button>
      <span v-if="current && !loading" class="muted">
        {{ practising ? 'Practice · ' : '' }}{{ finished }} of {{ total }} done
      </span>
    </header>

    <div v-if="error" role="alert" class="centre">
      <template v-if="error.statusCode === 404">
        <h1>Not found</h1>
        <p>There is no collection or section at this address.</p>
      </template>
      <template v-else>
        <h1>Something went wrong</h1>
        <p>These cards could not be loaded.</p>
        <button class="button" @click="load(practising)">Try again</button>
      </template>
    </div>

    <p v-else-if="loading" class="centre muted">Loading…</p>

    <template v-else-if="current">
      <div class="title">
        <h1>{{ data?.title }}</h1>
        <button v-if="available" type="button" class="button toggle" :aria-pressed="autoRead" @click="autoRead = !autoRead">
          Read aloud: {{ autoRead ? 'on' : 'off' }}
        </button>
      </div>
      <p v-if="available && autoRead && missingVoices.length" class="note muted">
        This device has no voice for {{ missingVoices.join(' or ') }}, so that text is not read.
      </p>
      <progress :value="finished" :max="total" aria-label="Cards done" />
      <StudyCard
        :key="turn"
        :question="current"
        :revealed="revealed"
        :hint-used="hintUsed"
        :response="response"
        :marks="marks"
        :can-speak="canSpeak"
        @reveal="reveal"
        @hint="showHint"
        @respond="respond"
        @speak="speak($event)"
        @mark="mark"
      />
      <div class="actions">
        <p v-if="revealed && hintUsed" class="note muted">Hint used, so this is partial at most.</p>
        <div v-if="revealed && current.type === 'choice'" class="part-actions">
          <button v-if="suggested === 'right'" type="button" class="button" aria-keyshortcuts="g" @click="continueOn(true)">I guessed</button>
          <button type="button" class="button main" @click="continueOn()">Continue</button>
        </div>
        <ResultButtons v-else-if="revealed && !multiPart" :hint-used="hintUsed" :suggested="suggested" @answer="answer" />
        <div v-else-if="revealed" class="part-actions">
          <button type="button" class="button" @click="answer('right')">Nailed all</button>
          <button type="button" class="button" :disabled="!allMarked" @click="submitMarks">
            {{ allMarked ? 'Continue' : 'Mark each part' }}
          </button>
        </div>
      </div>
    </template>

    <div v-else-if="!total && waiting?.nextDueInDays" class="centre">
      <h1>Nothing to study right now</h1>
      <p>{{ describeWaiting(waiting) }}.</p>
      <button class="button" @click="load(true)">Practise anyway</button>
      <NuxtLink class="button" to="/">Collections</NuxtLink>
    </div>

    <p v-else-if="!total" class="centre">There are no cards to study here yet.</p>

    <div v-else class="centre">
      <h1>{{ moreWaiting ? 'Session done' : 'All done' }}</h1>
      <p>You studied {{ total }} {{ total === 1 ? 'card' : 'cards' }}. First time round:</p>
      <dl>
        <div><dt>Nailed it</dt><dd>{{ counts.right }}</dd></div>
        <div><dt>Partially knew it</dt><dd>{{ counts.partial }}</dd></div>
        <div><dt>Didn’t know it</dt><dd>{{ counts.wrong }}</dd></div>
      </dl>
      <p v-if="moreWaiting">Still to go: {{ describeWaiting(waiting!) }}.</p>
      <p v-else-if="!practising">That’s everything for now.</p>
      <button v-if="moreWaiting && !practising" class="button" @click="load()">Keep going</button>
      <button v-else class="button" @click="load(true)">{{ practising ? 'Practise more' : 'Practise anyway' }}</button>
      <NuxtLink class="button" to="/">Collections</NuxtLink>
    </div>

    <SaveStatus />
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
  overflow-wrap: anywhere;
}

.title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.toggle {
  flex: none;
  padding: 0.4rem 0.8rem;
  font-size: 0.9rem;
}

.toggle[aria-pressed='true'] {
  border-color: var(--accent);
  color: var(--accent);
}

.note {
  font-size: 0.9rem;
}

.actions:has(button) {
  position: sticky;
  bottom: 0;
  padding: 0.5rem 0;
  background: var(--bg);
}

.part-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
}

.part-actions .main {
  grid-column-end: -1;
}

.part-actions .main:only-child {
  grid-column-start: 1;
}

.part-actions .button {
  min-height: 3.5rem;
  font-weight: 600;
}

.undo {
  margin: -0.5rem 0;
  padding: 0.5rem 1rem;
  border: 0;
  background: none;
  color: var(--accent);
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
