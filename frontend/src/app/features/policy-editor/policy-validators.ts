/**
 * Client-side mirror of BR-19 (backend/src/domain/policy_validator.py) and the field bounds of
 * backend/src/types/policy_document.py. Every error value is the message shown under the field,
 * so templates never map error keys to text. Money is compared as decimal strings, never floats.
 */
import { Injectable } from '@angular/core';
import type { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';
import type { ErrorStateMatcher } from '@angular/material/core';
import { compareDecimal } from '../../shared/util/decimal-string';

export const POLICY_MESSAGES = {
  age: 'Minimum age must be less than maximum age',
  amount: 'Minimum amount must be less than maximum amount',
  tenure: 'Minimum tenure must be less than maximum tenure',
  cutoffs: 'Auto-reject score must be less than auto-approve score',
  scoreRange: 'Score must be between 300 and 900',
  rate: 'Rate must be greater than 0',
  documents: 'At least one required document is needed',
  amountPositive: 'Amount must be greater than 0',
  ageRange: 'Age must be between 18 and 100',
  tenureRange: 'Tenure must be between 1 and 600 months',
  required: 'Enter a value',
  wholeNumber: 'Enter a whole number',
  amountFormat: 'Enter an amount with at most 2 decimal places',
  rateFormat: 'Enter a rate below 100 with at most 2 decimal places',
  nameLength: 'Use at most 60 characters',
  reasonRequired: 'Required',
  reasonLength: 'Use at most 300 characters',
  codeExists: 'Code already exists',
  reasonCodeFormat: 'Use the format X-XXX-00, e.g. R-EMP-01',
  productCodeUnique: 'Product code must be unique',
  productCodeFormat: 'Use 2-20 capital letters, digits or _',
} as const;

export const SCORE_MIN = 300;
export const SCORE_MAX = 900;

/** Backend code patterns (backend/src/types/policy_document.py). */
export const REASON_CODE_PATTERN = /^[A-Z]-[A-Z]{2,4}-[0-9]{2}$/;
export const PRODUCT_CODE_PATTERN = /^[A-Z][A-Z0-9_]{1,19}$/;
export const REASON_TEXT_MAX = 300;

const WHOLE_NUMBER = /^\d+$/;
const AMOUNT = /^\d{1,12}(\.\d{1,2})?$/;
const RATE = /^\d{1,2}(\.\d{1,2})?$/;

export type NumberKind = 'integer' | 'decimal';

/** The control value as trimmed text ('' for null/undefined). */
function textOf(control: AbstractControl): string {
  const value: unknown = control.value;
  return value === null || value === undefined ? '' : String(value).trim();
}

function patternError(pattern: RegExp, key: string, message: string): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    return text === '' || pattern.test(text) ? null : { [key]: message };
  };
}

/** Value must not be empty or whitespace; `message` is what the field then shows. */
export function requiredText(message: string = POLICY_MESSAGES.required): ValidatorFn {
  return (control) => (textOf(control) === '' ? { required: message } : null);
}

/** Reason codes are compared and stored in capitals, whatever the user typed. */
export function normaliseReasonCode(text: string): string {
  return text.trim().toUpperCase();
}

const keep = (text: string): string => text.trim();

/** A non-empty value must match a backend code pattern (after `normalise`). */
export function codeShape(pattern: RegExp, message: string, normalise: (text: string) => string = keep): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    return text === '' || pattern.test(normalise(text)) ? null : { codeFormat: message };
  };
}

/**
 * A non-empty value must not equal any code in `taken(control)`; the lookup receives the control
 * under validation so it can leave that control's own entry out.
 */
export function notIn(
  taken: (self: AbstractControl) => readonly string[],
  message: string,
  key: string,
  normalise: (text: string) => string = keep,
): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    return text !== '' && taken(control).some((code) => normalise(code) === normalise(text)) ? { [key]: message } : null;
  };
}

/** Text must be at most `max` characters long. */
export function textWithin(max: number, message: string): ValidatorFn {
  return (control) => (textOf(control).length > max ? { maxLength: message } : null);
}

/** Whole number within [min, max]; empty values are left to requiredText. */
export function wholeNumberWithin(min: number, max: number, rangeMessage: string): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    if (text === '') {
      return null;
    }
    if (!WHOLE_NUMBER.test(text)) {
      return { wholeNumber: POLICY_MESSAGES.wholeNumber };
    }
    const value = Number(text);
    return value < min || value > max ? { range: rangeMessage } : null;
  };
}

/** Money input: up to 12 whole digits and 2 decimals (MoneyInput pattern). */
export function amountString(): ValidatorFn {
  return patternError(AMOUNT, 'amountFormat', POLICY_MESSAGES.amountFormat);
}

/** Rate input: up to 2 whole digits and 2 decimals (RateInput pattern). */
export function rateString(): ValidatorFn {
  return patternError(RATE, 'rateFormat', POLICY_MESSAGES.rateFormat);
}

/** A parseable decimal must be greater than zero (BR-19 rate > 0). */
export function positiveDecimal(message: string): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = textOf(control);
    if (!AMOUNT.test(text)) {
      return null;
    }
    return compareDecimal(text, '0') === 1 ? null : { positive: message };
  };
}

function compare(kind: NumberKind, low: string, high: string): number | null {
  if (kind === 'integer') {
    return WHOLE_NUMBER.test(low) && WHOLE_NUMBER.test(high) ? Number(low) - Number(high) : null;
  }
  return AMOUNT.test(low) && AMOUNT.test(high) ? compareDecimal(low, high) : null;
}

/**
 * This control must be strictly less than the sibling control `sibling` (BR-19 min < max and
 * reject < approve). Skipped until both values parse, like the backend.
 */
export function lessThanSibling(
  sibling: string,
  kind: NumberKind,
  message: string,
  key: string,
): ValidatorFn {
  return (control): ValidationErrors | null => {
    const other = control.parent?.get(sibling);
    if (other === null || other === undefined) {
      return null;
    }
    const order = compare(kind, textOf(control), textOf(other));
    return order !== null && order >= 0 ? { [key]: message } : null;
  };
}

/** A list control must hold at least one item. */
export function nonEmptyList(message: string): ValidatorFn {
  return (control) => {
    const value: unknown = control.value;
    return Array.isArray(value) && value.length > 0 ? null : { documents: message };
  };
}

/** The first message among a control's errors (null when there is none). */
export function firstErrorMessage(errors: ValidationErrors | null): string | null {
  const message = Object.values(errors ?? {}).find((value) => typeof value === 'string');
  return typeof message === 'string' ? message : null;
}

/**
 * Shows a field's error as soon as it is invalid, not only after blur: the editor starts from a
 * valid active policy, so an error can only appear in response to an edit (including an edit of
 * the partner field in a cross-field rule).
 */
@Injectable()
export class ShowOnInvalidErrorStateMatcher implements ErrorStateMatcher {
  isErrorState(control: AbstractControl | null): boolean {
    return control?.invalid ?? false;
  }
}
