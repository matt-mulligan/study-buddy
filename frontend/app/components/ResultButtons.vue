<script setup lang="ts">
import type { Result } from '~/types'

const props = defineProps<{ hintUsed: boolean, suggested?: Result }>()
defineEmits<{ answer: [result: Result] }>()

const offered = computed(() => RESULTS.filter(r => !(props.hintUsed && r.result === 'right')))
</script>

<template>
  <div class="results" role="group" aria-label="How did you do?">
    <button
      v-for="({ result, label }, i) in offered"
      :key="result"
      type="button"
      :class="[result, { suggested: result === suggested }]"
      :aria-keyshortcuts="String(i + 1)"
      @click="$emit('answer', result)"
    >
      {{ label }}
      <span v-if="result === suggested" class="note">Suggested</span>
      <kbd aria-hidden="true">{{ i + 1 }}</kbd>
    </button>
  </div>
</template>

<style scoped>
.results {
  display: grid;
  grid-auto-columns: 1fr;
  grid-auto-flow: column;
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

.suggested {
  background: color-mix(in srgb, currentColor 16%, var(--surface));
}

.note {
  display: block;
  font-size: 0.8rem;
  font-weight: 400;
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
