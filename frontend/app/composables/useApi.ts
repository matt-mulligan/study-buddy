import type { UseFetchOptions } from '#app'

/** Loads data from the backend, and goes to the login page if this device is logged out. */
export function useApi<T>(url: string | (() => string), options: UseFetchOptions<T> = {}) {
  const route = useRoute()
  const from = route.fullPath
  return useFetch(url, {
    ...options,
    lazy: true,
    onResponseError: async ({ response }) => {
      if (response.status === 401) await navigateTo({ path: '/login', query: from === '/' ? {} : { next: from } })
    },
  } as UseFetchOptions<T>)
}
