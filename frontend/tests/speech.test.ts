import { describe, expect, it } from 'vitest'
import { pickVoice } from '../app/utils/speech'

const voice = (lang: string, isDefault = false) => ({ lang, default: isDefault })

describe('pickVoice', () => {
  it('matches a plain language to a regional voice', () => {
    expect(pickVoice([voice('en-US', true), voice('de-DE')], 'de')?.lang).toBe('de-DE')
  })

  it('prefers the exact region, then the default voice', () => {
    const voices = [voice('en-US', true), voice('en-GB'), voice('en-AU')]
    expect(pickVoice(voices, 'en-AU')?.lang).toBe('en-AU')
    expect(pickVoice([voice('en-GB'), voice('en-US', true)], 'en')?.lang).toBe('en-US')
  })

  it('understands Android language codes', () => {
    expect(pickVoice([voice('de_DE')], 'de-DE')?.lang).toBe('de_DE')
  })

  it('never falls back to another language', () => {
    expect(pickVoice([voice('en-US', true)], 'de')).toBeUndefined()
  })
})
