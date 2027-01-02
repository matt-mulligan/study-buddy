import type { Waiting } from '../types'

/** Such as "12 due · 8 new", or when there will next be something to study. */
export function describeWaiting({ due, new: fresh, nextDueInDays }: Waiting): string {
  const parts = [due && `${due} due`, fresh && `${fresh} new`].filter(Boolean)
  if (parts.length) return parts.join(' · ')
  if (nextDueInDays === null) return ''
  return nextDueInDays <= 1 ? 'Next due tomorrow' : `Next due in ${nextDueInDays} days`
}
