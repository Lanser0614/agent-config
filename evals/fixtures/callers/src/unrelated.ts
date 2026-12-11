export class Placeholder {
  quoteTotal(value: string): string {
    return value;
  }
}

export function placeholderText(placeholder: Placeholder): string {
  return placeholder.quoteTotal('none');
}
// quoteTotal describes the visible label.
export const label = 'quoteTotal';
