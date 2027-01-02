<script setup lang="ts">
import type { Account } from '~/types'

const { data: me, error } = useApi<Account>('/api/account')
const call = useApiCall()
const { flush, unsent } = useOutbox()

const current = ref('')
const password = ref('')
const deletePassword = ref('')
const done = ref('')

useHead({ title: 'Account · Study Buddy' })

async function logOut() {
  // Answers that cannot be sent now stay on this device until the same person is back.
  await flush()
  if (unsent.value && !confirm('Some answers are not saved yet. They will be saved when you next log in on this device. Log out anyway?')) return
  await $fetch('/api/logout', { method: 'POST' })
  forgetAccount()
  await navigateTo('/login')
}

async function changePassword() {
  done.value = ''
  await call('/api/account/password', { method: 'POST', body: { current: current.value, password: password.value } })
  current.value = password.value = ''
  done.value = 'Your password is changed, and your other devices are logged out.'
}

async function logOutOthers() {
  done.value = ''
  await call('/api/account/log-out-others', { method: 'POST' })
  done.value = 'Your other devices are logged out.'
}

async function deleteAccount() {
  if (!confirm('Delete your account, with all your cards and progress? This cannot be undone.')) return
  await call('/api/account/delete', { method: 'POST', body: { password: deletePassword.value } })
  forgetAccount()
  await navigateTo('/login')
}
</script>

<template>
  <main class="page">
    <NuxtLink to="/">← Collections</NuxtLink>

    <p v-if="error" role="alert">Your account could not be loaded.</p>
    <p v-else-if="!me" class="muted">Loading…</p>
    <template v-else>
      <div class="top">
        <h1>{{ me.username }}</h1>
        <button type="button" class="button" @click="logOut">Log out</button>
      </div>
      <p v-if="done" role="status" class="done">{{ done }}</p>

      <PeopleList v-if="me.isOwner" class="box" />

      <section class="box">
        <h2>Change password</h2>
        <ActionForm button="Change password" busy-button="Changing…" :action="changePassword">
          <!-- Tells password managers whose password this is. -->
          <input type="text" name="username" :value="me.username" autocomplete="username" hidden>
          <TextField v-model="current" label="Current password" type="password" autocomplete="current-password" />
          <TextField v-model="password" label="New password" hint="At least 10 characters" type="password" autocomplete="new-password" />
        </ActionForm>
      </section>

      <section class="box">
        <h2>Other devices</h2>
        <ActionForm button="Log out other devices" busy-button="Logging out…" :action="logOutOthers">
          <p>Logs you out everywhere except here, for example if you have lost a phone.</p>
        </ActionForm>
      </section>

      <section v-if="!me.isOwner" class="box">
        <h2>Delete account</h2>
        <ActionForm button="Delete my account" busy-button="Deleting…" danger :action="deleteAccount">
          <p>Deletes your cards and progress too. You can export your collections first.</p>
          <TextField v-model="deletePassword" label="Current password" type="password" autocomplete="current-password" />
        </ActionForm>
      </section>
    </template>
  </main>
</template>

<style scoped>
main {
  display: grid;
  /* Lets long links shrink to fit. */
  grid-template-columns: minmax(0, 1fr);
  align-content: start;
  gap: 1.25rem;
}

.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

h1 {
  font-size: 1.4rem;
  overflow-wrap: anywhere;
}

h2 {
  margin-bottom: 0.75rem;
  font-size: 1.15rem;
}

.box {
  padding: 1.25rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--surface);
}

.done {
  color: var(--right);
}
</style>
