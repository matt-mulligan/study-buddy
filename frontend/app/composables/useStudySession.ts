import type { Question, Result } from '~/types'

interface Recorder {
  /** Saves an answer, with one mark for each part. Gives the id needed to undo it. */
  save: (question: Question, marks: Result[], durationMs: number, hintUsed: boolean) => string
  undo: (id: string) => void
}

export function useStudySession(recorder: Recorder) {
  const state = ref(startStudy([]))
  const revealed = ref(false)
  /** Whether the hint has been shown for this card. */
  const hintUsed = ref(false)
  /** The mark for each part of a multi-part question. */
  const marks = ref<(Result | null)[]>([])
  /** Goes up with every card shown, as the same card can come up twice in a row. */
  const turn = ref(0)
  /** What to go back to if the last answer is undone. */
  const last = shallowRef<{ id: string, state: typeof state.value, marks: (Result | null)[], hintUsed: boolean }>()
  let shownAt = 0

  const current = computed(() => state.value.queue[0]?.question)
  const finished = computed(() => state.value.total - state.value.queue.length)
  const total = computed(() => state.value.total)
  const counts = computed(() => countResults(state.value))
  const multiPart = computed(() => (current.value?.answers.length ?? 0) > 1)
  const allMarked = computed(() => marks.value.every(m => m !== null))
  const canUndo = computed(() => last.value !== undefined)

  function show(next: typeof state.value) {
    state.value = next
    revealed.value = false
    hintUsed.value = false
    marks.value = current.value?.answers.map(() => null) ?? []
    turn.value++
    shownAt = Date.now()
  }

  function start(questions: Question[]) {
    last.value = undefined
    show(startStudy(questions))
  }

  function reveal() {
    if (current.value) revealed.value = true
  }

  function showHint() {
    if (!revealed.value && current.value?.hint.length) hintUsed.value = true
  }

  function record(given: Result[]) {
    const question = current.value
    if (!question || !revealed.value) return
    const durationMs = Math.min(Math.max(Date.now() - shownAt, 0), 86_400_000)
    const id = recorder.save(question, given, durationMs, hintUsed.value)
    last.value = { id, state: state.value, marks: marks.value, hintUsed: hintUsed.value }
    show(answerCurrent(state.value, overallResult(given, hintUsed.value)))
  }

  /** Gives one result for the whole card and moves on. */
  function answer(result: Result) {
    // One answer cannot be nailed with help. Parts still can, as their marks show what was known.
    if (hintUsed.value && result === 'right' && !multiPart.value) return
    record(marks.value.map(() => result))
  }

  /** Takes back the last answer, and shows that card's answer again. */
  function undo() {
    if (!last.value) return
    const { id, state: before, marks: given, hintUsed: helped } = last.value
    last.value = undefined
    recorder.undo(id)
    show(before)
    revealed.value = true
    hintUsed.value = helped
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
    current, revealed, hintUsed, finished, total, counts, turn, multiPart, marks, allMarked, canUndo,
    start, reveal, showHint, answer, undo, mark, markNext, submitMarks,
  }
}
