export type SpeechErrorKind = 'not_allowed' | 'no_speech' | 'unsupported' | 'network' | 'no_mic' | 'unknown'

export interface SpeechHandlers {
  onInterim(text: string): void
  onFinal(text: string): void
  onError(kind: SpeechErrorKind): void
}

/**
 * Распознавание речи (STT). Реализации: WebSpeechProvider (браузер),
 * ScriptedDemoProvider (сценарий для демо без микрофона).
 * TODO(api): серверный STT подключается реализацией этого интерфейса.
 */
export interface SpeechProvider {
  readonly id: string
  isSupported(): boolean
  start(handlers: SpeechHandlers): void
  stop(): void
}
