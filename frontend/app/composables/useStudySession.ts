import type { Question, Result } from '~/types'

export interface Given {
  marks: Result[]
  durationMs: number
  hintUsed: boolean
  /** What was typed or chosen. */
  response?: string
}

interface Recorder {
  /** Saves an answer, with one mark for each part. Gives the id needed to undo it. */
  save: (question: Question, answer: Given) => string
  undo: (id: string) => void
}

export function useStudySession(recorder: Recorder) {
  const state = ref(startStudy([]))
  const revealed = ref(false)
  /** Whether the hint has been shown for this card. */
  const hintUsed = ref(false)
  /** What was typed or chosen, once it has been checked. */
  const response = ref<string>()
  /** The mark for each part of a multi-part question. */
  const marks = ref<(Result | null)[]>([])
  /** Goes up with every card shown, as the same card can come up twice in a row. */
  const turn = ref(0)
  /** What to go back to if the last answer is undone. */
  const last = shallowRef<{ id: string, state: typeof state.value, marks: (Result | null)[], hintUsed: boolean, response?: string }>()
  let shownAt = 0

  const current = computed(() => state.value.queue[0]?.question)
  const finished = computed(() => state.value.total - state.value.queue.length)
  const total = computed(() => state.value.total)
  const counts = computed(() => countResults(state.value))
  const multiPart = computed(() => (current.value?.answers.length ?? 0) > 1)
  const allMarked = computed(() => marks.value.every(m => m !== null))
  const isChoice = computed(() => current.value?.type === 'choice')
  const choiceMade = computed(() => isChoice.value && revealed.value)
  const canUndo = computed(() => last.value !== undefined || choiceMade.value)
  /** What the app makes of the answer. Flip cards are for the person to judge. */
  const suggested = computed<Result | undefined>(() => {
    const question = current.value
    if (!question || response.value === undefined) return
    const result = question.typing
      ? checkTyped(response.value, question.typing)
      : response.value === question.answers[0]!.text ? 'right' : 'wrong'
    return overallResult([result], hintUsed.value)
  })

  function show(next: typeof state.value) {
    state.value = next
    revealed.value = false
    hintUsed.value = false
    response.value = undefined
    marks.value = current.value?.answers.map(() => null) ?? []
    turn.value++
    shownAt = Date.now()
  }

  function start(questions: Question[]) {
    last.value = undefined
    show(startStudy(questions))
  }

  function reveal() {
    if (current.value?.type === 'flip') revealed.value = true
  }

  /** Checks what was typed or chosen, and shows the right answer. */
  function respond(text: string) {
    if (!current.value || revealed.value || current.value.type === 'flip') return
    response.value = text
    revealed.value = true
  }

  /** Moves on from a multiple choice question. */
  function continueOn(guessed = false) {
    if (!choiceMade.value || !suggested.value) return
    record([guessed && suggested.value === 'right' ? 'partial' : suggested.value])
  }

  function showHint() {
    if (!revealed.value && current.value?.hint.length) hintUsed.value = true
  }

  function record(given: Result[]) {
    const question = current.value
    if (!question || !revealed.value) return
    const durationMs = Math.min(Math.max(Date.now() - shownAt, 0), 86_400_000)
    const extra = { hintUsed: hintUsed.value, response: response.value }
    const id = recorder.save(question, { marks: given, durationMs, ...extra })
    last.value = { id, state: state.value, marks: marks.value, ...extra }
    show(answerCurrent(state.value, overallResult(given, hintUsed.value)))
  }

  /** Gives one result for the whole card and moves on. */
  function answer(result: Result) {
    // One answer cannot be nailed with help. Parts still can, as their marks show what was known.
    if (hintUsed.value && result === 'right' && !multiPart.value) return
    record(marks.value.map(() => result))
  }

  /** Takes back the last answer, to mark it again. Multiple choice can be chosen again. */
  function undo() {
    if (choiceMade.value) {
      revealed.value = false
      response.value = undefined
      return
    }
    if (!last.value) return
    const { id, state: before, marks: given, hintUsed: helped, response: text } = last.value
    last.value = undefined
    recorder.undo(id)
    show(before)
    hintUsed.value = helped
    if (isChoice.value) return
    revealed.value = true
    response.value = text
    marks.value = given
  }

  function mark(part: number, result: Result) {
    if (revealed.value && part in marks.value) marks.value[part] = result
  }

  /** Marks the first part that has no mark yet. */
  function markNext(result: Result) {
    mark(marks.value.indexOf(null), result)
  }

  function submitMarks() {
    if (allMarked.value) record(marks.value as Result[])
  }

  return {
    current, revealed, hintUsed, finished, total, counts, turn, multiPart, marks, allMarked, canUndo, response, suggested,
    start, reveal, showHint, respond, continueOn, answer, undo, mark, markNext, submitMarks,
  }
}
