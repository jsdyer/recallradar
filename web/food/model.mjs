// Compare the literal marks. Never infer a date, interval, allergen warning or safety decision.
export function digits(value) {
  return String(value || '').replace(/[\s-]/g, '');
}
export function validGTIN(value) {
  const gtin = digits(value);
  return /^(?:\d{8}|\d{12,14})$/.test(gtin) && !/^0+$/.test(gtin) &&
    [...gtin].reverse().reduce((sum, c, i) => sum + Number(c) * (i % 2 ? 3 : 1), 0) % 10 === 0;
}
export function sameNumber(a, b) {
  return validGTIN(a) && validGTIN(b) && digits(a).padStart(14, '0') === digits(b).padStart(14, '0');
}
export function missing(text) {
  return !text?.trim() || /^(?:none|aucun|n\/?a|not applicable|not available|nil|[-–])$/i.test(text.trim());
}
export function compareCode(codes, input) {
  if (missing(codes)) return 'missing';
  if (/^all (?:lots?|codes?|dates?|packages?|batches?)\b/i.test(codes.trim())) {
    return /^all (?:lots?|codes?|dates?|packages?|batches?)\.?$/i.test(codes.trim()) ? 'all' : 'conditional';
  }
  if (!input?.trim()) return 'empty';
  // Surrounding letters/digits must not be part of a longer code. Preserve punctuation.
  const clean = text => text.toUpperCase().replace(/\s+/g, ' ').trim();
  const part = clean(input);
  if (part.replace(/[^0-9A-Z]/g, '').length < 4) return 'short';
  const text = clean(codes);
  for (let pos = text.indexOf(part); pos >= 0; pos = text.indexOf(part, pos + 1)) {
    const left = text[pos - 1] || '', right = text[pos + part.length] || '';
    if (!/[\p{L}\p{N}]/u.test(left + right)) return 'found';
  }
  return 'different';
}
export const normalize = s => s.normalize('NFKD').toLowerCase()
  .replace(/[\p{M}’']/gu, '').replace(/[^\p{L}\d]+/gu, ' ').trim();
export const searchable = n => normalize([n.title, n.product, n.issue, n.id,
  ...(n.rows || []).flatMap(r => [r.brand, r.product, r.size, r.codes, r.upc, digits(r.upc)])].join(' '));
