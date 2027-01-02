import { expect, it } from 'vitest'
import { overallResult } from '../app/utils/results'

it.each([
  [['right', 'right', 'right'], 'right'],
  [['wrong', 'wrong'], 'wrong'],
  [['right', 'wrong', 'right'], 'partial'],
  [['partial', 'partial'], 'partial'],
  [['wrong', 'partial'], 'partial'],
] as const)('%j is %s overall', (marks, expected) => {
  expect(overallResult([...marks])).toBe(expected)
  expect(overallResult([...marks], true)).toBe(expected === 'right' ? 'partial' : expected)
})
