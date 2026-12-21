import type { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';
import { ErrorStateMatcher } from '@angular/material/core';
import { Injectable } from '@angular/core';
import { parseDecimal } from '../../shared/util/decimal-string';

export const MIN_ADVANCE_DAYS = 1;
export const MAX_ADVANCE_DAYS = 366;
const MAX_AMOUNT_DECIMALS = 2;

const AMOUNT_MESSAGES = {
  required: 'Enter an amount',
  format: 'Enter digits only, for example 8884.88',
  positive: 'Amount must be greater than 0',
  places: 'Use at most 2 decimal places',
} as const;

const DAYS_MESSAGES = {
  required: 'Enter a number of days',
  whole: 'Enter a whole number of days',
  range: `Days must be between ${MIN_ADVANCE_DAYS} and ${MAX_ADVANCE_DAYS}`,
} as const;

/** Money is validated on the decimal string itself; no float is ever parsed. */
export const repaymentAmountValidator: ValidatorFn = (control): ValidationErrors | null => {
  const text = typeof control.value === 'string' ? control.value.trim() : '';
  if (text === '') {
    return { required: true };
  }
  const parsed = parseDecimal(text);
  if (parsed === null) {
    return { format: true };
  }
  if (parsed.negative || /^0*$/.test(parsed.whole + parsed.fraction)) {
    return { positive: true };
  }
  return parsed.fraction.length > MAX_AMOUNT_DECIMALS ? { places: true } : null;
};

export const advanceDaysValidator: ValidatorFn = (control): ValidationErrors | null => {
  const value: unknown = control.value;
  if (value === null || value === undefined || value === '') {
    return { required: true };
  }
  if (typeof value !== 'number' || !Number.isInteger(value)) {
    return { whole: true };
  }
  return value < MIN_ADVANCE_DAYS || value > MAX_ADVANCE_DAYS ? { range: true } : null;
};

function firstMessage<T extends string>(
  control: AbstractControl,
  messages: Readonly<Record<T, string>>,
): string | null {
  const key = (Object.keys(messages) as T[]).find((name) => control.hasError(name));
  return key === undefined ? null : messages[key];
}

export function repaymentAmountError(control: AbstractControl): string | null {
  return firstMessage(control, AMOUNT_MESSAGES);
}

export function advanceDaysError(control: AbstractControl): string | null {
  return firstMessage(control, DAYS_MESSAGES);
}

/** Shows a field error as soon as the user has typed, not only after blur. */
@Injectable()
export class ImmediateErrorStateMatcher extends ErrorStateMatcher {
  override isErrorState(control: AbstractControl | null): boolean {
    return control !== null && control.invalid && (control.dirty || control.touched);
  }
}
