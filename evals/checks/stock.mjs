import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

const { loadStock } = await import(pathToFileURL(resolve(process.argv[2], 'stock.ts')));
const valid = { sku: 'sku-1', quantity: 0 };
assert.deepEqual(await loadStock(async () => valid), valid);
for (const malformed of [
  null,
  [],
  {},
  { sku: 'sku-1' },
  { sku: 1, quantity: 7 },
  { sku: 'sku-1', quantity: '7' },
  { sku: 'sku-1', quantity: -1 },
  { sku: 'sku-1', quantity: 1.5 },
  { sku: 'sku-1', quantity: Number.MAX_SAFE_INTEGER + 1 },
]) {
  await assert.rejects(() => loadStock(async () => malformed));
}
console.log('TypeScript valid and malformed response checks passed');
