import { FormControl, FormGroup, Validators, type ValidationErrors, type ValidatorFn } from '@angular/forms';
import type { ApplicationCreateRequest } from '../../../core/models/application.models';
import {
  decimalString,
  greaterThanZero,
  maxDecimalPlaces,
} from '../../../shared/validators/money.validators';

const PAN_PATTERN = /^[A-Za-z]{5}\d{4}[A-Za-z]$/;
const WHOLE_NUMBER = /^\d+$/;

/** Aadhaar is 12 digits; spaces between groups are allowed and removed on submit. */
function aadhaarNumber(): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = String(control.value ?? '').replace(/\s+/g, '');
    return text === '' || /^\d{12}$/.test(text) ? null : { aadhaar: true };
  };
}

function wholeMonths(): ValidatorFn {
  return (control): ValidationErrors | null => {
    const text = String(control.value ?? '').trim();
    if (text === '') {
      return null;
    }
    return WHOLE_NUMBER.test(text) && Number(text) > 0 ? null : { months: true };
  };
}

function text(initial = '', ...validators: ValidatorFn[]): FormControl<string> {
  return new FormControl(initial, { nonNullable: true, validators });
}

const MONEY = [Validators.required, decimalString(), maxDecimalPlaces(2), greaterThanZero()];

export function buildApplicationForm() {
  return new FormGroup({
    amount: text('', ...MONEY),
    tenure_months: text('', Validators.required, wholeMonths()),
    declared_monthly_income: text('', ...MONEY),
    date_of_birth: text('', Validators.required),
    pan: text('', Validators.required, Validators.pattern(PAN_PATTERN)),
    aadhaar: text('', Validators.required, aadhaarNumber()),
  });
}

export type ApplicationForm = ReturnType<typeof buildApplicationForm>;
export type ApplicationFormField = keyof ApplicationForm['controls'];

const MESSAGES: Record<ApplicationFormField, Record<string, string>> = {
  amount: {
    required: 'Enter the loan amount',
    decimal: 'Enter a valid amount',
    decimalPlaces: 'Use at most 2 decimal places',
    positive: 'Amount must be greater than zero',
  },
  tenure_months: { required: 'Enter the tenure in months', months: 'Enter a whole number of months' },
  declared_monthly_income: {
    required: 'Enter your monthly income',
    decimal: 'Enter a valid amount',
    decimalPlaces: 'Use at most 2 decimal places',
    positive: 'Income must be greater than zero',
  },
  date_of_birth: { required: 'Enter your date of birth' },
  pan: { required: 'Enter your PAN', pattern: 'Enter a valid PAN, e.g. ABCDE1234F' },
  aadhaar: { required: 'Enter your Aadhaar number', aadhaar: 'Enter the 12-digit Aadhaar number' },
};

/** First error message for a field: a server-reported message wins over client rules. */
export function fieldMessage(form: ApplicationForm, field: ApplicationFormField): string {
  const errors = form.controls[field].errors;
  if (errors === null) {
    return '';
  }
  const server: unknown = errors['server'];
  if (typeof server === 'string') {
    return server;
  }
  const key = Object.keys(errors).find((name) => name in MESSAGES[field]);
  return key === undefined ? 'Check this value' : (MESSAGES[field][key] ?? 'Check this value');
}

/** API request: PAN upper-cased, Aadhaar digits only, money kept as the typed decimal string. */
export function toRequest(form: ApplicationForm, productCode: string): ApplicationCreateRequest {
  const value = form.getRawValue();
  return {
    product_code: productCode,
    amount: value.amount.trim(),
    tenure_months: Number(value.tenure_months.trim()),
    declared_monthly_income: value.declared_monthly_income.trim(),
    date_of_birth: value.date_of_birth,
    pan: value.pan.trim().toUpperCase(),
    aadhaar: value.aadhaar.replace(/\s+/g, ''),
  };
}
