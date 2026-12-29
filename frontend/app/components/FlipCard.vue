<script setup lang="ts">
import type { Question } from '~/types'

defineProps<{ question: Question, revealed: boolean }>()
defineEmits<{ reveal: [] }>()
</script>

<template>
  <component
    :is="revealed ? 'div' : 'button'"
    class="card"
    :type="revealed ? undefined : 'button'"
    @click="$emit('reveal')"
  >
    <span class="label muted">{{ question.label }}</span>
    <span class="prompt" :lang="question.promptLang ?? undefined">{{ question.prompt }}</span>
    <span class="answer" aria-live="polite">
      <span v-if="revealed" :lang="question.answerLang ?? undefined">{{ question.answer }}</span>
      <span v-else class="hint muted">Tap or press space to flip</span>
    </span>
  </component>
</template>

<style scoped>
.card {
  display: grid;
  grid-template-rows: auto 1fr 1fr;
  width: 100%;
  min-height: 18rem;
  padding: 1.25rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
  text-align: center;
  overflow-wrap: anywhere;
}

.label {
  font-size: 0.85rem;
}

.prompt,
.answer {
  display: grid;
  place-items: center;
  padding: 1rem 0;
  font-size: 1.6rem;
  line-height: 1.3;
}

.answer {
  border-top: 1px solid var(--border);
}

.hint {
  font-size: 0.95rem;
}
</style>
