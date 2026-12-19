import type { SpeechHandlers, SpeechProvider } from './types'

interface RecResult {
  readonly isFinal: boolean
  readonly length: number
  readonly [index: number]: { readonly transcript: string }
}
interface RecEvent {
  readonly results: ArrayLike<RecResult>
}
interface RecErrorEvent {
  readonly error: string
}
interface Recognition {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult: ((e: RecEvent) => void) | null
  onerror: ((e: RecErrorEvent) => void) | null
  onend: (() => void) | null
  start(): void
  stop(): void
  abort(): void
}
type RecognitionCtor = new () => Recognition

function getCtor(): RecognitionCtor | undefined {
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor
    webkitSpeechRecognition?: RecognitionCtor
  }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

/** Web Speech API: ru-RU, промежуточные результаты — теги появляются во время речи. */
export class WebSpeechProvider implements SpeechProvider {
  readonly id = 'web-speech'
  private rec: Recognition | null = null

  isSupported(): boolean {
    return getCtor() !== undefined
  }

  start(h: SpeechHandlers): void {
    const Ctor = getCtor()
    if (!Ctor) {
      h.onError('unsupported')
      return
    }
    this.rec?.abort()
    const rec = new Ctor()
    this.rec = rec
    rec.lang = 'ru-RU'
    rec.interimResults = true
    rec.continuous = true
    let transcript = ''
    let failed = false
    rec.onresult = (e) => {
      let text = ''
      for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript
      transcript = text.trim()
      h.onInterim(transcript)
    }
    rec.onerror = (e) => {
      failed = true
      console.warn('speech recognition error:', e.error)
      h.onError(
        e.error === 'not-allowed' || e.error === 'service-not-allowed' ? 'not_allowed' : e.error === 'no-speech' ? 'no_speech' : e.error === 'network' ? 'network' : e.error === 'audio-capture' ? 'no_mic' : 'unknown',
      )
    }
    rec.onend = () => {
      if (failed) return
      if (transcript) h.onFinal(transcript)
      else h.onError('no_speech')
    }
    rec.start()
  }

  stop(): void {
    this.rec?.stop()
  }
}
