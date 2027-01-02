import type { UseFetchOptions } from '#app'
import type { FetchContext, FetchError } from 'ofetch'

/** Goes to the login page if this device is logged out, and back here afterwards. */
function useLoginRedirect() {
  const from = useRoute().fullPath
  return async ({ response }: FetchContext) => {
    if (response?.status !== 401) return
    forgetAccount()
    await navigateTo({ path: '/login', query: from === '/' ? {} : { next: from } })
  }
}

/** Loads data from the backend for a page. */
export function useApi<T>(url: string | (() => string), options: UseFetchOptions<T> = {}) {
  return useFetch(url, { ...options, lazy: true, onResponseError: useLoginRedirect() } as UseFetchOptions<T>)
}

/** For requests made when something is clicked. */
export function useApiCall() {
  return $fetch.create({ onResponseError: useLoginRedirect() })
}

/** What to tell someone when a request fails. */
export function errorMessage(error: unknown): string {
  const detail = (error as FetchError).data?.detail
  return typeof detail === 'string' ? `${detail}.` : 'Something went wrong. Please try again.'
}
