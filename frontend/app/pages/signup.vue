<script setup lang="ts">
import type { Access } from '~/types'

const code = ref('')
const fromLink = ref(false)
const username = ref('')
const password = ref('')
const access = ref<Access>()

useHead({ title: 'Create an account · Study Buddy' })

onMounted(async () => {
  code.value = takeLinkSecret()
  fromLink.value = Boolean(code.value)
  access.value = await $fetch<Access>('/api/access').catch(() => undefined)
})

async function signUp() {
  const body = { code: code.value, username: username.value, password: password.value }
  await $fetch('/api/signup', { method: 'POST', body })
  forgetAccount()
  await navigateTo('/', { replace: true })
}
</script>

<template>
  <WelcomePage title="Create an account">
    <p v-if="access && !access.signUpOpen">Sign-ups are closed. Ask the owner of this site.</p>
    <ActionForm v-else button="Create account" busy-button="Creating…" :action="signUp">
      <TextField v-if="!fromLink" v-model="code" label="Sign-up code" hint="From the owner of this site" autocomplete="off" />
      <TextField v-model="username" label="Username" hint="3 to 30 letters, numbers, hyphens or underscores" name="username" autocomplete="username" />
      <TextField v-model="password" label="Password" hint="At least 10 characters. Keep it somewhere safe" type="password" name="password" autocomplete="new-password" />
    </ActionForm>
    <p v-if="fromLink && access?.signUpOpen"><button type="button" class="link" @click="fromLink = false">Use a different code</button></p>
    <p>Have an account? <NuxtLink to="/login">Log in</NuxtLink></p>
  </WelcomePage>
</template>
