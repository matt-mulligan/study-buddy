type VoiceInfo = Pick<SpeechSynthesisVoice, 'lang' | 'default'>

/** Android reports de_DE where other systems report de-DE. */
const normalise = (lang: string) => lang.toLowerCase().replace('_', '-')

/** The best voice for a language, or undefined rather than one for another language. */
export function pickVoice<V extends VoiceInfo>(voices: V[], lang: string): V | undefined {
  const wanted = normalise(lang)
  const base = wanted.split('-')[0]
  const exact = voices.filter(v => normalise(v.lang) === wanted)
  const related = voices.filter(v => normalise(v.lang).split('-')[0] === base)
  return exact.find(v => v.default) ?? exact[0] ?? related.find(v => v.default) ?? related[0]
}
