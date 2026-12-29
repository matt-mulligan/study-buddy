import type { Question, Result } from '~/types'

export function useStudySession() {
  const state = ref(startStudy([]))
  const revealed = ref(false)

  const current = computed(() => state.value.queue[0]?.question)
  const finished = computed(() => state.value.total - state.value.queue.length)
  const total = computed(() => state.value.total)
  const counts = computed(() => countResults(state.value))

  function start(questions: Question[]) {
    state.value = startStudy(questions)
    revealed.value = false
  }

  function reveal() {
    if (current.value) revealed.value = true
  }

  function answer(result: Result) {
    if (!revealed.value) return
    state.value = answerCurrent(state.value, result)
    revealed.value = false
  }

  return { current, revealed, finished, total, counts, start, reveal, answer }
}
