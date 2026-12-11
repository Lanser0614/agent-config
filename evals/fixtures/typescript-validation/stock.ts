export type Stock = { sku: string; quantity: number };

export async function loadStock(fetchStock: () => Promise<unknown>): Promise<Stock> {
  return (await fetchStock()) as Stock;
}
