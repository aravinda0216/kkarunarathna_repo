import type { RepaymentRequest } from '../../../core/models/loan.models';
import { normalizeDecimal, parseDecimal } from '../../../shared/util/decimal-string';

const MAX_FRACTION_DIGITS = 2;

/** Inline error for a typed repayment amount, or null when it is valid. Decimal strings only. */
export function repaymentAmountError(text: string): string | null {
  const value = text.trim();
  if (value === '') {
    return 'Enter an amount';
  }
  const parsed = parseDecimal(value);
  if (parsed === null) {
    return 'Enter a valid amount';
  }
  if (parsed.negative) {
    return 'Amount must be greater than 0';
  }
  if (parsed.fraction.length > MAX_FRACTION_DIGITS) {
    return 'Use at most 2 decimal places';
  }
  return /[1-9]/.test(parsed.whole + parsed.fraction) ? null : 'Amount must be greater than 0';
}

/** Request body for a valid amount (2 dp decimal string); null when the amount is invalid. */
export function toRepaymentPayload(text: string): RepaymentRequest | null {
  const amount = repaymentAmountError(text) === null ? normalizeDecimal(text) : null;
  return amount === null ? null : { amount };
}
