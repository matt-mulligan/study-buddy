<script setup lang="ts">
const props = defineProps<{ label: string, link: string }>()

const copied = ref(false)
const input = useTemplateRef('input')

async function copy() {
  try {
    await navigator.clipboard.writeText(props.link)
    copied.value = true
  }
  catch {
    // Not every browser allows this. They can still copy it themselves.
    input.value?.select()
  }
}
</script>

<template>
  <div class="link">
    <input ref="input" :value="link" readonly :aria-label="label" @focus="input?.select()">
    <button type="button" class="button" @click="copy">{{ copied ? 'Copied' : 'Copy link' }}</button>
  </div>
</template>

<style scoped>
.link {
  display: flex;
  gap: 0.5rem;
}

input {
  flex: 1;
  min-width: 0;
  padding: 0.6rem;
  border: 1px solid var(--border);
  border-radius: 0.6rem;
  background: var(--bg);
  color: inherit;
  font: inherit;
}

.button {
  white-space: nowrap;
}
</style>
