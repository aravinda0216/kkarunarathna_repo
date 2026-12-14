import { FormControl, FormGroup, type ValidatorFn } from '@angular/forms';
import {
  POLICY_MESSAGES,
  ShowOnInvalidErrorStateMatcher,
  amountString,
  firstErrorMessage,
  lessThanSibling,
  nonEmptyList,
  positiveDecimal,
  rateString,
  requiredText,
  textWithin,
  wholeNumberWithin,
} from './policy-validators';

function run(validator: ValidatorFn, value: unknown): ReturnType<ValidatorFn> {
  return validator(new FormControl(value));
}

/** Builds a {low, high} group with `validator` on low, then sets both values. */
function pair(validator: ValidatorFn, low: unknown, high: unknown): FormControl<unknown> {
  const group = new FormGroup({
    low: new FormControl<unknown>(low, validator),
    high: new FormControl<unknown>(high),
  });
  group.controls.low.updateValueAndValidity();
  return group.controls.low;
}

describe('policy validators (BR-19 mirror of policy_validation.py)', () => {
  it('uses the exact backend messages for the BR-19 rules', () => {
    expect(POLICY_MESSAGES.age).toBe('Minimum age must be less than maximum age');
    expect(POLICY_MESSAGES.amount).toBe('Minimum amount must be less than maximum amount');
    expect(POLICY_MESSAGES.tenure).toBe('Minimum tenure must be less than maximum tenure');
    expect(POLICY_MESSAGES.cutoffs).toBe('Auto-reject score must be less than auto-approve score');
    expect(POLICY_MESSAGES.scoreRange).toBe('Score must be between 300 and 900');
    expect(POLICY_MESSAGES.rate).toBe('Rate must be greater than 0');
    expect(POLICY_MESSAGES.documents).toBe('At least one required document is needed');
  });

  it('requiredText rejects empty and whitespace-only values', () => {
    expect(run(requiredText(), 'Personal Loan')).toBeNull();
    expect(run(requiredText(), 0)).toBeNull();
    expect(run(requiredText(), '')).toEqual({ required: POLICY_MESSAGES.required });
    expect(run(requiredText(), '   ')).toEqual({ required: POLICY_MESSAGES.required });
    expect(run(requiredText(), null)).toEqual({ required: POLICY_MESSAGES.required });
    expect(run(requiredText(), undefined)).toEqual({ required: POLICY_MESSAGES.required });
  });

  it('textWithin caps the length', () => {
    expect(run(textWithin(5, 'too long'), 'abcde')).toBeNull();
    expect(run(textWithin(5, 'too long'), 'abcdef')).toEqual({ maxLength: 'too long' });
    expect(run(textWithin(5, 'too long'), '')).toBeNull();
  });

  describe('wholeNumberWithin', () => {
    const score = wholeNumberWithin(300, 900, POLICY_MESSAGES.scoreRange);

    it('AC3: scores must lie within 300-900 (boundaries 299/300/900/901)', () => {
      expect(run(score, '299')).toEqual({ range: POLICY_MESSAGES.scoreRange });
      expect(run(score, '300')).toBeNull();
      expect(run(score, '900')).toBeNull();
      expect(run(score, '901')).toEqual({ range: POLICY_MESSAGES.scoreRange });
      expect(run(score, '950')).toEqual({ range: POLICY_MESSAGES.scoreRange });
    });

    it('accepts numbers and trims text', () => {
      expect(run(score, 750)).toBeNull();
      expect(run(score, ' 750 ')).toBeNull();
    });

    it('rejects non-integers and leaves empty values to requiredText', () => {
      for (const bad of ['7.5', '-1', 'abc', '1e3']) {
        expect(run(score, bad)).toEqual({ wholeNumber: POLICY_MESSAGES.wholeNumber });
      }
      expect(run(score, '')).toBeNull();
      expect(run(score, null)).toBeNull();
    });
  });

  it('amountString accepts up to 12 whole digits and 2 decimals', () => {
    for (const ok of ['0', '25000', '25000.5', '25000.00', '999999999999.99']) {
      expect(run(amountString(), ok)).toBeNull();
    }
    for (const bad of ['25000.001', '-5', '1,000', 'abc', '1e5', '1234567890123']) {
      expect(run(amountString(), bad)).toEqual({ amountFormat: POLICY_MESSAGES.amountFormat });
    }
    expect(run(amountString(), '')).toBeNull();
  });

  it('rateString accepts up to 2 whole digits and 2 decimals', () => {
    for (const ok of ['0', '9.5', '13.50', '99.99']) {
      expect(run(rateString(), ok)).toBeNull();
    }
    for (const bad of ['100', '13.505', '-1', 'abc']) {
      expect(run(rateString(), bad)).toEqual({ rateFormat: POLICY_MESSAGES.rateFormat });
    }
    expect(run(rateString(), '')).toBeNull();
  });

  it('AC3: positiveDecimal flags a rate of 0', () => {
    const rate = positiveDecimal(POLICY_MESSAGES.rate);
    expect(run(rate, '0')).toEqual({ positive: POLICY_MESSAGES.rate });
    expect(run(rate, '0.00')).toEqual({ positive: POLICY_MESSAGES.rate });
    expect(run(rate, '0.01')).toBeNull();
    expect(run(rate, '13.50')).toBeNull();
    expect(run(rate, 'abc')).toBeNull();
    expect(run(rate, '')).toBeNull();
  });

  describe('lessThanSibling', () => {
    const ages = lessThanSibling('high', 'integer', POLICY_MESSAGES.age, 'ageOrder');
    const amounts = lessThanSibling('high', 'decimal', POLICY_MESSAGES.amount, 'amountOrder');

    it('AC2: min age 60 with max age 21 shows the age message', () => {
      expect(pair(ages, '60', '21').errors).toEqual({ ageOrder: POLICY_MESSAGES.age });
    });

    it('treats equal values as an error and lower values as valid', () => {
      expect(pair(ages, '21', '21').errors).toEqual({ ageOrder: POLICY_MESSAGES.age });
      expect(pair(ages, '21', '58').errors).toBeNull();
    });

    it('AC3: auto-reject 760 above auto-approve 750 is an error', () => {
      const cutoffs = lessThanSibling('high', 'integer', POLICY_MESSAGES.cutoffs, 'cutoffOrder');
      expect(pair(cutoffs, '760', '750').errors).toEqual({ cutoffOrder: POLICY_MESSAGES.cutoffs });
      expect(pair(cutoffs, 600, 750).errors).toBeNull();
    });

    it('compares money as decimals, never as floats or text', () => {
      expect(pair(amounts, '50000.00', '1500000.00').errors).toBeNull();
      expect(pair(amounts, '900000', '1000000').errors).toBeNull();
      expect(pair(amounts, '100.10', '100.1').errors).toEqual({ amountOrder: POLICY_MESSAGES.amount });
    });

    it('skips the comparison until both sides parse', () => {
      expect(pair(ages, 'abc', '21').errors).toBeNull();
      expect(pair(ages, '60', '').errors).toBeNull();
      expect(pair(amounts, '1.005', '1').errors).toBeNull();
      expect(run(ages, '60')).toBeNull();
    });
  });

  it('AC4: nonEmptyList requires at least one document', () => {
    const docs = nonEmptyList(POLICY_MESSAGES.documents);
    expect(run(docs, [])).toEqual({ documents: POLICY_MESSAGES.documents });
    expect(run(docs, [{ document_type: 'ID_PROOF', label: 'ID proof' }])).toBeNull();
    expect(run(docs, null)).toEqual({ documents: POLICY_MESSAGES.documents });
  });

  it('ShowOnInvalidErrorStateMatcher shows errors as soon as a control is invalid', () => {
    const matcher = new ShowOnInvalidErrorStateMatcher();
    expect(matcher.isErrorState(new FormControl('', requiredText()), null)).toBe(true);
    expect(matcher.isErrorState(new FormControl('x', requiredText()), null)).toBe(false);
    expect(matcher.isErrorState(null, null)).toBe(false);
  });

  it('firstErrorMessage returns the first string message', () => {
    expect(firstErrorMessage(null)).toBeNull();
    expect(firstErrorMessage({})).toBeNull();
    expect(firstErrorMessage({ flag: true })).toBeNull();
    expect(firstErrorMessage({ a: 'First', b: 'Second' })).toBe('First');
    expect(firstErrorMessage({ flag: true, b: 'Second' })).toBe('Second');
  });
});
