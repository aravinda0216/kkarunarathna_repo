import { HttpErrorResponse } from '@angular/common/http';
import { ApiError } from '../../core/http/api-error';
import type { PolicyProduct } from '../../core/models/policy.models';
import { applyServerErrors, describeError, parsePublishErrors } from './policy-publish-errors';
import { createProductForm } from './product-form.factory';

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
  required_documents: [{ document_type: 'ID_PROOF', label: 'ID proof' }],
};

function validation(errors: unknown): ApiError {
  return new ApiError(422, 'VALIDATION_ERROR', 'Invalid', { errors });
}

describe('parsePublishErrors', () => {
  it('reads details.errors from a 422 ApiError', () => {
    const errors = [{ product_code: 'PERSONAL', field: 'name', message: 'Too long' }];
    expect(parsePublishErrors(validation(errors))).toEqual(errors);
  });

  it('defaults a missing product_code to null and drops malformed entries', () => {
    const parsed = parsePublishErrors(validation([{ field: 'change_note', message: 'Required' }, { field: 1 }, 'x']));
    expect(parsed).toEqual([{ product_code: null, field: 'change_note', message: 'Required' }]);
  });

  it('returns null for other failures', () => {
    expect(parsePublishErrors(new ApiError(500, 'INTERNAL_ERROR', 'boom'))).toBeNull();
    expect(parsePublishErrors(new HttpErrorResponse({ status: 422 }))).toBeNull();
    expect(parsePublishErrors(validation('nope'))).toBeNull();
  });
});

describe('applyServerErrors', () => {
  it('puts the message on the matching control and reports the touched product', () => {
    const form = createProductForm(PERSONAL);
    const result = applyServerErrors(
      [{ code: 'PERSONAL', form }],
      [{ product_code: 'PERSONAL', field: 'name', message: 'Product name must be 1 to 60 characters' }],
    );
    expect(form.controls.name.errors).toEqual({ server: 'Product name must be 1 to 60 characters' });
    expect(result).toEqual({ unmatched: [], codes: ['PERSONAL'] });
  });

  it('maps an indexed document field to the documents control', () => {
    const form = createProductForm(PERSONAL);
    applyServerErrors(
      [{ code: 'PERSONAL', form }],
      [{ product_code: 'PERSONAL', field: 'required_documents[0].document_type', message: 'Unknown type' }],
    );
    expect(form.controls.required_documents.errors).toEqual({ server: 'Unknown type' });
  });

  it('leaves policy-level and unknown-field errors unmatched', () => {
    const form = createProductForm(PERSONAL);
    const stray = [
      { product_code: null, field: 'change_note', message: 'Required' },
      { product_code: 'GOLD', field: 'name', message: 'Gone' },
      { product_code: 'PERSONAL', field: 'code', message: 'Duplicate' },
    ];
    const result = applyServerErrors([{ code: 'PERSONAL', form }], stray);
    expect(result.unmatched).toEqual(stray);
    expect(result.codes).toEqual([]);
    expect(form.valid).toBe(true);
  });
});

describe('describeError', () => {
  it('formats an error with its product and field', () => {
    expect(describeError({ product_code: 'PERSONAL', field: 'name', message: 'Bad' })).toBe('PERSONAL · name: Bad');
    expect(describeError({ product_code: null, field: 'change_note', message: 'Bad' })).toBe('Policy · change_note: Bad');
  });
});
