import type { Question, Result } from '~/types'

export function useStudySession() {
  const state = ref(startStudy([]))
  const revealed = ref(false)
  /** The mark for each part of a multi-part question. */
  const marks = ref<(Result | null)[]>([])
  /** Goes up with every card shown, as the same card can come up twice in a row. */
  const turn = ref(0)

  const current = computed(() => state.value.queue[0]?.question)
  const finished = computed(() => state.value.total - state.value.queue.length)
  const total = computed(() => state.value.total)
  const counts = computed(() => countResults(state.value))
  const multiPart = computed(() => (current.value?.answers.length ?? 0) > 1)
  const allMarked = computed(() => marks.value.every(m => m !== null))

  function show(next: typeof state.value) {
    state.value = next
    revealed.value = false
    marks.value = current.value?.answers.map(() => null) ?? []
    turn.value++
  }

  function start(questions: Question[]) {
    show(startStudy(questions))
  }

  function reveal() {
    if (current.value) revealed.value = true
  }

  /** Gives one result for the whole card and moves on. */
  function answer(result: Result) {
    if (revealed.value) show(answerCurrent(state.value, result))
  }

  function mark(part: number, result: Result) {
    if (revealed.value && part in marks.value) marks.value[part] = result
  }

  /** Marks the first part that has no mark yet. */
  function markNext(result: Result) {
    mark(marks.value.indexOf(null), result)
  }

  function submitMarks() {
    if (allMarked.value) answer(overallResult(marks.value as Result[]))
  }

  return {
    current, revealed, finished, total, counts, turn, multiPart, marks, allMarked,
    start, reveal, answer, mark, markNext, submitMarks,
  }
}
