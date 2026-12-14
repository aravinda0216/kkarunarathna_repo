import type { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';
import { compareDecimal, parseDecimal } from '../util/decimal-string';

function textOf(control: AbstractControl): string | null {
  const value: unknown = control.value;
  if (value === null || value === undefined || value === '') {
    return null;
  }
  return typeof value === 'string' ? value : String(value);
}

/** Value must be a plain decimal string (no sign, no exponent, no separators). */
export function decimalString(): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    if (text === null) {
      return null;
    }
    const parsed = parseDecimal(text);
    return parsed !== null && !parsed.negative ? null : { decimal: true };
  };
}

/** Value must be greater than zero. */
export function greaterThanZero(): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    const comparison = text === null ? null : compareDecimal(text, '0');
    return comparison === null || comparison === 1 ? null : { positive: true };
  };
}

/** At most `places` fraction digits (default 2). */
export function maxDecimalPlaces(places = 2): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    const parsed = text === null ? null : parseDecimal(text);
    return parsed === null || parsed.fraction.length <= places ? null : { decimalPlaces: { places } };
  };
}

/** Value must lie within [min, max] (decimal strings, either bound optional). */
export function moneyWithinRange(min: string | null, max: string | null): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    if (text === null) {
      return null;
    }
    const belowMin = min !== null && compareDecimal(text, min) === -1;
    const aboveMax = max !== null && compareDecimal(text, max) === 1;
    return belowMin || aboveMax ? { range: { min, max } } : null;
  };
}
