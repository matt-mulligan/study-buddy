/** Reads a code or token from after the # in a link, and takes it out of the address bar. */
export function takeLinkSecret(): string {
  const secret = decodeURIComponent(window.location.hash.slice(1))
  if (secret) window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search)
  return secret
}

/** Anything after the # stays in the browser, so it is not kept in any server's logs. */
export function secretLink(page: string, secret: string): string {
  return `${window.location.origin}${page}#${encodeURIComponent(secret)}`
}
