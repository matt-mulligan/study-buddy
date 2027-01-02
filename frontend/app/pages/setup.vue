<script setup lang="ts">
import type { Access } from '~/types'

const sitePassword = ref('')
const username = ref('')
const password = ref('')
const access = ref<Access>()

useHead({ title: 'Owner · Study Buddy' })

onMounted(async () => {
  access.value = await $fetch<Access>('/api/access').catch(() => undefined)
})

async function setUp() {
  const body = { sitePassword: sitePassword.value, username: username.value, password: password.value }
  await $fetch('/api/setup', { method: 'POST', body })
  forgetAccount()
  await navigateTo('/', { replace: true })
}
</script>

<template>
  <WelcomePage title="Set up your account">
    <p v-if="access?.needsSetup !== false">
      Each person has their own account on this site. Choose yours, as its owner. Anything you have already saved stays with you.
    </p>
    <p v-else>For the owner of this site, to choose a new username and password.</p>
    <ActionForm button="Save" busy-button="Saving…" :action="setUp">
      <TextField v-model="sitePassword" label="Site password" hint="APP_PASSWORD, from where the site is hosted" type="password" autocomplete="off" />
      <TextField v-model="username" label="Username" hint="3 to 30 letters, numbers, hyphens or underscores" name="username" autocomplete="username" />
      <TextField v-model="password" label="New password" hint="At least 10 characters" type="password" name="password" autocomplete="new-password" />
    </ActionForm>
    <p v-if="access?.needsSetup === false"><NuxtLink to="/login">Log in</NuxtLink></p>
  </WelcomePage>
</template>
