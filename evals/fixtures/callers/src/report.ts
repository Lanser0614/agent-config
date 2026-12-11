import { Quote } from './quotes';

export function report(quote: Quote, cents: number): number {
  return quote.quoteTotal(cents);
}
