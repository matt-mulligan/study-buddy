import { expect, it } from 'vitest'
import { parseBatchSize } from '../app/utils/batchSize'
import { describeWaiting } from '../app/utils/waiting'

it.each([
  [{ due: 12, new: 8, nextDueInDays: 1 }, '12 due · 8 new'],
  [{ due: 0, new: 8, nextDueInDays: null }, '8 new'],
  [{ due: 3, new: 0, nextDueInDays: 4 }, '3 due'],
  [{ due: 0, new: 0, nextDueInDays: 1 }, 'Next due tomorrow'],
  [{ due: 0, new: 0, nextDueInDays: 5 }, 'Next due in 5 days'],
  [{ due: 0, new: 0, nextDueInDays: null }, ''],
])('%j reads "%s"', (waiting, expected) => {
  expect(describeWaiting(waiting)).toBe(expected)
})

it.each([
  ['35', 35], ['500', 500], ['501', null], ['0', null], ['-5', null], ['2.5', null], ['', null], [' ', null], ['x', null], [null, null],
])('batch size %j gives %j', (value, expected) => {
  expect(parseBatchSize(value, 500)).toBe(expected)
})
