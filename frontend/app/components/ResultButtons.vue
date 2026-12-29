<script setup lang="ts">
import type { Result } from '~/types'

defineEmits<{ answer: [result: Result] }>()

const buttons: { result: Result, label: string }[] = [
  { result: 'wrong', label: 'Didn’t know it' },
  { result: 'partial', label: 'Partially knew it' },
  { result: 'right', label: 'Nailed it' },
]
</script>

<template>
  <div class="results" role="group" aria-label="How did you do?">
    <button
      v-for="({ result, label }, i) in buttons"
      :key="result"
      type="button"
      :class="result"
      :aria-keyshortcuts="String(i + 1)"
      @click="$emit('answer', result)"
    >
      {{ label }}
      <kbd aria-hidden="true">{{ i + 1 }}</kbd>
    </button>
  </div>
</template>

<style scoped>
.results {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
}

button {
  min-height: 4rem;
  padding: 0.5rem;
  border: 2px solid currentColor;
  border-radius: 0.8rem;
  background: var(--surface);
  font-weight: 600;
  line-height: 1.25;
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

kbd {
  display: none;
  font: inherit;
  font-weight: 400;
  opacity: 0.8;
}

@media (hover: hover) {
  kbd {
    display: block;
  }
}
</style>
