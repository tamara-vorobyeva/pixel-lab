import type { Persona } from '../../domain/types'

export const PERSONA_LABEL: Record<Persona, string> = {
  business: 'Бизнес',
  family: 'Семья',
  solo: 'Соло',
}

/** Тексты стартового экрана по персоне. Веса персон считает сервер (registry/personas), здесь только копирайт. */
export interface PersonaCopy {
  title: string
  lead: string
  example: string
}

export const PERSONA_COPY: Record<Persona, PersonaCopy> = {
  business: {
    title: 'Командировка без хлопот',
    lead: 'Найду отели в центре Берлина и объясню выбор.',
    example: 'Командировка на следующую неделю, тихо, рядом офис, обязательно шумоизоляция, до 15000 руб',
  },
  family: {
    title: 'Путешествуем всей семьей!',
    lead: 'Найду отели в центре Берлина и объясню выбор.',
    example: 'Мы с детьми на выходные, парк рядом, тихо, до 12000 руб',
  },
  solo: {
    title: 'Сбежать от рутины на пару дней',
    lead: 'Найду отели в центре Берлина и объясню выбор.',
    example: 'Отель на выходные на 1 человека, тихо, рядом парк и метро, до 12000 руб',
  },
}
