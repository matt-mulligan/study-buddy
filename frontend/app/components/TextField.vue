<script setup lang="ts">
defineProps<{ label: string, hint?: string }>()
defineOptions({ inheritAttrs: false })
const text = defineModel<string>({ required: true })
const id = useId()
</script>

<template>
  <div class="field">
    <label :for="id">{{ label }}</label>
    <input
      :id="id"
      v-model="text"
      autocapitalize="none"
      autocorrect="off"
      spellcheck="false"
      required
      :aria-describedby="hint ? `${id}-hint` : undefined"
      v-bind="$attrs"
    >
    <p v-if="hint" :id="`${id}-hint`" class="muted">{{ hint }}</p>
  </div>
</template>

<style scoped>
.field {
  display: grid;
  gap: 0.35rem;
}

input {
  width: 100%;
  padding: 0.7rem;
  border: 1px solid var(--border);
  border-radius: 0.6rem;
  background: var(--surface);
  color: inherit;
  font: inherit;
}

p {
  font-size: 0.9rem;
}
</style>
