import type { Result } from '../types'

export const RESULTS: { result: Result, label: string, symbol: string }[] = [
  { result: 'wrong', label: 'Didn’t know it', symbol: '✗' },
  { result: 'partial', label: 'Partially knew it', symbol: '~' },
  { result: 'right', label: 'Nailed it', symbol: '✓' },
]

/** The result for the whole question, from the mark given to each part. The backend works it out the same way. */
export function overallResult(marks: Result[], hintUsed = false): Result {
  // Needing help is not knowing it completely.
  if (marks.every(m => m === 'right')) return hintUsed ? 'partial' : 'right'
  if (marks.every(m => m === 'wrong')) return 'wrong'
  return 'partial'
}
