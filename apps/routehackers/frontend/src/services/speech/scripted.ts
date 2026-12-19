import type { SpeechHandlers, SpeechProvider } from './types'

/** «Проговаривает» заготовленную фразу по таймеру. Гарантирует демо без микрофона. */
export class ScriptedDemoProvider implements SpeechProvider {
  readonly id = 'scripted-demo'
  private timer: ReturnType<typeof setInterval> | null = null
  private handlers: SpeechHandlers | null = null
  private spoken = ''

  constructor(
    private phrase: string,
    private readonly wordMs = 210,
  ) {}

  /** Сменить фразу демо (по персоне). */
  setPhrase(phrase: string): void {
    this.phrase = phrase
  }

  isSupported(): boolean {
    return true
  }

  start(h: SpeechHandlers): void {
    this.clear()
    this.handlers = h
    const words = this.phrase.split(' ')
    let i = 0
    this.timer = setInterval(() => {
      i += 1
      this.spoken = words.slice(0, i).join(' ')
      h.onInterim(this.spoken)
      if (i >= words.length) this.finish()
    }, this.wordMs)
  }

  stop(): void {
    this.finish()
  }

  private finish(): void {
    const h = this.handlers
    const text = this.spoken
    this.clear()
    if (!h) return
    if (text) h.onFinal(text)
    else h.onError('no_speech')
  }

  private clear(): void {
    if (this.timer) clearInterval(this.timer)
    this.timer = null
    this.handlers = null
    this.spoken = ''
  }
}
