/** Settings kept on this device. Storage can fail, for example when cookies are blocked. */
export const deviceStore = {
  get(key: string): string | null {
    try {
      return localStorage.getItem(`study-buddy:${key}`)
    }
    catch {
      return null
    }
  },
  /** False if it could not be kept. It still applies until the page is closed. */
  set(key: string, value: string): boolean {
    try {
      localStorage.setItem(`study-buddy:${key}`, value)
      return true
    }
    catch {
      return false
    }
  },
}
