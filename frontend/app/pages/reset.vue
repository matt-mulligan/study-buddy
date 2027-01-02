<script setup lang="ts">
const token = ref('')
const password = ref('')

useHead({ title: 'Choose a new password · Study Buddy' })

onMounted(() => token.value = takeLinkSecret())

async function save() {
  await $fetch('/api/reset', { method: 'POST', body: { token: token.value, password: password.value } })
  forgetAccount()
  await navigateTo('/', { replace: true })
}
</script>

<template>
  <WelcomePage title="Choose a new password">
    <ActionForm v-if="token" button="Save" busy-button="Saving…" :action="save">
      <TextField v-model="password" label="New password" hint="At least 10 characters" type="password" name="password" autocomplete="new-password" />
    </ActionForm>
    <p v-else>Open the link you were sent again. If that does not work, ask for a new one.</p>
    <p><NuxtLink to="/login">Log in</NuxtLink></p>
  </WelcomePage>
</template>
