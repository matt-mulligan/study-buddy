import type { Question, Result } from '../types'

/** How many other questions come before a wrong one returns. */
export const WRONG_GAP = 5

interface Entry {
  question: Question
  /** True when this is the one extra go after a partial answer. */
  extraGo: boolean
}

export interface StudyState {
  /** Questions still to come. The first is the current one. */
  queue: Entry[]
  total: number
  /** The first result for each question, by id. */
  firstResults: Record<string, Result>
}

export function startStudy(questions: Question[]): StudyState {
  return {
    queue: questions.map(question => ({ question, extraGo: false })),
    total: questions.length,
    firstResults: {},
  }
}

export function answerCurrent(state: StudyState, result: Result): StudyState {
  const [current, ...queue] = state.queue
  if (!current) return state

  const { question, extraGo } = current
  if (result === 'wrong') {
    queue.splice(WRONG_GAP, 0, { question, extraGo: false })
  }
  else if (result === 'partial' && !extraGo) {
    queue.push({ question, extraGo: true })
  }

  return {
    ...state,
    queue,
    firstResults: { [question.id]: result, ...state.firstResults },
  }
}

export function countResults(state: StudyState): Record<Result, number> {
  const counts = { wrong: 0, partial: 0, right: 0 }
  for (const result of Object.values(state.firstResults)) counts[result]++
  return counts
}
