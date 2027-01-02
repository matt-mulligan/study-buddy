<script setup lang="ts">
import type { Config } from '~/types'

const { data: config } = useApi<Config>('/api/config')
const max = computed(() => config.value?.maxBatchSize ?? 500)

const saved = ref(deviceStore.get('batch-size'))
const size = computed(() => parseBatchSize(saved.value, max.value) ?? config.value?.batchSize)

const choosing = ref(false)
const choice = computed(() => choosing.value || !BATCH_SIZES.includes(size.value!) ? 'other' : String(size.value))
const typed = ref('')
const invalid = computed(() => parseBatchSize(typed.value, max.value) === null)

function keep(value: string) {
  saved.value = value
  deviceStore.set('batch-size', value)
}

function choose(event: Event) {
  const { value } = event.target as HTMLSelectElement
  choosing.value = value === 'other'
  if (value !== 'other') keep(value)
}

watch([choice, size], () => {
  if (choice.value === 'other' && invalid.value) typed.value = String(size.value)
}, { immediate: true })

function type(event: Event) {
  typed.value = (event.target as HTMLInputElement).value
  if (!invalid.value) keep(String(parseBatchSize(typed.value, max.value)))
}
</script>

<template>
  <div v-if="size" class="batch">
    <label for="batch-size">Cards per session</label>
    <select id="batch-size" :value="choice" @change="choose">
      <option v-for="n in BATCH_SIZES" :key="n" :value="String(n)">{{ n }}</option>
      <option value="other">Other…</option>
    </select>
    <input
      v-if="choice === 'other'"
      type="number"
      inputmode="numeric"
      min="1"
      :max="max"
      :value="typed"
      :aria-invalid="invalid"
      aria-label="Number of cards per session"
      @input="type"
    >
    <span v-if="choice === 'other' && invalid" role="alert" class="muted">1 to {{ max }}</span>
  </div>
</template>

<style scoped>
.batch {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
  margin-top: 1.25rem;
}

select,
input {
  padding: 0.5rem;
  border: 1px solid var(--border);
  border-radius: 0.6rem;
  background: var(--surface);
  color: var(--text);
  /* Anything smaller makes iPhones zoom in. */
  font: inherit;
  font-size: 1rem;
}

input {
  width: 6rem;
}
</style>
