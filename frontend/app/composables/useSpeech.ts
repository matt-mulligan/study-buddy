import type { Phrase } from '~/types'

const AUTO_READ_KEY = 'study-buddy:auto-read'

// Reading storage can fail, for example when cookies are blocked.
function loadAutoRead() {
  try {
    return localStorage.getItem(AUTO_READ_KEY) === 'on'
  }
  catch {
    return false
  }
}

function saveAutoRead(on: boolean) {
  try {
    localStorage.setItem(AUTO_READ_KEY, on ? 'on' : 'off')
  }
  catch {
    // It still works until the page is closed.
  }
}

/** Reads text aloud using the voices on this device. */
export function useSpeech() {
  const synth = window.speechSynthesis as SpeechSynthesis | undefined
  const voices = shallowRef<SpeechSynthesisVoice[]>([])
  const autoRead = ref(loadAutoRead())
  // Browsers may drop speech that nothing refers to, so keep hold of it.
  let speaking: SpeechSynthesisUtterance[] = []

  const loadVoices = () => voices.value = synth?.getVoices() ?? []
  const available = computed(() => voices.value.length > 0)

  function canSpeak(phrases: Phrase[]) {
    return phrases.length > 0 && phrases.every(p => pickVoice(voices.value, p.lang))
  }

  function stop() {
    speaking = []
    if (synth?.speaking || synth?.pending) synth.cancel()
  }

  /** Reads each group in turn, leaving out any that has no voice for its language. */
  function speak(...groups: Phrase[][]) {
    stop()
    if (!synth) return
    speaking = groups.filter(canSpeak).flat().map((phrase) => {
      const utterance = new SpeechSynthesisUtterance(phrase.text)
      const voice = pickVoice(voices.value, phrase.lang)!
      utterance.voice = voice
      utterance.lang = voice.lang.replace('_', '-')
      return utterance
    })
    speaking.forEach(utterance => synth.speak(utterance))
  }

  watch(autoRead, saveAutoRead)

  onMounted(() => {
    loadVoices()
    // Some browsers only list their voices a moment after the page opens.
    synth?.addEventListener?.('voiceschanged', loadVoices)
  })
  onBeforeUnmount(() => {
    synth?.removeEventListener?.('voiceschanged', loadVoices)
    stop()
  })

  return { available, autoRead, canSpeak, speak, stop }
}
