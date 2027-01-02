<script setup lang="ts">
import type { Phrase, Question, Result } from '~/types'

defineProps<{
  question: Question
  revealed: boolean
  hintUsed: boolean
  response?: string
  marks: (Result | null)[]
  canSpeak: (phrases: Phrase[]) => boolean
}>()
defineEmits<{
  reveal: []
  hint: []
  respond: [text: string]
  speak: [phrases: Phrase[]]
  mark: [part: number, result: Result]
}>()
</script>

<template>
  <!-- The whole of a flip card can be tapped. The button inside does the same for keyboards and screen readers. -->
  <div class="card" :class="[question.type, { hidden: !revealed && question.type === 'flip' }]" @click="$emit('reveal')">
    <span class="label muted" :lang="question.label?.lang">{{ question.label?.text }}</span>

    <div class="prompt">
      <p>
        <span v-for="(phrase, i) in question.prompt" :key="i" :lang="phrase.lang">{{ phrase.text }}</span>
      </p>
      <SpeakButton v-if="canSpeak(question.prompt)" label="Read the question aloud" @speak="$emit('speak', question.prompt)" />

      <div v-if="question.hint.length && !revealed" class="help" aria-live="polite">
        <button v-if="!hintUsed" type="button" class="show-hint" aria-keyshortcuts="h" @click.stop="$emit('hint')">Show hint</button>
        <template v-else>
          <HelpText :text="question.hint" />
          <SpeakButton v-if="canSpeak(question.hint)" label="Read the hint aloud" @speak="$emit('speak', question.hint)" />
        </template>
      </div>
    </div>

    <div class="answer" aria-live="polite">
      <ChoiceOptions
        v-if="question.type === 'choice'"
        :options="question.options"
        :answer="question.answers[0]!.text"
        :chosen="response"
        @choose="$emit('respond', $event)"
      />

      <TypedAnswer
        v-else-if="question.typing && !revealed"
        :typing="question.typing"
        :lang="question.answers[0]!.lang"
        @respond="$emit('respond', $event)"
      />

      <button v-else-if="!revealed" type="button" class="flip muted">Tap or press space to flip</button>

      <template v-else-if="question.answers.length === 1">
        <p v-if="question.typing" class="typed muted">
          <template v-if="response?.trim()">You typed: <span :lang="question.answers[0]!.lang">{{ response }}</span></template>
          <template v-else>You left it empty</template>
        </p>
        <p v-for="answer in question.answers" :key="answer.key" :lang="answer.lang">{{ answer.text }}</p>
        <SpeakButton v-if="canSpeak(question.answers)" label="Read the answer aloud" @speak="$emit('speak', question.answers)" />
      </template>

      <ul v-else>
        <li v-for="(answer, part) in question.answers" :key="answer.key">
          <div class="part">
            <span class="part-label muted">{{ answer.label }}</span>
            <span :lang="answer.lang">{{ answer.text }}</span>
          </div>
          <SpeakButton v-if="canSpeak([answer])" :label="`Read ${answer.label} aloud`" @speak="$emit('speak', [answer])" />
          <div class="marks" role="group" :aria-label="answer.label">
            <button
              v-for="{ result, label, symbol } in RESULTS"
              :key="result"
              type="button"
              :class="result"
              :aria-label="label"
              :title="label"
              :aria-pressed="marks[part] === result"
              @click="$emit('mark', part, result)"
            >
              {{ symbol }}
            </button>
          </div>
        </li>
      </ul>
    </div>

    <div v-if="revealed && question.explanation.length" class="help explanation">
      <HelpText :text="question.explanation" />
      <SpeakButton v-if="canSpeak(question.explanation)" label="Read the explanation aloud" @speak="$emit('speak', question.explanation)" />
    </div>
  </div>
</template>

<style scoped>
.card {
  display: grid;
  grid-template-rows: auto 1fr 1fr auto;
  min-height: 18rem;
  padding: 1.25rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
  text-align: center;
  overflow-wrap: anywhere;
}

.card:has(ul) {
  grid-template-rows: auto 1fr auto auto;
}

.card.hidden {
  cursor: pointer;
}

.label {
  min-height: 1.3rem;
  font-size: 0.85rem;
}

.prompt,
.answer {
  display: grid;
  place-content: center;
  justify-items: center;
  padding: 1rem 0;
  font-size: 1.6rem;
  line-height: 1.3;
}

.prompt p {
  white-space: pre-wrap;
}

.answer {
  border-top: 1px solid var(--border);
}

.answer:has(form),
.choice .answer {
  place-content: center stretch;
  justify-items: stretch;
}

.choice {
  grid-template-rows: auto 1fr auto auto;
}

.typed p.typed {
  margin-bottom: 0.25rem;
  font-size: 1rem;
}

.flip.muted,
.show-hint {
  padding: 0.5rem 1rem;
  border: 0;
  background: none;
  font-size: 0.95rem;
}

.show-hint {
  min-height: 2.75rem;
  color: var(--accent);
}

.help {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.25rem;
  font-size: 1.05rem;
  line-height: 1.45;
}

.explanation {
  justify-content: space-between;
  padding: 0.75rem 0 0;
  border-top: 1px solid var(--border);
  text-align: left;
}

ul {
  width: 100%;
  margin: 0;
  padding: 0;
  list-style: none;
}

.answer:has(ul) {
  place-content: stretch;
  justify-items: stretch;
  padding: 0;
}

li {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.6rem 0;
  font-size: 1.1rem;
}

li + li {
  border-top: 1px solid var(--border);
}

.part {
  display: grid;
  flex: 1;
  min-width: 0;
  text-align: left;
}

.part-label {
  font-size: 0.8rem;
}

.marks {
  display: flex;
  gap: 0.25rem;
}

.marks button {
  width: 2.75rem;
  height: 2.75rem;
  padding: 0;
  border: 2px solid var(--border);
  border-radius: 0.6rem;
  background: none;
  font-weight: 700;
}

.wrong {
  color: var(--wrong);
}

.partial {
  color: var(--partial);
}

.right {
  color: var(--right);
}

.marks button[aria-pressed='true'] {
  border-color: currentColor;
  background: color-mix(in srgb, currentColor 18%, transparent);
}
</style>
