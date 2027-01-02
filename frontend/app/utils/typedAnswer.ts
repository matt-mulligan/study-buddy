import type { Result, Typing } from '../types'

/** Spaces, quote styles and closing punctuation do not matter. */
function tidy(text: string): string {
  const clean = text.normalize('NFC').replace(/[‘’ʼ]/g, '\'').replace(/[“”„]/g, '"').replace(/\s+/g, ' ').trim()
  return clean.replace(/[\s.!?…]+$/, '') || clean
}

/** Without accents. Some letters are not written as a letter and an accent, so they are listed. */
function plain(text: string): string {
  return text.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '')
    .replace(/ß/g, 'ss').replace(/æ/g, 'ae').replace(/œ/g, 'oe').replace(/ø/g, 'o').replace(/ł/g, 'l')
}

const digits = (text: string) => text.replace(/\D/g, '')

/** How many letters are wrong, missing, extra or swapped with their neighbour. */
export function mistakes(a: string, b: string): number {
  const from = [...a]
  const to = [...b]
  const rows = [Array.from({ length: to.length + 1 }, (_, j) => j)]
  for (let i = 1; i <= from.length; i++) {
    const row = [i]
    for (let j = 1; j <= to.length; j++) {
      const same = from[i - 1] === to[j - 1]
      let least = Math.min(rows[i - 1]![j]! + 1, row[j - 1]! + 1, rows[i - 1]![j - 1]! + (same ? 0 : 1))
      if (i > 1 && j > 1 && from[i - 1] === to[j - 2] && from[i - 2] === to[j - 1]) {
        least = Math.min(least, rows[i - 2]![j - 2]! + 1)
      }
      row.push(least)
    }
    rows.push(row)
  }
  return rows[from.length]![to.length]!
}

function allowed(answer: string): number {
  const length = [...answer].length
  return length <= 3 ? 0 : length < 8 ? 1 : 2
}

function isNear(typed: string, answer: string): boolean {
  const [a, b] = [plain(typed), plain(answer)]
  // Also covers wrong capitals. 1945 is not nearly 1946.
  return a === b || (digits(a) === digits(b) && mistakes(a, b) <= allowed(b))
}

/** What the app suggests for a typed answer. */
export function checkTyped(response: string, { accepted, caseSensitive }: Pick<Typing, 'accepted' | 'caseSensitive'>): Result {
  const typed = tidy(response)
  if (!typed) return 'wrong'
  const exact = (text: string) => caseSensitive ? text : text.toLowerCase()
  const answers = accepted.map(tidy)
  if (answers.some(answer => exact(answer) === exact(typed))) return 'right'
  return answers.some(answer => isNear(typed, answer)) ? 'partial' : 'wrong'
}
