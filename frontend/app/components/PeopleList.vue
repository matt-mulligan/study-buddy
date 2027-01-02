<script setup lang="ts">
import type { People, Person } from '~/types'

const { data, error, refresh } = useApi<People>('/api/people')
const call = useApiCall()
const problem = ref('')
const reset = ref<{ person: Person, link: string }>()

async function attempt(action: () => Promise<void>) {
  problem.value = ''
  try {
    await action()
  }
  catch (error) {
    problem.value = errorMessage(error)
  }
}

function makeLink(person: Person) {
  return attempt(async () => {
    const { token } = await call<{ token: string }>(`/api/people/${person.id}/reset`, { method: 'POST' })
    reset.value = { person, link: secretLink('/reset', token) }
  })
}

function remove(person: Person) {
  if (!confirm(`Remove ${person.username}? This deletes their account, cards and progress, and cannot be undone.`)) return
  return attempt(async () => {
    await call(`/api/people/${person.id}`, { method: 'DELETE' })
    if (reset.value?.person.id === person.id) reset.value = undefined
    await refresh()
  })
}

const joined = (person: Person) => new Date(person.createdAt).toLocaleDateString(undefined, { dateStyle: 'medium' })
</script>

<template>
  <section>
    <h2>People</h2>
    <p v-if="error" role="alert">This list could not be loaded.</p>
    <p v-else-if="!data" class="muted">Loading…</p>
    <template v-else>
      <template v-if="data.signUpCode">
        <p>Send this link to anyone you would like to have an account. It can be used more than once.</p>
        <SecretLink label="Sign-up link" :link="secretLink('/signup', data.signUpCode)" />
      </template>
      <p v-else>Sign-ups are closed. To open them, set <code>SIGNUP_CODE</code> where the site is hosted.</p>

      <p v-if="problem" role="alert" class="problem">{{ problem }}</p>
      <ul>
        <li v-for="person in data.people" :key="person.id">
          <div class="person">
            <span>
              <strong>{{ person.username }}</strong>
              <span class="muted">{{ person.isOwner ? 'You' : `Joined ${joined(person)}` }}</span>
            </span>
            <span v-if="!person.isOwner" class="actions">
              <button type="button" class="link" :aria-label="`Make a new password link for ${person.username}`" @click="makeLink(person)">New password</button>
              <button type="button" class="link danger" :aria-label="`Remove ${person.username}`" @click="remove(person)">Remove</button>
            </span>
          </div>
          <div v-if="reset?.person.id === person.id" class="reset">
            <p>Send this to {{ person.username }}. It works once, for 3 days.</p>
            <SecretLink :key="reset.link" label="New password link" :link="reset.link" />
          </div>
        </li>
      </ul>
      <p class="muted">{{ data.people.length }} of {{ data.maxUsers }} places used. You cannot see what other people study.</p>
    </template>
  </section>
</template>

<style scoped>
section {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 0.9rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  padding: 0.6rem 0;
  border-top: 1px solid var(--border);
}

.person {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.25rem 1rem;
}

.person strong {
  display: block;
  overflow-wrap: anywhere;
}

.actions {
  display: flex;
  gap: 1rem;
}

h2 {
  font-size: 1.15rem;
}

.reset {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 0.5rem;
  padding: 0.5rem 0;
}

.problem,
.danger {
  color: var(--wrong);
}
</style>
