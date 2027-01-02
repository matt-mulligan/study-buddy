<script setup lang="ts">
const props = defineProps<{ button: string, busyButton: string, action: () => Promise<unknown>, danger?: boolean }>()

const busy = ref(false)
const problem = ref('')

async function submit() {
  busy.value = true
  problem.value = ''
  try {
    await props.action()
  }
  catch (error) {
    problem.value = errorMessage(error)
  }
  busy.value = false
}
</script>

<template>
  <form @submit.prevent="submit">
    <slot />
    <p v-if="problem" role="alert" class="problem">{{ problem }}</p>
    <button class="button" :class="{ danger }" :disabled="busy">{{ busy ? busyButton : button }}</button>
  </form>
</template>

<style scoped>
form {
  display: grid;
  gap: 0.9rem;
}

.problem,
.danger {
  color: var(--wrong);
}
</style>
