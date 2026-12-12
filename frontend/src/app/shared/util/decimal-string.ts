/**
 * Money helpers on decimal strings using BigInt paise. No floating point is ever involved
 * (NFR-01, BR-13).
 */

const DECIMAL_PATTERN = /^(-?)(\d+)(?:\.(\d+))?$/;

export interface ParsedDecimal {
  negative: boolean;
  whole: string;
  fraction: string;
}

/** Splits a plain decimal string; returns null for anything else (exponents, commas, ...). */
export function parseDecimal(value: string): ParsedDecimal | null {
  const match = DECIMAL_PATTERN.exec(value.trim());
  if (match === null) {
    return null;
  }
  return { negative: match[1] === '-', whole: match[2] ?? '0', fraction: match[3] ?? '' };
}

/** True when value is a non-negative decimal string with at most maxDecimals fraction digits. */
export function isDecimalString(value: string, maxDecimals = 2): boolean {
  const parsed = parseDecimal(value);
  return parsed !== null && !parsed.negative && parsed.fraction.length <= maxDecimals;
}

/** Converts a decimal string to integer paise, rounding half up (away from zero) at 2 dp. */
export function toPaise(value: string): bigint | null {
  const parsed = parseDecimal(value);
  if (parsed === null) {
    return null;
  }
  const fraction = parsed.fraction.padEnd(3, '0');
  let paise = BigInt(parsed.whole) * 100n + BigInt(fraction.slice(0, 2));
  if (fraction.slice(2).charCodeAt(0) >= 53) {
    paise += 1n;
  }
  return parsed.negative ? -paise : paise;
}

/** Formats integer paise as a decimal string with exactly 2 dp. */
export function fromPaise(paise: bigint): string {
  const negative = paise < 0n;
  const abs = negative ? -paise : paise;
  const whole = abs / 100n;
  const fraction = (abs % 100n).toString().padStart(2, '0');
  return `${negative ? '-' : ''}${whole.toString()}.${fraction}`;
}

/** Normalises a decimal string to exactly 2 dp ('999.5' -> '999.50'); null when invalid. */
export function normalizeDecimal(value: string): string | null {
  const paise = toPaise(value);
  return paise === null ? null : fromPaise(paise);
}

/** Compares two decimal strings: -1, 0 or 1; null when either is invalid. */
export function compareDecimal(a: string, b: string): -1 | 0 | 1 | null {
  const left = toPaise(a);
  const right = toPaise(b);
  if (left === null || right === null) {
    return null;
  }
  if (left === right) {
    return 0;
  }
  return left < right ? -1 : 1;
}

/** Adds two decimal strings; null when either is invalid. */
export function addDecimal(a: string, b: string): string | null {
  const left = toPaise(a);
  const right = toPaise(b);
  return left === null || right === null ? null : fromPaise(left + right);
}
