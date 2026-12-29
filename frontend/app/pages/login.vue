<script setup lang="ts">
import type { FetchError } from 'ofetch'

const route = useRoute()
const password = ref('')
const problem = ref('')
const busy = ref(false)

useHead({ title: 'Log in · Study Buddy' })

async function logIn() {
  busy.value = true
  problem.value = ''
  try {
    await $fetch('/api/login', { method: 'POST', body: { password: password.value } })
    await navigateTo(safePath(route.query.next), { replace: true })
  }
  catch (error) {
    const detail = (error as FetchError).data?.detail
    problem.value = typeof detail === 'string' ? `${detail}.` : 'Something went wrong. Please try again.'
  }
  finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="page">
    <form @submit.prevent="logIn">
      <h1>Study Buddy</h1>
      <!-- Password managers save logins more reliably with a username. -->
      <input type="text" name="username" value="study-buddy" autocomplete="username" hidden>
      <label for="password">Password</label>
      <input
        id="password"
        v-model="password"
        type="password"
        name="password"
        autocomplete="current-password"
        required
        autofocus
        :aria-describedby="problem ? 'problem' : undefined"
      >
      <p v-if="problem" id="problem" role="alert">{{ problem }}</p>
      <button class="button" :disabled="busy">{{ busy ? 'Logging in…' : 'Log in' }}</button>
    </form>
  </main>
</template>

<style scoped>
main {
  display: grid;
  place-content: center;
  min-height: 100dvh;
}

form {
  display: grid;
  gap: 0.75rem;
  width: min(20rem, 100vw - 2rem);
}

#password {
  width: 100%;
  padding: 0.7rem;
  border: 1px solid var(--border);
  border-radius: 0.6rem;
  background: var(--surface);
  color: inherit;
  font: inherit;
}

#problem {
  color: var(--wrong);
}
</style>
