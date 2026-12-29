import { expect, it } from 'vitest'
import { safePath } from '../app/utils/safePath'

it.each([
  ['/study/german-basics?section=verbs/sports', '/study/german-basics?section=verbs/sports'],
  ['https://example.com', '/'],
  ['//example.com', '/'],
  ['/\\example.com', '/'],
  ['/login?next=/', '/'],
  [undefined, '/'],
  [['/a', '/b'], '/'],
])('%j goes to %s', (next, expected) => {
  expect(safePath(next)).toBe(expected)
})
