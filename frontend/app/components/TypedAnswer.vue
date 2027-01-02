<script setup lang="ts">
import type { Typing } from '~/types'

defineProps<{ typing: Typing, lang: string }>()
const emit = defineEmits<{ respond: [text: string] }>()

const text = ref('')
const input = useTemplateRef('input')

onMounted(() => input.value?.focus({ preventScroll: true }))

/** Puts a letter where the cursor is. */
function insert(letter: string) {
  const box = input.value!
  const start = box.selectionStart ?? text.value.length
  box.setRangeText(letter, start, box.selectionEnd ?? start, 'end')
  text.value = box.value
  box.focus()
}
</script>

<template>
  <form @submit.prevent="emit('respond', text)">
    <div class="row">
      <input
        ref="input"
        v-model="text"
        type="text"
        :lang="lang"
        maxlength="200"
        aria-label="Your answer"
        placeholder="Type your answer"
        autocomplete="off"
        autocorrect="off"
        autocapitalize="none"
        spellcheck="false"
        enterkeyhint="done"
      >
      <button type="submit" class="button">{{ text.trim() ? 'Check' : 'Show answer' }}</button>
    </div>
    <div v-if="typing.letters.length" class="letters" role="group" aria-label="Special letters">
      <!-- Keeps the phone keyboard open. -->
      <button v-for="letter in typing.letters" :key="letter" type="button" class="button" @pointerdown.prevent @mousedown.prevent @click="insert(letter)">
        {{ letter }}
      </button>
    </div>
  </form>
</template>

<style scoped>
form {
  display: grid;
  gap: 0.6rem;
  width: 100%;
  font-size: 1.1rem;
}

.row {
  display: grid;
  gap: 0.6rem;
}

input {
  width: 100%;
  min-width: 0;
  padding: 0.7rem;
  border: 2px solid var(--border);
  border-radius: 0.7rem;
  background: var(--bg);
  color: var(--text);
  font: inherit;
  font-size: 1.2rem;
  text-align: center;
}

.letters {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.4rem;
}

.letters .button {
  min-width: 2.75rem;
  min-height: 2.75rem;
  padding: 0.3rem;
}
</style>
