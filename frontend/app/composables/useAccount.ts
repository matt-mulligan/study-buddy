import type { Account } from '~/types'

/** Who is logged in, once that is known. Shared by every page. */
export const account = ref<Account>()
let loading: Promise<Account> | undefined

/** Asks the backend once, and remembers. Fails if nobody is logged in. */
export async function loadAccount(): Promise<Account> {
  if (account.value) return account.value
  loading ??= $fetch<Account>('/api/account').finally(() => loading = undefined)
  return account.value = await loading
}

/** Call this whenever someone logs in or out. */
export function forgetAccount() {
  account.value = undefined
}
