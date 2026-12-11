export class Quote {
  quoteTotal(cents: number): number {
    return cents;
  }

  estimate(cents: number): number {
    return this.quoteTotal(cents);
  }
}
