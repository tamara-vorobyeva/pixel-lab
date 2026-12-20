import type { AvailabilityChecker, PriceCheck } from './types'

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(new DOMException('Aborted', 'AbortError'))
    const t = setTimeout(resolve, ms)
    signal.addEventListener(
      'abort',
      () => {
        clearTimeout(t)
        reject(new DOMException('Aborted', 'AbortError'))
      },
      { once: true },
    )
  })
}

/** Демо-проверка перед оплатой: первая проверка в сессии «меняет цену». Цены, наличие и оплата — демо (R-05). */
export class DemoAvailabilityChecker implements AvailabilityChecker {
  async verify(_hotelId: string, basePrice: number, attempt: number, signal: AbortSignal): Promise<PriceCheck> {
    await sleep(1000, signal)
    if (attempt === 0) {
      return { priceChanged: true, oldPrice: basePrice, newPrice: Math.round((basePrice * 1.08) / 100) * 100 }
    }
    return { priceChanged: false, oldPrice: basePrice, newPrice: basePrice }
  }
}
