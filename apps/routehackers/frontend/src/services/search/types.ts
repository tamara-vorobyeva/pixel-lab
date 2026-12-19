export interface PriceCheck {
  priceChanged: boolean
  oldPrice: number
  newPrice: number
}

/**
 * Повторная проверка цены и наличия перед оплатой.
 * TODO(api): вызывает систему бронирования. AI не считает цену сам. Сейчас — демо.
 */
export interface AvailabilityChecker {
  verify(hotelId: string, basePrice: number, attempt: number, signal: AbortSignal): Promise<PriceCheck>
}
