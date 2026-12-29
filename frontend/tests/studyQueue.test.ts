import { describe, expect, it } from 'vitest'
import type { Question, Result } from '../app/types'
import { answerCurrent, countResults, startStudy } from '../app/utils/studyQueue'

const questions = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ id: `q${i}` }) as Question)

const play = (n: number, results: Result[]) =>
  results.reduce(answerCurrent, startStudy(questions(n)))

const ids = (state: ReturnType<typeof play>) => state.queue.map(e => e.question.id)

describe('study queue', () => {
  it('finishes a card that was right', () => {
    expect(ids(play(3, ['right']))).toEqual(['q1', 'q2'])
  })

  it('brings a wrong card back after five others', () => {
    expect(ids(play(8, ['wrong']))).toEqual(['q1', 'q2', 'q3', 'q4', 'q5', 'q0', 'q6', 'q7'])
  })

  it('brings a wrong card back at the end when fewer remain', () => {
    expect(ids(play(3, ['wrong']))).toEqual(['q1', 'q2', 'q0'])
  })

  it('gives a partial card one extra go at the end', () => {
    expect(ids(play(8, ['partial'])).at(-1)).toBe('q0')
    expect(ids(play(1, ['partial', 'partial']))).toEqual([])
  })

  it('keeps bringing a card back while it is wrong', () => {
    expect(ids(play(1, ['wrong', 'wrong', 'partial', 'wrong']))).toEqual(['q0'])
  })

  it('counts only the first result for each card', () => {
    const state = play(2, ['wrong', 'right', 'right'])
    expect(state.queue).toEqual([])
    expect(countResults(state)).toEqual({ wrong: 1, partial: 0, right: 1 })
  })

  it('ignores answers once finished', () => {
    const done = play(1, ['right'])
    expect(answerCurrent(done, 'wrong')).toBe(done)
  })
})
