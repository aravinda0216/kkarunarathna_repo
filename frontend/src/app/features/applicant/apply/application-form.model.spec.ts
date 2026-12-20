import { buildApplicationForm, fieldMessage, toRequest } from './application-form.model';

describe('application form model', () => {
  function valid() {
    const form = buildApplicationForm();
    form.setValue({
      amount: '500000',
      tenure_months: '36',
      declared_monthly_income: '90000.50',
      date_of_birth: '1991-04-12',
      pan: 'trlpa0000k',
      aadhaar: '8000 0000 0000',
    });
    return form;
  }

  it('accepts valid values and builds a normalised request', () => {
    const form = valid();
    expect(form.valid).toBe(true);
    expect(toRequest(form, 'PERSONAL')).toEqual({
      product_code: 'PERSONAL',
      amount: '500000',
      tenure_months: 36,
      declared_monthly_income: '90000.50',
      date_of_birth: '1991-04-12',
      pan: 'TRLPA0000K',
      aadhaar: '800000000000',
    });
  });

  it.each([
    ['amount', '12.345', 'Use at most 2 decimal places'],
    ['amount', 'abc', 'Enter a valid amount'],
    ['amount', '0', 'Amount must be greater than zero'],
    ['amount', '', 'Enter the loan amount'],
    ['tenure_months', '1.5', 'Enter a whole number of months'],
    ['tenure_months', '', 'Enter the tenure in months'],
    ['pan', 'ABC', 'Enter a valid PAN, e.g. ABCDE1234F'],
    ['aadhaar', '1234', 'Enter the 12-digit Aadhaar number'],
    ['date_of_birth', '', 'Enter your date of birth'],
    ['declared_monthly_income', '-5', 'Enter a valid amount'],
  ] as const)('reports %s=%j as "%s"', (field, value, message) => {
    const form = valid();
    form.controls[field].setValue(value);
    expect(fieldMessage(form, field)).toBe(message);
  });

  it('shows a server-reported field message first', () => {
    const form = valid();
    form.controls.pan.setErrors({ server: 'PAN already registered' });
    expect(fieldMessage(form, 'pan')).toBe('PAN already registered');
  });

  it('has no message for a valid field', () => {
    expect(fieldMessage(valid(), 'amount')).toBe('');
  });
});
