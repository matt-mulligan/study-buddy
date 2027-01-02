import { expect, it } from 'vitest'
import { checkTyped, mistakes } from '../app/utils/typedAnswer'

it.each([
  ['Mädchen', 'Mädchen', 'right'],
  ['mädchen', 'Mädchen', 'right'],
  ['  mädchen. ', 'Mädchen', 'right'],
  ['Ma\u0308dchen', 'Mädchen', 'right'],
  ['in  the   house', 'in the house', 'right'],
  ['it’s', 'it\'s', 'right'],
  ['?', '?', 'right'],
  ['Madchen', 'Mädchen', 'partial'],
  ['Mädchn', 'Mädchen', 'partial'],
  ['Madchn', 'Mädchen', 'partial'],
  ['Mädhcen', 'Mädchen', 'partial'],
  ['Strasse', 'Straße', 'partial'],
  ['ol', 'Öl', 'partial'],
  ['El', 'Ei', 'wrong'],
  ['Schmettrlig', 'Schmetterling', 'partial'],
  ['Schmttrlig', 'Schmetterling', 'wrong'],
  ['Junge', 'Mädchen', 'wrong'],
  ['', 'Mädchen', 'wrong'],
  ['   ', 'Mädchen', 'wrong'],
  ['...', 'Mädchen', 'wrong'],
  ['1945', '1946', 'wrong'],
  ['8 May 1954', '8 May 1945', 'wrong'],
])('"%s" for "%s" is %s', (typed, answer, expected) => {
  expect(checkTyped(typed, { accepted: [answer], caseSensitive: false })).toBe(expected)
})

it('can be strict about capitals', () => {
  const typing = { accepted: ['Hund'], caseSensitive: true }
  expect(checkTyped('Hund', typing)).toBe('right')
  expect(checkTyped('hund', typing)).toBe('partial')
})

it('accepts any of several answers', () => {
  const typing = { accepted: ['to run', 'to walk'], caseSensitive: false }
  expect(checkTyped('to walk', typing)).toBe('right')
  expect(checkTyped('to wak', typing)).toBe('partial')
  expect(checkTyped('to swim', typing)).toBe('wrong')
})

it.each([['abc', 'abc', 0], ['abc', 'acb', 1], ['abc', 'ab', 1], ['abc', 'abxc', 1], ['', 'abc', 3], ['kitten', 'sitting', 3]])(
  '%s to %s takes %i', (a, b, expected) => expect(mistakes(a, b)).toBe(expected),
)
