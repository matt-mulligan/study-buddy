import type { FetchError } from 'ofetch'
import { account, loadAccount } from './useAccount'
import type { Job, Outcome } from '~/utils/outbox'

/** Seconds between tries. The last one repeats. */
const DELAYS = [2, 5, 15, 30]

/** True when answers are waiting because sending them failed. */
const unsent = ref(0)
/** Set when the backend turned an answer down for good. */
const refused = ref('')
const loggedOut = ref(false)

let failures = 0
let timer: ReturnType<typeof setTimeout> | undefined

async function send(job: Job): Promise<Outcome> {
  try {
    const options = { timeout: 20_000, retry: 0, keepalive: true } as const
    if (job.kind === 'undo') {
      await $fetch<unknown>(`/api/attempts/${job.id}`, { ...options, method: 'DELETE', query: { user: job.user } })
    }
    else {
      const secondsAgo = Math.max(0, (Date.now() - job.givenAt) / 1000)
      await $fetch<unknown>('/api/attempts', { ...options, method: 'POST', body: { ...job.answer, id: job.id, user: job.user, secondsAgo } })
    }
    return 'sent'
  }
  catch (error) {
    const status = (error as FetchError).statusCode
    loggedOut.value = status === 401
    const outcome = failure(status)
    if (outcome === 'refused') refused.value = `An answer could not be saved. ${errorMessage(error)}`
    return outcome
  }
}

/** Answers from before there were accounts are the owner's, who was the only person then. */
function isMine(job: Job) {
  return job.user ? job.user === account.value?.id : Boolean(account.value?.isOwner)
}

const outbox = createOutbox(deviceStore, isMine, send, (waiting) => {
  if (!waiting || unsent.value) unsent.value = waiting
})

/** Finds out who is logged in, to know whose answers to send. */
async function knowAccount(): Promise<boolean> {
  try {
    await loadAccount()
    return true
  }
  catch (error) {
    loggedOut.value = (error as FetchError).statusCode === 401
    return false
  }
}

/** Sends what is waiting, and keeps trying if that fails. */
async function flush(): Promise<boolean> {
  clearTimeout(timer)
  if (outbox.isEmpty()) return true
  const done = await knowAccount() && await outbox.flush()
  clearTimeout(timer)
  if (done) {
    failures = 0
    unsent.value = 0
  }
  else {
    unsent.value = outbox.waiting()
    // Logging in again brings the next try.
    if (!loggedOut.value) timer = setTimeout(flush, DELAYS[Math.min(failures++, DELAYS.length - 1)]! * 1000)
  }
  return done
}

// Phones pause timers in the background, so also try when the connection or the app comes back.
window.addEventListener('online', () => void flush())
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && outbox.waiting()) void flush()
})

/** Saves answers in the background. Shared by every page. */
export function useOutbox() {
  return {
    unsent: readonly(unsent),
    refused,
    loggedOut,
    flush,
    save(answer: Extract<Job, { kind: 'answer' }>['answer']): string {
      const id = newId()
      outbox.add({ kind: 'answer', user: account.value?.id, id, givenAt: Date.now(), answer })
      void flush()
      return id
    },
    undo(id: string) {
      outbox.add({ kind: 'undo', user: account.value?.id, id })
      void flush()
    },
  }
}

/** Like crypto.randomUUID, which browsers only offer on https and localhost. */
function newId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6]! & 0x0F) | 0x40
  bytes[8] = (bytes[8]! & 0x3F) | 0x80
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, '$1-$2-$3-$4-$5')
}
