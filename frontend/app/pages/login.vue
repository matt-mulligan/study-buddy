<script setup lang="ts">
import type { Access } from '~/types'

const route = useRoute()
const username = ref('')
const password = ref('')
const access = ref<Access>()

useHead({ title: 'Log in · Study Buddy' })

onMounted(async () => {
  // Logging in still works if this does not load.
  access.value = await $fetch<Access>('/api/access').catch(() => undefined)
  if (access.value?.needsSetup) await navigateTo('/setup', { replace: true })
})

async function logIn() {
  await $fetch('/api/login', { method: 'POST', body: { username: username.value, password: password.value } })
  forgetAccount()
  await navigateTo(safePath(route.query.next), { replace: true })
}
</script>

<template>
  <WelcomePage>
    <ActionForm button="Log in" busy-button="Logging in…" :action="logIn">
      <TextField v-model="username" label="Username" name="username" autocomplete="username" autofocus />
      <TextField v-model="password" label="Password" type="password" name="password" autocomplete="current-password" />
    </ActionForm>
    <p v-if="access?.signUpOpen">New here? <NuxtLink to="/signup">Create an account</NuxtLink></p>
    <p class="muted">Forgotten your password? Ask the owner of this site for a link to choose a new one.</p>
  </WelcomePage>
</template>
