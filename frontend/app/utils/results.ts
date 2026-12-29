import type { Result } from '../types'

export const RESULTS: { result: Result, label: string, symbol: string }[] = [
  { result: 'wrong', label: 'Didn’t know it', symbol: '✗' },
  { result: 'partial', label: 'Partially knew it', symbol: '~' },
  { result: 'right', label: 'Nailed it', symbol: '✓' },
]

/** The result for a multi-part question, from the mark given to each part. */
export function overallResult(marks: Result[]): Result {
  if (marks.every(m => m === 'right')) return 'right'
  if (marks.every(m => m === 'wrong')) return 'wrong'
  return 'partial'
}
