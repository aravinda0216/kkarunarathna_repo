import type { PolicyProduct } from '../../core/models/policy.models';
import { POLICY_MESSAGES, firstErrorMessage } from './policy-validators';
import {
  FIELD_SECTIONS,
  createBlankProductForm,
  createProductForm,
  productErrorCount,
  scoreBand,
  toPolicyProduct,
} from './product-form.factory';

const PERSONAL: PolicyProduct = {
  code: 'PERSONAL',
  name: 'Personal Loan',
  min_monthly_income: '25000.00',
  min_age: 21,
  max_age: 58,
  min_amount: '50000.00',
  max_amount: '1500000.00',
  min_tenure_months: 12,
  max_tenure_months: 60,
  annual_rate: '13.50',
  auto_approve_score: 750,
  auto_reject_score: 600,
  required_documents: [
    { document_type: 'ID_PROOF', label: 'ID proof' },
    { document_type: 'ADDRESS_PROOF', label: 'Address proof' },
  ],
};

describe('product-form factory', () => {
  it('AC1: pre-fills every threshold field from the product as text (no floats)', () => {
    const form = createProductForm(PERSONAL);
    expect(form.getRawValue()).toEqual({
      name: 'Personal Loan',
      min_monthly_income: '25000.00',
      min_age: '21',
      max_age: '58',
      min_amount: '50000.00',
      max_amount: '1500000.00',
      min_tenure_months: '12',
      max_tenure_months: '60',
      annual_rate: '13.50',
      auto_approve_score: '750',
      auto_reject_score: '600',
      required_documents: PERSONAL.required_documents,
    });
    expect(form.valid).toBe(true);
    expect(productErrorCount(form)).toBe(0);
  });

  it('describes every threshold field exactly once in the field sections', () => {
    const keys = FIELD_SECTIONS.flatMap((section) => section.fields.map((field) => field.key));
    expect(new Set(keys).size).toBe(keys.length);
    expect([...keys].sort()).toEqual(
      Object.keys(createProductForm(PERSONAL).controls)
        .filter((key) => key !== 'required_documents')
        .sort(),
    );
  });

  it('copies the documents list so edits never mutate the source product', () => {
    const form = createProductForm(PERSONAL);
    expect(form.controls.required_documents.value).not.toBe(PERSONAL.required_documents);
  });

  it('AC2: re-validates min age when max age changes', () => {
    const form = createProductForm(PERSONAL);
    form.controls.max_age.setValue('65');
    form.controls.min_age.setValue('60');
    expect(form.controls.min_age.errors).toBeNull();
    form.controls.max_age.setValue('21');
    expect(firstErrorMessage(form.controls.min_age.errors)).toBe(POLICY_MESSAGES.age);
    expect(form.invalid).toBe(true);
    form.controls.max_age.setValue('65');
    expect(form.valid).toBe(true);
  });

  it('AC3: flags reversed cut-offs on auto-reject, out-of-range scores and a zero rate', () => {
    const form = createProductForm(PERSONAL);
    form.controls.auto_reject_score.setValue('760');
    expect(firstErrorMessage(form.controls.auto_reject_score.errors)).toBe(POLICY_MESSAGES.cutoffs);
    form.controls.auto_approve_score.setValue('950');
    expect(firstErrorMessage(form.controls.auto_approve_score.errors)).toBe(POLICY_MESSAGES.scoreRange);
    form.controls.annual_rate.setValue('0');
    expect(firstErrorMessage(form.controls.annual_rate.errors)).toBe(POLICY_MESSAGES.rate);
    expect(productErrorCount(form)).toBe(2);
  });

  it('applies the cross-field rules to an already-invalid product on load', () => {
    const form = createProductForm({ ...PERSONAL, min_age: 60, max_age: 21, auto_reject_score: 760 });
    expect(firstErrorMessage(form.controls.min_age.errors)).toBe(POLICY_MESSAGES.age);
    expect(firstErrorMessage(form.controls.auto_reject_score.errors)).toBe(POLICY_MESSAGES.cutoffs);
  });

  it('flags reversed amount and tenure ranges on the minimum field', () => {
    const form = createProductForm(PERSONAL);
    form.controls.max_amount.setValue('40000');
    form.controls.max_tenure_months.setValue('12');
    expect(firstErrorMessage(form.controls.min_amount.errors)).toBe(POLICY_MESSAGES.amount);
    expect(firstErrorMessage(form.controls.min_tenure_months.errors)).toBe(POLICY_MESSAGES.tenure);
  });

  it('applies the document bounds and formats', () => {
    const form = createProductForm(PERSONAL);
    form.controls.name.setValue(' ');
    form.controls.min_age.setValue('17');
    form.controls.max_tenure_months.setValue('601');
    form.controls.min_amount.setValue('0');
    form.controls.min_monthly_income.setValue('1.234');
    form.controls.annual_rate.setValue('100');
    expect(firstErrorMessage(form.controls.name.errors)).toBe(POLICY_MESSAGES.required);
    expect(firstErrorMessage(form.controls.min_age.errors)).toBe(POLICY_MESSAGES.ageRange);
    expect(firstErrorMessage(form.controls.max_tenure_months.errors)).toBe(POLICY_MESSAGES.tenureRange);
    expect(firstErrorMessage(form.controls.min_amount.errors)).toBe(POLICY_MESSAGES.amountPositive);
    expect(firstErrorMessage(form.controls.min_monthly_income.errors)).toBe(POLICY_MESSAGES.amountFormat);
    expect(firstErrorMessage(form.controls.annual_rate.errors)).toBe(POLICY_MESSAGES.rateFormat);
    form.controls.name.setValue('x'.repeat(61));
    expect(firstErrorMessage(form.controls.name.errors)).toBe(POLICY_MESSAGES.nameLength);
  });

  it('AC4: an empty documents list is an error', () => {
    const form = createProductForm(PERSONAL);
    form.controls.required_documents.setValue([]);
    expect(firstErrorMessage(form.controls.required_documents.errors)).toBe(POLICY_MESSAGES.documents);
    expect(productErrorCount(form)).toBe(1);
  });

  it('builds a policy product with integers, trimmed decimal strings and the original code', () => {
    const form = createProductForm(PERSONAL);
    form.controls.annual_rate.setValue(' 12.00 ');
    form.controls.min_age.setValue('23');
    form.controls.name.setValue(' Personal Loan Plus ');
    expect(toPolicyProduct('PERSONAL', form)).toEqual({
      ...PERSONAL,
      name: 'Personal Loan Plus',
      annual_rate: '12.00',
      min_age: 23,
    });
  });

  describe('scoreBand', () => {
    it('returns the cut-offs when both are valid and ordered', () => {
      expect(scoreBand(createProductForm(PERSONAL))).toEqual({ reject: 600, approve: 750 });
    });

    it('returns null while a cut-off is invalid or reversed', () => {
      const form = createProductForm(PERSONAL);
      form.controls.auto_reject_score.setValue('760');
      expect(scoreBand(form)).toBeNull();
      form.controls.auto_reject_score.setValue('600');
      form.controls.auto_approve_score.setValue('abc');
      expect(scoreBand(form)).toBeNull();
    });
  });

  describe('createBlankProductForm (E4-S3)', () => {
    it('starts empty with every field and the document list in error', () => {
      const form = createBlankProductForm();
      expect(Object.values(form.getRawValue()).every((value) => value === '' || (Array.isArray(value) && value.length === 0))).toBe(true);
      expect(productErrorCount(form)).toBe(12);
      expect(firstErrorMessage(form.controls.name.errors)).toBe(POLICY_MESSAGES.required);
      expect(firstErrorMessage(form.controls.required_documents.errors)).toBe(POLICY_MESSAGES.documents);
    });
  });
});
