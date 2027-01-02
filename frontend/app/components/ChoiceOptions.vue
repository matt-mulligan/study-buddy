<script setup lang="ts">
import type { Phrase } from '~/types'

const props = defineProps<{ options: Phrase[], answer: string, chosen?: string }>()
defineEmits<{ choose: [text: string] }>()

function state(text: string) {
  if (props.chosen === undefined) return undefined
  if (text === props.answer) return 'right'
  return text === props.chosen ? 'wrong' : 'other'
}
</script>

<template>
  <ol aria-label="Options">
    <li v-for="(option, i) in options" :key="option.text">
      <button
        type="button"
        :class="state(option.text)"
        :disabled="chosen !== undefined"
        :aria-keyshortcuts="String(i + 1)"
        @click="$emit('choose', option.text)"
      >
        <kbd aria-hidden="true">{{ i + 1 }}</kbd>
        <span :lang="option.lang">{{ option.text }}</span>
        <span v-if="state(option.text) === 'right'" class="sign">✓<span class="unseen"> Right answer</span></span>
        <span v-else-if="state(option.text) === 'wrong'" class="sign">✗<span class="unseen"> Your choice</span></span>
      </button>
    </li>
  </ol>
</template>

<style scoped>
ol {
  display: grid;
  gap: 0.5rem;
  width: 100%;
  margin: 0;
  padding: 0;
  list-style: none;
}

button {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  min-height: 3rem;
  padding: 0.5rem 0.9rem;
  border: 2px solid var(--border);
  border-radius: 0.7rem;
  background: none;
  font-size: 1.1rem;
  line-height: 1.3;
  text-align: left;
}

button:disabled {
  opacity: 1;
}

.other:disabled {
  opacity: 0.6;
}

.right,
.wrong {
  border-color: currentColor;
  background: color-mix(in srgb, currentColor 14%, transparent);
  font-weight: 600;
}

.right {
  color: var(--right);
}

.wrong {
  color: var(--wrong);
}

.sign {
  margin-left: auto;
}

.unseen {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

kbd {
  display: none;
  color: var(--muted);
  font: inherit;
  font-size: 0.85rem;
}

@media (hover: hover) {
  kbd {
    display: inline;
  }
}
</style>
